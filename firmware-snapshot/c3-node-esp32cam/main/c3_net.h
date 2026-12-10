#ifndef C3_NET_H
#define C3_NET_H

#include <stdbool.h>

void c3_net_init(void);
void c3_net_wait_mqtt(int timeout_ms);
bool c3_net_connected(void);
int c3_net_publish(const char *topic, const char *payload, int len);
int c3_net_rssi(void);

#endif
