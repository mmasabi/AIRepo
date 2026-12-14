"""PX4 backend: emits a work-queue module for src/modules/<name>/.

The module subscribes to the uORB topics its rules need, evaluates the rules
at a fixed rate on the low-priority work queue, and acts by publishing
vehicle_command (mode changes, disarm) or mavlink_log messages.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..expr import Dialect, SignalRef, emit, signals_used
from ..spec import Action, Spec

STALE_US = 2_000_000  # treat a topic as missing if older than this


@dataclass(frozen=True)
class Topic:
    orb_id: str
    header: str
    struct: str

    @property
    def member(self) -> str:
        return f"_{self.orb_id}"


BATTERY = Topic("battery_status", "battery_status", "battery_status_s")
LPOS = Topic("vehicle_local_position", "vehicle_local_position", "vehicle_local_position_s")
HOME = Topic("home_position", "home_position", "home_position_s")
GPS = Topic("vehicle_gps_position", "sensor_gps", "sensor_gps_s")
STATUS = Topic("vehicle_status", "vehicle_status", "vehicle_status_s")
LAND = Topic("vehicle_land_detected", "vehicle_land_detected", "vehicle_land_detected_s")
RC = Topic("input_rc", "input_rc", "input_rc_s")


def fresh(t: Topic) -> str:
    return f"{t.member}.timestamp != 0 && hrt_elapsed_time(&{t.member}.timestamp) < {STALE_US}"


def signal_cpp(s: SignalRef) -> tuple[str, str, str, list[Topic]]:
    """Returns (c++ type, value expression, validity expression, topics)."""
    b, lp, h, g, st, ld, rc = (t.member for t in (BATTERY, LPOS, HOME, GPS, STATUS, LAND, RC))
    k = s.key
    if k == "battery.voltage":
        return "float", f"{b}.voltage_v", f"{fresh(BATTERY)} && {b}.connected", [BATTERY]
    if k == "battery.current_a":
        return "float", f"{b}.current_a", f"{fresh(BATTERY)} && {b}.current_a >= 0.f", [BATTERY]
    if k == "battery.remaining_pct":
        return "float", f"{b}.remaining * 100.f", f"{fresh(BATTERY)} && {b}.remaining >= 0.f", [BATTERY]
    if k == "position.alt_rel_m":
        return "float", f"-({lp}.z - {h}.z)", f"{fresh(LPOS)} && {lp}.z_valid && {h}.valid_lpos", [LPOS, HOME]
    if k == "home.distance_m":
        return ("float", f"hypotf({lp}.x - {h}.x, {lp}.y - {h}.y)",
                f"{fresh(LPOS)} && {lp}.xy_valid && {h}.valid_lpos", [LPOS, HOME])
    if k == "velocity.groundspeed_mps":
        return "float", f"hypotf({lp}.vx, {lp}.vy)", f"{fresh(LPOS)} && {lp}.v_xy_valid", [LPOS]
    if k == "gps.fix_type":
        return "float", f"static_cast<float>({g}.fix_type)", fresh(GPS), [GPS]
    if k == "gps.num_sats":
        return "float", f"static_cast<float>({g}.satellites_used)", fresh(GPS), [GPS]
    if k == "vehicle.armed":
        return "bool", f"{st}.arming_state == vehicle_status_s::ARMING_STATE_ARMED", fresh(STATUS), [STATUS]
    if k == "vehicle.in_air":
        return "bool", f"!{ld}.landed", fresh(LAND), [LAND]
    if k == "rc.ch":
        i = s.index
        return ("float", f"static_cast<float>({rc}.values[{i - 1}])",
                f"{fresh(RC)} && !{rc}.rc_lost && {rc}.channel_count >= {i}", [RC])
    raise ValueError(k)


def cpp_float(v: float) -> str:
    r = repr(float(v))
    return (r if ("e" in r or "." in r) else r + ".0") + "f"


def cpp_string(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("%", "%%") + '"'


def param_member(p_name: str, prefix: str) -> str:
    return f"_param_{(prefix + p_name).lower()}"


def _action(a: Action) -> list[str]:
    if a.kind == "set_mode":
        if a.mode == "RTL":
            return ["send_vehicle_command(vehicle_command_s::VEHICLE_CMD_NAV_RETURN_TO_LAUNCH);"]
        if a.mode == "LAND":
            return ["send_vehicle_command(vehicle_command_s::VEHICLE_CMD_NAV_LAND);"]
        # LOITER / HOLD: custom mode AUTO (4) / sub-mode LOITER (3), see px4_custom_mode.h
        return ["send_vehicle_command(vehicle_command_s::VEHICLE_CMD_DO_SET_MODE, 1.f, 4.f, 3.f); // Hold"]
    if a.kind == "message":
        fn = "mavlink_log_info" if a.severity == "info" else "mavlink_log_critical"
        return [f"{fn}(&_mavlink_log_pub, {cpp_string(a.text)});"]
    if a.kind == "disarm":
        return ["send_vehicle_command(vehicle_command_s::VEHICLE_CMD_COMPONENT_ARM_DISARM, 0.f);"]
    raise ValueError(f"{a.kind} not supported on PX4")


def generate(spec: Spec, version: str) -> dict[str, str]:
    n, cls = spec.name, spec.class_name
    used = spec.signals_used()
    sig_info = {s.id: signal_cpp(s) for s in used}
    topics: list[Topic] = [STATUS]  # always needed to address vehicle_command
    for _, _, _, ts in sig_info.values():
        for t in ts:
            if t not in topics:
                topics.append(t)
    interval_us = round(1_000_000 / spec.rate_hz)

    d = Dialect(
        and_="&&", or_="||", not_="!", ne="!=", true="true", false="false",
        number=cpp_float,
        signal=lambda s: s.id,
        param=lambda name: f"{param_member(name, spec.param_prefix)}.get()",
    )
    header_comment = f"/**\n * @file {n}.hpp\n * Generated by uavgen {version}. Edit the spec and regenerate.\n"
    if spec.description:
        header_comment += "".join(f" * {line}\n" for line in spec.description.splitlines())
    header_comment += " */\n"

    # ---------------- header
    hpp = [header_comment, "#pragma once", "",
           "#include <px4_platform_common/defines.h>",
           "#include <px4_platform_common/module.h>",
           "#include <px4_platform_common/module_params.h>",
           "#include <px4_platform_common/px4_work_queue/ScheduledWorkItem.hpp>",
           "#include <drivers/drv_hrt.h>",
           "#include <systemlib/mavlink_log.h>",
           "#include <uORB/Publication.hpp>",
           "#include <uORB/Subscription.hpp>",
           "#include <uORB/SubscriptionInterval.hpp>",
           "#include <uORB/topics/parameter_update.h>",
           "#include <uORB/topics/vehicle_command.h>"]
    for h in sorted({t.header for t in topics}):
        hpp.append(f"#include <uORB/topics/{h}.h>")
    hpp += ["", "using namespace time_literals;", "",
            f"class {cls} : public ModuleBase<{cls}>, public ModuleParams, public px4::ScheduledWorkItem",
            "{", "public:",
            f"\t{cls}();",
            f"\t~{cls}() override = default;", "",
            "\tstatic int task_spawn(int argc, char *argv[]);",
            "\tstatic int custom_command(int argc, char *argv[]);",
            "\tstatic int print_usage(const char *reason = nullptr);", "",
            "\tbool init();",
            "\tint print_status() override;", "",
            "private:",
            "\tvoid Run() override;",
            "\tbool edge(int i, bool cond, hrt_abstime now, hrt_abstime hold_us, bool once);",
            "\tvoid send_vehicle_command(uint32_t cmd, float p1 = NAN, float p2 = NAN, float p3 = NAN);", "",
            "\tstruct RuleState {",
            "\t\thrt_abstime since{0};",
            "\t\tbool fired{false};",
            "\t\tuint32_t count{0};",
            "\t};", "",
            f"\tstatic constexpr int RULE_COUNT = {len(spec.rules)};",
            "\tRuleState _rules[RULE_COUNT] {};", "",
            "\torb_advert_t _mavlink_log_pub{nullptr};",
            "\tuORB::Publication<vehicle_command_s> _vehicle_command_pub{ORB_ID(vehicle_command)};",
            "\tuORB::SubscriptionInterval _parameter_update_sub{ORB_ID(parameter_update), 1_s};"]
    for t in topics:
        hpp.append(f"\tuORB::Subscription _{t.orb_id}_sub{{ORB_ID({t.orb_id})}};")
    for t in topics:
        hpp.append(f"\t{t.struct} {t.member}{{}};")
    if spec.params:
        hpp += ["", "\tDEFINE_PARAMETERS("]
        decls = [f"\t\t(ParamFloat<px4::params::{p.full_name}>) {param_member(p.name, spec.param_prefix)}"
                 for p in spec.params]
        hpp.append(",\n".join(decls))
        hpp.append("\t)")
    hpp += ["};", ""]

    # ---------------- source
    cpp = [f"/**\n * @file {n}.cpp\n * Generated by uavgen {version}. Edit the spec and regenerate.\n */\n",
           f'#include "{n}.hpp"', "",
           "#include <math.h>", "",
           f"{cls}::{cls}() :",
           "\tModuleParams(nullptr),",
           "\tScheduledWorkItem(MODULE_NAME, px4::wq_configurations::lp_default)",
           "{", "}", "",
           f"bool {cls}::init()",
           "{",
           f"\tScheduleOnInterval({interval_us}); // {spec.rate_hz:g} Hz",
           "\treturn true;",
           "}", "",
           f"bool {cls}::edge(int i, bool cond, hrt_abstime now, hrt_abstime hold_us, bool once)",
           "{",
           "\tRuleState &st = _rules[i];", "",
           "\tif (!cond) {",
           "\t\tst.since = 0;", "",
           "\t\tif (!once) {",
           "\t\t\tst.fired = false;",
           "\t\t}", "",
           "\t\treturn false;",
           "\t}", "",
           "\tif (st.since == 0) {",
           "\t\tst.since = now;",
           "\t}", "",
           "\tif (!st.fired && (now - st.since) >= hold_us) {",
           "\t\tst.fired = true;",
           "\t\tst.count++;",
           "\t\treturn true;",
           "\t}", "",
           "\treturn false;",
           "}", "",
           f"void {cls}::send_vehicle_command(uint32_t cmd, float p1, float p2, float p3)",
           "{",
           "\tvehicle_command_s vcmd{};",
           "\tvcmd.command = cmd;",
           "\tvcmd.param1 = p1;",
           "\tvcmd.param2 = p2;",
           "\tvcmd.param3 = p3;",
           "\tvcmd.param4 = NAN;",
           "\tvcmd.param5 = static_cast<double>(NAN);",
           "\tvcmd.param6 = static_cast<double>(NAN);",
           "\tvcmd.param7 = NAN;",
           f"\tvcmd.target_system = {STATUS.member}.system_id;",
           f"\tvcmd.target_component = {STATUS.member}.component_id;",
           f"\tvcmd.source_system = {STATUS.member}.system_id;",
           "\tvcmd.source_component = 1;",
           "\tvcmd.from_external = false;",
           "\tvcmd.timestamp = hrt_absolute_time();",
           "\t_vehicle_command_pub.publish(vcmd);",
           "}", "",
           f"void {cls}::Run()",
           "{",
           "\tif (should_exit()) {",
           "\t\tScheduleClear();",
           "\t\texit_and_cleanup();",
           "\t\treturn;",
           "\t}", "",
           "\tif (_parameter_update_sub.updated()) {",
           "\t\tparameter_update_s pupdate;",
           "\t\t_parameter_update_sub.copy(&pupdate);",
           "\t\tupdateParams();",
           "\t}", ""]
    for t in topics:
        cpp.append(f"\t_{t.orb_id}_sub.update(&{t.member});")
    cpp += ["", "\tconst hrt_abstime now = hrt_absolute_time();", ""]
    for sid, (ctype, value, valid, _) in sig_info.items():
        cpp.append(f"\tconst bool {sid}_ok = {valid};")
        cpp.append(f"\tconst {ctype} {sid} = {value};")
    for i, r in enumerate(spec.rules):
        sigs = [s.id for s in signals_used(r.condition)]
        guard = " && ".join(f"{s}_ok" for s in sigs)
        cond = emit(r.condition, d)
        hold_us = round(r.for_s * 1_000_000)
        cpp += ["", f"\t// rule {r.name}: {r.when}",
                f"\tconst bool c{i} = {'(' + guard + ') && ' if guard else ''}{cond};", "",
                f"\tif (edge({i}, c{i}, now, {hold_us}, {'true' if r.once else 'false'})) {{"]
        for a in r.actions:
            for line in _action(a):
                cpp.append(f"\t\t{line}")
        cpp.append("\t}")
    cpp += ["}", "",
            f"int {cls}::print_status()",
            "{"]
    for i, r in enumerate(spec.rules):
        cpp.append(f'\tPX4_INFO("rule {r.name}: fired %u times, %s", (unsigned)_rules[{i}].count, '
                   f'_rules[{i}].since != 0 ? "condition true" : "idle");')
    cpp += ["\treturn 0;", "}", "",
            f"int {cls}::task_spawn(int argc, char *argv[])",
            "{",
            f"\t{cls} *instance = new {cls}();", "",
            "\tif (instance) {",
            "\t\t_object.store(instance);",
            "\t\t_task_id = task_id_is_work_queue;", "",
            "\t\tif (instance->init()) {",
            "\t\t\treturn PX4_OK;",
            "\t\t}", "",
            "\t} else {",
            '\t\tPX4_ERR("alloc failed");',
            "\t}", "",
            "\tdelete instance;",
            "\t_object.store(nullptr);",
            "\t_task_id = -1;", "",
            "\treturn PX4_ERROR;",
            "}", "",
            f"int {cls}::custom_command(int argc, char *argv[])",
            "{",
            '\treturn print_usage("unknown command");',
            "}", "",
            f"int {cls}::print_usage(const char *reason)",
            "{",
            "\tif (reason) {",
            '\t\tPX4_WARN("%s\\n", reason);',
            "\t}", "",
            f"\tPRINT_MODULE_DESCRIPTION(R\"DESCR_STR(\n### Description\n{spec.description or n}\n"
            "Generated by uavgen.\n)DESCR_STR\");", "",
            f'\tPRINT_MODULE_USAGE_NAME("{n}", "uavgen");',
            '\tPRINT_MODULE_USAGE_COMMAND("start");',
            "\tPRINT_MODULE_USAGE_DEFAULT_COMMANDS();", "",
            "\treturn 0;",
            "}", "",
            f'extern "C" __EXPORT int {n}_main(int argc, char *argv[])',
            "{",
            f"\treturn {cls}::main(argc, argv);",
            "}", ""]

    # ---------------- params
    params = [f"/**\n * @file {n}_params.c\n * Generated by uavgen {version}.\n */\n"]
    for p in spec.params:
        params.append("/**")
        params.append(f" * {p.description or p.full_name}")
        params.append(" *")
        if p.min is not None:
            params.append(f" * @min {p.min:g}")
        if p.max is not None:
            params.append(f" * @max {p.max:g}")
        params.append(" * @decimal 2")
        params.append(f" * @group {spec.class_name}")
        params.append(" */")
        params.append(f"PARAM_DEFINE_FLOAT({p.full_name}, {cpp_float(p.default)});")
        params.append("")

    srcs = [f"{n}.cpp", f"{n}.hpp"]
    cmake = (f"# Generated by uavgen {version}\n"
             "px4_add_module(\n"
             f"\tMODULE modules__{n}\n"
             f"\tMAIN {n}\n"
             "\tSRCS\n" + "".join(f"\t\t{s}\n" for s in srcs) +
             "\tDEPENDS\n\t\tpx4_work_queue\n)\n")
    kconfig = (f"menuconfig MODULES_{n.upper()}\n"
               f"\tbool \"{n}\"\n"
               "\tdefault n\n"
               "\t---help---\n"
               f"\t\t{(spec.description.splitlines() or [n])[0]} (generated by uavgen)\n")

    files = {
        f"{n}/{n}.hpp": "\n".join(hpp),
        f"{n}/{n}.cpp": "\n".join(cpp),
        f"{n}/CMakeLists.txt": cmake,
        f"{n}/Kconfig": kconfig,
    }
    if spec.params:
        files[f"{n}/{n}_params.c"] = "\n".join(params)
    return files
