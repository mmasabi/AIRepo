#pragma once
#include <uORB/uORB.h>
struct vehicle_land_detected_s { uint64_t timestamp; bool landed; bool maybe_landed; };
UG_TOPIC(vehicle_land_detected)
