# ESP32 node firmware snapshot (as flashed for the hardware runs)

Sources of the three boards (c3-node-s3 / c3-node-esp32d / c3-node-esp32cam),
copied from the development trees so the artifact is reviewable. WiFi
SSID/password are REDACTED in sdkconfig.defaults copies; supply your own
via menuconfig (C3_NODE_WIFI_SSID / C3_NODE_WIFI_PASS) and set
C3_MQTT_URI to the Jetson broker (mqtt://192.168.1.5:1886 in the lab runs).
Build with ESP-IDF: source ~/esp/esp-idf/export.sh && idf.py build.
The S3 board additionally enables C3_NODE_LATEST_STREAM; ESP32D/CAM emit
history streams. Board application auto-starts on power-up.
