/*
 * CLOUD-3 telemetry node firmware for ESP32-S3.
 *
 * Modes:
 *   1) boot self-test: measures on-chip sample generation and batch JSON
 *      serialisation cost, then emits C3_PARAM lines on the serial port;
 *   2) idle/telemetry shell: keeps the buffer and lease/credit state ready.
 *
 * The MQTT publish path is a STUB (logs topic + payload prefix). The host-side
 * twin in tools/simulate.py uses the measured parameters to drive schedsim.
 */
#include <stdio.h>
#include <string.h>
#include <stdint.h>
#include <stdlib.h>
#include <time.h>
#include <sys/time.h>

#define C3_BASE_EPOCH 1795693667UL

#include "sdkconfig.h"
#include "esp_log.h"
#include "esp_system.h"
#include "esp_chip_info.h"
#include "esp_timer.h"
#include "esp_flash.h"
#include "esp_random.h"
#include "nvs.h"
#include "nvs_flash.h"
#include "c3_net.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

#define TAG "c3node"
#define C3_SAMPLE_WIRE_BYTES 24
#define C3_JSON_CAP 16384

typedef struct {
    int64_t ts_us;
    uint32_t seq;
    float v;
} c3_sample_t;

static c3_sample_t s_buf[CONFIG_C3_NODE_BUFFER_SAMPLES];
static char s_json[C3_JSON_CAP];
static uint32_t s_seq;
static uint32_t s_boot;
static uint32_t s_state_version;
static volatile uint32_t s_sink;

static inline uint32_t c3_lcg(void)
{
    static uint32_t x = 7u;
    x = x * 1664525u + 1013904223u;
    return x;
}

static void c3_gen_samples(int n)
{
    for (int i = 0; i < n; i++) {
        uint32_t idx = (s_seq + (uint32_t)i) % CONFIG_C3_NODE_BUFFER_SAMPLES;
        s_buf[idx].ts_us = esp_timer_get_time();
        s_buf[idx].seq = s_seq + (uint32_t)i;
        s_buf[idx].v = (float)((c3_lcg() >> 8) % 10000u) / 100.0f;
    }
    s_seq += (uint32_t)n;
}

static int c3_encode_batch(int beta)
{
    if (beta <= 0 || beta > CONFIG_C3_NODE_BETA_MAX) {
        return 0;
    }
    uint32_t first = s_seq - (uint32_t)beta;
    time_t now = time(NULL);
    struct tm utc = {0};
    gmtime_r(&now, &utc);
    char measured_at[32] = {0};
    strftime(measured_at, sizeof(measured_at), "%Y-%m-%dT%H:%M:%SZ", &utc);
    int off = snprintf(s_json, sizeof(s_json),
        "{\"protocol_version\":1,"
        "\"message_id\":\"00000000-0000-7000-8000-%012llx\","
        "\"message_type\":\"telemetry_batch\","
        "\"gateway_id\":\"%s\",\"sensor_id\":\"%s\","
        "\"boot_id\":\"00000000-0000-7000-8000-%012llx\","
        "\"first_sequence\":%lu,\"sample_count\":%d,"
        "\"measured_at\":\"%s\","
        "\"sample_interval_us\":%d,"
        "\"stream_type\":\"%s\",\"state_version\":%lu,\"version\":%lu,"
        "\"samples\":[",
        (unsigned long long)s_boot,
        CONFIG_C3_NODE_GATEWAY_ID, CONFIG_C3_NODE_SENSOR_ID,
        (unsigned long long)s_boot,
        (unsigned long)first, beta,
        measured_at, 1000000 / CONFIG_C3_NODE_RATE_HZ,
#if CONFIG_C3_NODE_LATEST_STREAM
        "latest",
#else
        "history",
#endif
        (unsigned long)s_state_version, (unsigned long)first);
    if (off < 0 || off >= (int)sizeof(s_json)) {
        return 0;
    }
    for (int i = 0; i < beta; i++) {
        uint32_t idx = (first + (uint32_t)i) % CONFIG_C3_NODE_BUFFER_SAMPLES;
        int k = snprintf(s_json + off, sizeof(s_json) - (size_t)off,
                         "%s%.2f", i ? "," : "", s_buf[idx].v);
        if (k < 0 || off + k >= (int)sizeof(s_json)) {
            break;
        }
        off += k;
    }
    int k = snprintf(s_json + off, sizeof(s_json) - (size_t)off, "]}");
    if (k > 0) {
        off += k;
    }
    s_sink += (uint32_t)s_json[0] + (uint32_t)s_json[off - 1];
    return off;
}

static void c3_measure(void)
{
    esp_chip_info_t chip;
    esp_chip_info(&chip);
    uint32_t flash = 0;
    esp_flash_get_physical_size(NULL, &flash);

    printf("===C3_PARAM_BEGIN===\n");
    printf("PARAM,key=chip_model,value=esp32s3\n");
    printf("PARAM,key=chip_revision,value=%u\n", (unsigned)chip.revision);
    printf("PARAM,key=chip_cores,value=%u\n", (unsigned)chip.cores);
    printf("PARAM,key=flash_bytes,value=%lu\n", (unsigned long)flash);
    printf("PARAM,key=free_heap_bytes,value=%lu\n", (unsigned long)esp_get_free_heap_size());
    printf("PARAM,key=min_free_heap_bytes,value=%lu\n", (unsigned long)esp_get_minimum_free_heap_size());
    printf("PARAM,key=buffer_samples,value=%d\n", CONFIG_C3_NODE_BUFFER_SAMPLES);
    printf("PARAM,key=sample_wire_bytes,value=%d\n", C3_SAMPLE_WIRE_BYTES);
    printf("PARAM,key=rate_hz,value=%d\n", CONFIG_C3_NODE_RATE_HZ);
    printf("PARAM,key=beta_max,value=%d\n", CONFIG_C3_NODE_BETA_MAX);

    /* Generation-only cost, measured over the whole buffer. */
    const int gen_n = CONFIG_C3_NODE_BUFFER_SAMPLES;
    int64_t t0 = esp_timer_get_time();
    c3_gen_samples(gen_n);
    int64_t gen_us = esp_timer_get_time() - t0;
    printf("PARAM,key=generate_us_per_sample,value=%.4f,rounds=%d\n",
           (double)gen_us / (double)gen_n, gen_n);

    /* Encode cost per batch size. Samples are generated once per point. */
    const int sizes[] = {1, 5, 20, 100, 500};
    const int reps = CONFIG_C3_NODE_MEASURE_REPS;
    for (size_t s = 0; s < sizeof(sizes) / sizeof(sizes[0]); s++) {
        int beta = sizes[s];
        if (beta > CONFIG_C3_NODE_BETA_MAX) {
            continue;
        }
        c3_gen_samples(beta);
        t0 = esp_timer_get_time();
        for (int r = 0; r < reps; r++) {
            c3_encode_batch(beta);
        }
        int64_t total = esp_timer_get_time() - t0;
        printf("PARAM,key=encode,batch_size=%d,reps=%d,total_us=%lld,per_batch_us=%.4f,per_sample_us=%.4f,json_bytes=%d\n",
               beta, reps, (long long)total,
               (double)total / (double)reps,
               (double)total / (double)(reps * beta),
               c3_encode_batch(beta));
    }

    /* Throughput ceiling of the generation+ring-buffer path, 1 second. */
    int64_t start = esp_timer_get_time();
    uint32_t count = 0;
    while (esp_timer_get_time() - start < 1000000LL) {
        c3_gen_samples(1);
        count++;
    }
    printf("PARAM,key=generate_throughput_samples_per_s,value=%lu\n", (unsigned long)count);
    printf("PARAM,key=sink,value=%lu\n", (unsigned long)s_sink);
    printf("===C3_PARAM_END===\n");
}

static void c3_publish_mqtt(void)
{
    int n = CONFIG_C3_NODE_RATE_HZ / 10;
    if (n < 1) {
        n = 1;
    }
    if (n > CONFIG_C3_NODE_BETA_MAX) {
        n = CONFIG_C3_NODE_BETA_MAX;
    }
    c3_gen_samples(n);
    int len = c3_encode_batch(n);
    char topic[128];
    snprintf(topic, sizeof(topic), "gateways/%s/telemetry/%s",
             CONFIG_C3_NODE_GATEWAY_ID, CONFIG_C3_NODE_SENSOR_ID);

    int64_t t0 = esp_timer_get_time();
    int msg_id = c3_net_publish(topic, s_json, len);
    int pub_us = (int)(esp_timer_get_time() - t0);

    printf("C3_TX,ts_us=%lld,seq=%u,beta=%d,bytes=%d,rssi=%d,heap=%lu,pub_us=%d,msg_id=%d,connected=%d\n",
           (long long)esp_timer_get_time(), (unsigned)(s_seq - (uint32_t)n), n, len,
           c3_net_rssi(), (unsigned long)esp_get_free_heap_size(), pub_us, msg_id,
           c3_net_connected() ? 1 : 0);
    if (msg_id >= 0) {
        printf("C3_PAYLOAD,%s\n", s_json);
    }
}

static void c3_state_version_init(void)
{
    nvs_handle_t h;
    // NVS must be initialised before reading/writing the persisted version.
    esp_err_t nvs_err = nvs_flash_init();
    if (nvs_err != ESP_OK) {
        s_state_version = 1;
        return;
    }
    esp_err_t err = nvs_open("c3state", NVS_READWRITE, &h);
    if (err != ESP_OK) {
        s_state_version = 1;
        return;
    }
    uint32_t v = 0;
    if (nvs_get_u32(h, "version", &v) != ESP_OK) {
        v = 0;
    }
    v++;
    nvs_set_u32(h, "version", v);
    nvs_commit(h);
    nvs_close(h);
    s_state_version = v;
    ESP_LOGI(TAG, "LATEST state_version=%lu (persisted in NVS)", (unsigned long)v);
}

void app_main(void)
{
    struct timeval tv = {.tv_sec = C3_BASE_EPOCH, .tv_usec = 0};
    settimeofday(&tv, NULL);
    s_boot = esp_random();
    c3_state_version_init();
    c3_gen_samples(1);
    c3_measure();
    c3_net_init();
    c3_net_wait_mqtt(15000);
    printf("C3_NET,connected=%d,uri=%s\n", c3_net_connected() ? 1 : 0, CONFIG_C3_MQTT_URI);
    while (1) {
        c3_publish_mqtt();
        vTaskDelay(pdMS_TO_TICKS(CONFIG_C3_TX_INTERVAL_MS));
    }
}
