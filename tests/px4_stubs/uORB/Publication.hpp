#pragma once
#include <uORB/uORB.h>
namespace uORB
{
template<typename T>
class Publication
{
public:
	explicit Publication(const orb_metadata *meta) { (void)meta; }
	bool publish(const T &data) { (void)data; return true; }
};
}
