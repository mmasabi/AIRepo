#pragma once
#include <cstdint>
namespace px4
{
namespace wq_configurations { struct wq_config_t { const char *name; }; static constexpr wq_config_t lp_default{"wq:lp_default"}; }
class ScheduledWorkItem
{
public:
	ScheduledWorkItem(const char *name, const wq_configurations::wq_config_t &config) { (void)name; (void)config; }
	virtual ~ScheduledWorkItem() = default;
	void ScheduleOnInterval(uint32_t interval_us, uint32_t delay_us = 0) { (void)interval_us; (void)delay_us; }
	void ScheduleClear() {}
protected:
	virtual void Run() = 0;
};
}
