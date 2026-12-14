#pragma once
#include <uORB/uORB.h>
struct parameter_update_s { uint64_t timestamp; uint32_t instance; };
UG_TOPIC(parameter_update)
