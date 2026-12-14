#pragma once
#include <uORB/uORB.h>
struct battery_status_s { uint64_t timestamp; float voltage_v; float current_a; float remaining; bool connected; };
UG_TOPIC(battery_status)
