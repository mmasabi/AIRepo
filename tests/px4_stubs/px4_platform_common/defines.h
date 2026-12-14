#pragma once
#include <cmath>
#include <cstdint>
#include <cstdio>
#define PX4_OK 0
#define PX4_ERROR (-1)
#define __EXPORT __attribute__((visibility("default")))
#define PX4_INFO(...) printf(__VA_ARGS__)
#define PX4_WARN(...) printf(__VA_ARGS__)
#define PX4_ERR(...) printf(__VA_ARGS__)
#ifndef MODULE_NAME
#define MODULE_NAME "test"
#endif
