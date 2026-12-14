#pragma once
#include <uORB/uORB.h>
struct vehicle_command_s {
	uint64_t timestamp; double param5; double param6; float param1; float param2; float param3; float param4; float param7;
	uint32_t command; uint8_t target_system; uint8_t target_component; uint8_t source_system; uint16_t source_component;
	uint8_t confirmation; bool from_external;
	static constexpr uint32_t VEHICLE_CMD_NAV_RETURN_TO_LAUNCH = 20;
	static constexpr uint32_t VEHICLE_CMD_NAV_LAND = 21;
	static constexpr uint32_t VEHICLE_CMD_DO_SET_MODE = 176;
	static constexpr uint32_t VEHICLE_CMD_COMPONENT_ARM_DISARM = 400;
};
UG_TOPIC(vehicle_command)
