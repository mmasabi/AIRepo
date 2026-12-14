#pragma once
#include <atomic>
#include <px4_platform_common/defines.h>
static constexpr int task_id_is_work_queue = -2;
template<class T>
class ModuleBase
{
public:
	virtual ~ModuleBase() = default;
	static int main(int argc, char *argv[]) { return T::task_spawn(argc, argv); }
	virtual int print_status() { return 0; }
protected:
	bool should_exit() const { return false; }
	static void exit_and_cleanup() {}
	static std::atomic<T *> _object;
	static int _task_id;
};
template<class T> std::atomic<T *> ModuleBase<T>::_object{nullptr};
template<class T> int ModuleBase<T>::_task_id = -1;
#define PRINT_MODULE_DESCRIPTION(x) (void)(x)
#define PRINT_MODULE_USAGE_NAME(a, b) (void)(a), (void)(b)
#define PRINT_MODULE_USAGE_COMMAND(a) (void)(a)
#define PRINT_MODULE_USAGE_DEFAULT_COMMANDS()
