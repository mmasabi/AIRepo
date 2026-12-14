#pragma once
#include <cstdint>
struct orb_metadata { const char *o_name; };
#define ORB_ID(name) (&__orb_##name)
#define UG_TOPIC(name) static const orb_metadata __orb_##name{#name};
