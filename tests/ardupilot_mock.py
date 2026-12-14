"""Run generated ArduPilot Lua scripts in Lua 5.4 against a mock scripting API.

The mock mirrors the bindings uavgen emits (battery, ahrs, gps, arming,
vehicle, rc, gcs, SRV_Channels, relay, param, millis). Tests set vehicle
state on ``sim.state`` and call ``sim.step(dt)`` to advance the scheduler.
"""

from __future__ import annotations

import lupa.lua54 as lupa

MOCK = r"""
state = {
  t_ms = 0,
  battery_healthy = true, voltage = 16.0, current = 5.0, remaining = 80,
  alt_down = 0.0, home_set = true, home_dist = 0.0, groundspeed = 0.0,
  gps_status = 3, sats = 12,
  armed = false, flying = false,
  rc = {},
}
log = { modes = {}, texts = {}, servos = {}, relays = {}, disarms = 0 }
params = {}

local function u32(v)
  return { tofloat = function(self) return v end, toint = function(self) return math.floor(v) end }
end
function millis() return u32(state.t_ms) end

battery = {}
function battery:healthy(i) return state.battery_healthy end
function battery:voltage(i) return state.voltage end
function battery:current_amps(i) return state.current end
function battery:capacity_remaining_pct(i) return state.remaining end

local function vec(len) return { length = function(self) return len end } end
local function loc(d) return { get_distance = function(self, other) return d end } end
ahrs = {}
function ahrs:get_relative_position_D_home() if state.home_set then return state.alt_down end return nil end
function ahrs:get_location() return loc(state.home_dist) end
function ahrs:get_home() if state.home_set then return loc(0) end return nil end
function ahrs:groundspeed_vector() return vec(state.groundspeed) end

gps = {}
function gps:primary_sensor() return 0 end
function gps:status(i) return state.gps_status end
function gps:num_sats(i) return state.sats end

arming = {}
function arming:is_armed() return state.armed end
function arming:disarm() log.disarms = log.disarms + 1; state.armed = false; return true end

vehicle = {}
function vehicle:get_likely_flying() return state.flying end
function vehicle:set_mode(m) table.insert(log.modes, m); return true end

rc = {}
function rc:get_pwm(ch) return state.rc[ch] or 0 end

gcs = {}
function gcs:send_text(sev, text) table.insert(log.texts, { sev = sev, text = text }) end

SRV_Channels = {}
function SRV_Channels:set_output_pwm_chan_timeout(ch, pwm, timeout)
  table.insert(log.servos, { ch = ch, pwm = pwm, timeout = timeout })
end

relay = {}
function relay:on(n) table.insert(log.relays, { n = n, on = true }) end
function relay:off(n) table.insert(log.relays, { n = n, on = false }) end

local tables = {}
param = {}
function param:add_table(key, prefix, n)
  if tables[key] then return false end
  tables[key] = prefix; return true
end
function param:add_param(key, idx, name, default)
  local prefix = tables[key]
  if prefix == nil then return false end
  if #(prefix .. name) > 16 then return false end
  params[prefix .. name] = default; return true
end
function param:get(name) return params[name] end
function param:set(name, v) params[name] = v; return true end
function Parameter(name)
  assert(params[name] ~= nil, "no such param " .. name)
  return { get = function(self) return params[name] end, set = function(self, v) params[name] = v end }
end
"""


class Sim:
    def __init__(self, lua_source: str):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(MOCK)
        self.state = self.lua.globals().state
        self.log = self.lua.globals().log
        chunk = self.lua.compile(lua_source)  # raises on syntax error
        self.fn, self.delay = chunk()
        self.next_ms = self.state.t_ms + self.delay

    def step(self, seconds: float):
        """Advance simulated time, running the script whenever it is due."""
        end = self.state.t_ms + seconds * 1000
        while self.next_ms <= end:
            self.state.t_ms = self.next_ms
            self.fn, self.delay = self.fn()
            self.next_ms = self.state.t_ms + self.delay
        self.state.t_ms = end

    def set(self, **kw):
        for k, v in kw.items():
            self.state[k] = v

    def set_rc(self, ch: int, pwm: int):
        self.state.rc[ch] = pwm

    @property
    def modes(self) -> list[int]:
        return list(self.log.modes.values())

    @property
    def texts(self) -> list[str]:
        return [t.text for t in self.log.texts.values()]

    @property
    def servos(self) -> list[tuple[int, int]]:
        return [(s.ch, s.pwm) for s in self.log.servos.values()]

    def param(self, name: str):
        return self.lua.globals().params[name]

    def set_param(self, name: str, value: float):
        self.lua.globals().params[name] = value
