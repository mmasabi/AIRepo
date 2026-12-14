#pragma once
#include <uORB/Subscription.hpp>
namespace uORB
{
class SubscriptionInterval : public Subscription
{
public:
	SubscriptionInterval(const orb_metadata *meta, uint64_t interval_us = 0) : Subscription(meta) { (void)interval_us; }
};
}
