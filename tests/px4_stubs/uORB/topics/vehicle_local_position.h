#pragma once
#include <uORB/uORB.h>
struct vehicle_local_position_s { uint64_t timestamp; float x; float y; float z; float vx; float vy; float vz; bool xy_valid; bool z_valid; bool v_xy_valid; };
UG_TOPIC(vehicle_local_position)
