#pragma once
#include <uORB/uORB.h>
namespace uORB
{
class Subscription
{
public:
	explicit Subscription(const orb_metadata *meta, uint8_t instance = 0) { (void)meta; (void)instance; }
	bool update(void *dst) { (void)dst; return false; }
	bool updated() { return false; }
	bool copy(void *dst) { (void)dst; return false; }
};
}
