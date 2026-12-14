#pragma once
#include <uORB/uORB.h>
struct sensor_gps_s { uint64_t timestamp; uint8_t fix_type; uint8_t satellites_used; };
UG_TOPIC(sensor_gps)
UG_TOPIC(vehicle_gps_position)
