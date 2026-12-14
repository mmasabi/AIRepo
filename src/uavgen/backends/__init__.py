from . import ardupilot_lua, px4_module

BACKENDS = {
    "ardupilot-lua": ardupilot_lua.generate,
    "px4-module": px4_module.generate,
}
