#pragma once
#include <uORB/uORB.h>
struct input_rc_s { uint64_t timestamp; uint16_t values[18]; uint8_t channel_count; bool rc_lost; };
UG_TOPIC(input_rc)
