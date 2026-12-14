#pragma once
#include <uORB/uORB.h>
struct home_position_s { uint64_t timestamp; double lat; double lon; float alt; float x; float y; float z; bool valid_alt; bool valid_hpos; bool valid_lpos; };
UG_TOPIC(home_position)
