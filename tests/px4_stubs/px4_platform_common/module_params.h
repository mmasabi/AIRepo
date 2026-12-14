#pragma once
// Stub of PX4's ModuleParams. The test writes px4_parameters_stub.h with
// `namespace px4 { enum class params { NAME, ... }; }` for the spec's params.
#include <px4_parameters_stub.h>
class ModuleParams
{
public:
	explicit ModuleParams(ModuleParams *parent) { (void)parent; }
	virtual ~ModuleParams() = default;
protected:
	void updateParams() {}
};
template<px4::params P> struct ParamFloat { float get() const { return 0.f; } };
template<px4::params P> struct ParamInt { int32_t get() const { return 0; } };
// DEFINE_PARAMETERS((ParamFloat<px4::params::X>) _x, ...)  ->  ParamFloat<...> _x; ...
#define UG_UNPAREN(...) __VA_ARGS__
#define UG_DECL(x) UG_UNPAREN x;
#define UG_FE_1(m, x) m(x)
#define UG_FE_2(m, x, ...) m(x) UG_FE_1(m, __VA_ARGS__)
#define UG_FE_3(m, x, ...) m(x) UG_FE_2(m, __VA_ARGS__)
#define UG_FE_4(m, x, ...) m(x) UG_FE_3(m, __VA_ARGS__)
#define UG_FE_5(m, x, ...) m(x) UG_FE_4(m, __VA_ARGS__)
#define UG_FE_6(m, x, ...) m(x) UG_FE_5(m, __VA_ARGS__)
#define UG_FE_7(m, x, ...) m(x) UG_FE_6(m, __VA_ARGS__)
#define UG_FE_8(m, x, ...) m(x) UG_FE_7(m, __VA_ARGS__)
#define UG_PICK(_1, _2, _3, _4, _5, _6, _7, _8, N, ...) N
#define DEFINE_PARAMETERS(...) UG_PICK(__VA_ARGS__, UG_FE_8, UG_FE_7, UG_FE_6, UG_FE_5, UG_FE_4, UG_FE_3, UG_FE_2, UG_FE_1)(UG_DECL, __VA_ARGS__)
