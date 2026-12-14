#pragma once
#include <cstdint>
typedef uint64_t hrt_abstime;
inline hrt_abstime hrt_absolute_time() { return 0; }
inline hrt_abstime hrt_elapsed_time(const hrt_abstime *then) { return hrt_absolute_time() - *then; }
namespace time_literals { constexpr hrt_abstime operator ""_s(unsigned long long s) { return s * 1000000ULL; } }
