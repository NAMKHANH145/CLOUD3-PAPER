#include "c3_net.h"

#include <stdio.h>
#include <string.h>
#include <stdint.h>

#include "sdkconfig.h"
#include "esp_event.h"
#include "esp_log.h"
#include "esp_netif.h"
#include "esp_wifi.h"
#include "nvs_flash.h"
#include "mqtt_client.h"
#include "freertos/FreeRTOS.h"
#include "freertos/event_groups.h"

static const char *TAG = "c3net";
static esp_mqtt_client_handle_t s_client = NULL;
static EventGroupHandle_t s_net_events;
#define C3_WIFI_GOT_IP BIT0
#define C3_MQTT_CONNECTED BIT1

static void wifi_event_handler(void *arg, esp_event_base_t base, int32_t id, void *data)
{
    if (base == WIFI_EVENT && id == WIFI_EVENT_STA_DISCONNECTED) {
        xEventGroupClearBits(s_net_events, C3_WIFI_GOT_IP);
        xEventGroupClearBits(s_net_events, C3_MQTT_CONNECTED);
        esp_wifi_connect();
    }
}

static void ip_event_handler(void *arg, esp_event_base_t base, int32_t id, void *data)
{
    if (base == IP_EVENT && id == IP_EVENT_STA_GOT_IP) {
        ip_event_got_ip_t *e = (ip_event_got_ip_t *)data;
        ESP_LOGI(TAG, "WiFi got IP " IPSTR, IP2STR(&e->ip_info.ip));
        xEventGroupSetBits(s_net_events, C3_WIFI_GOT_IP);
        if (s_client) {
            esp_mqtt_client_reconnect(s_client);
        }
    }
}

static void mqtt_event_handler(void *handler_args, esp_event_base_t base,
                               int32_t event_id, void *event_data)
{
    esp_mqtt_event_handle_t event = (esp_mqtt_event_handle_t)event_data;
    switch (event->event_id) {
    case MQTT_EVENT_CONNECTED:
        xEventGroupSetBits(s_net_events, C3_MQTT_CONNECTED);
        ESP_LOGI(TAG, "MQTT connected to %s", CONFIG_C3_MQTT_URI);
        break;
    case MQTT_EVENT_DISCONNECTED:
        xEventGroupClearBits(s_net_events, C3_MQTT_CONNECTED);
        ESP_LOGW(TAG, "MQTT disconnected");
        break;
    case MQTT_EVENT_ERROR:
        ESP_LOGE(TAG, "MQTT error");
        break;
    default:
        break;
    }
}

void c3_net_init(void)
{
    esp_log_level_set("mqtt_client", ESP_LOG_DEBUG);
    esp_log_level_set("esp-tls", ESP_LOG_DEBUG);
    esp_log_level_set("transport", ESP_LOG_DEBUG);
    s_net_events = xEventGroupCreate();
    esp_err_t nvs_rc = nvs_flash_init();
    if (nvs_rc == ESP_ERR_NVS_NO_FREE_PAGES || nvs_rc == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        ESP_ERROR_CHECK(nvs_flash_init());
    } else {
        ESP_ERROR_CHECK(nvs_rc);
    }
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    esp_netif_create_default_wifi_sta();

    wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&cfg));
    ESP_ERROR_CHECK(esp_event_handler_instance_register(WIFI_EVENT, ESP_EVENT_ANY_ID,
                                                        &wifi_event_handler, NULL, NULL));
    ESP_ERROR_CHECK(esp_event_handler_instance_register(IP_EVENT, IP_EVENT_STA_GOT_IP,
                                                        &ip_event_handler, NULL, NULL));

    wifi_config_t sta = {0};
    strncpy((char *)sta.sta.ssid, CONFIG_C3_NODE_WIFI_SSID, sizeof(sta.sta.ssid) - 1);
    strncpy((char *)sta.sta.password, CONFIG_C3_NODE_WIFI_PASS, sizeof(sta.sta.password) - 1);
    sta.sta.threshold.authmode = WIFI_AUTH_WPA2_PSK;
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
    ESP_ERROR_CHECK(esp_wifi_set_config(WIFI_IF_STA, &sta));
    ESP_ERROR_CHECK(esp_wifi_start());
    // ESP32-CAM on USB power browns out at full Wi-Fi TX power. Limit to
    // 17 dBm. NB: esp_wifi_set_max_tx_power takes quarter-dBm units, so
    // 68 = 17 dBm (the previous value 8 was only 2 dBm and never got
    // through the AP; 56 = 14 dBm and 80 = 20 dBm also timed out on TCP
    // connect — the blocker was AP client isolation, not TX power).
    ESP_ERROR_CHECK(esp_wifi_set_max_tx_power(68));
    ESP_ERROR_CHECK(esp_wifi_connect());
    ESP_LOGI(TAG, "WiFi STA connecting to %s", CONFIG_C3_NODE_WIFI_SSID);

    char client_id[32];
    uint8_t mac[6];
    ESP_ERROR_CHECK(esp_wifi_get_mac(WIFI_IF_STA, mac));
    snprintf(client_id, sizeof(client_id), "c3s3-%02x%02x%02x%02x%02x%02x",
             mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]);

    esp_mqtt_client_config_t mqtt_cfg = {
        .broker.address.uri = CONFIG_C3_MQTT_URI,
        .credentials.client_id = client_id,
        .network.reconnect_timeout_ms = 2000,
        .buffer.size = 2048,
        .buffer.out_size = 2048,
    };
    s_client = esp_mqtt_client_init(&mqtt_cfg);
    ESP_ERROR_CHECK(esp_mqtt_client_register_event(s_client, ESP_EVENT_ANY_ID,
                                                   mqtt_event_handler, NULL));
    ESP_ERROR_CHECK(esp_mqtt_client_start(s_client));
}

void c3_net_wait_mqtt(int timeout_ms)
{
    xEventGroupWaitBits(s_net_events, C3_MQTT_CONNECTED, pdFALSE, pdTRUE,
                        pdMS_TO_TICKS(timeout_ms));
}

bool c3_net_connected(void)
{
    return (xEventGroupGetBits(s_net_events) & C3_MQTT_CONNECTED) != 0;
}

int c3_net_publish(const char *topic, const char *payload, int len)
{
    if (!c3_net_connected()) {
        return -1;
    }
    return esp_mqtt_client_publish(s_client, topic, payload, len, 1, 0);
}

int c3_net_rssi(void)
{
    wifi_ap_record_t ap;
    if (esp_wifi_sta_get_ap_info(&ap) != ESP_OK) {
        return 0;
    }
    return ap.rssi;
}
