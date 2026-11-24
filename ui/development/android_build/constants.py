COMMANDS = [
    # 设备信息
    ("设备信息", "查看已连接设备", "adb devices -l", "列出当前连接的 Android 设备"),
    ("设备信息", "查看设备状态", "adb get-state", "查看当前设备连接状态"),
    ("设备信息", "查看设备序列号", "adb get-serialno", "获取设备序列号"),
    ("设备信息", "查看 Android 版本", "adb shell getprop ro.build.version.release", "获取 Android 系统版本"),
    ("设备信息", "查看 SDK 版本", "adb shell getprop ro.build.version.sdk", "获取 Android SDK API 级别"),
    ("设备信息", "查看设备型号", "adb shell getprop ro.product.model", "获取设备型号"),
    ("设备信息", "查看设备厂商", "adb shell getprop ro.product.manufacturer", "获取设备制造商"),
    ("设备信息", "查看设备品牌", "adb shell getprop ro.product.brand", "获取设备品牌"),
    ("设备信息", "查看系统指纹", "adb shell getprop ro.build.fingerprint", "获取系统 Build Fingerprint"),
    ("设备信息", "查看设备运行时间", "adb shell uptime", "查看设备开机运行时间"),

    # 应用管理
    ("应用管理", "查看全部应用包名", "adb shell pm list packages", "列出设备上的全部应用包名"),
    ("应用管理", "查看第三方应用", "adb shell pm list packages -3", "只列出第三方安装的应用"),
    ("应用管理", "查看系统应用", "adb shell pm list packages -s", "只列出系统应用"),
    ("应用管理", "查看应用 APK 路径", "adb shell pm path <包名>", "将 <包名> 替换为实际包名"),
    ("应用管理", "查看应用详细信息", "adb shell dumpsys package <包名>", "查看指定应用的详细信息"),
    ("应用管理", "启动指定应用", "adb shell monkey -p <包名> 1", "将 <包名> 替换为实际包名"),
    ("应用管理", "强制停止应用", "adb shell am force-stop <包名>", "强制停止指定应用"),
    ("应用管理", "安装 APK", 'adb install "C:\\路径\\应用.apk"', "将路径替换为实际 APK 文件路径"),
    ("应用管理", "覆盖安装 APK", 'adb install -r "C:\\路径\\应用.apk"', "保留应用数据并覆盖安装"),
    ("应用管理", "卸载应用", "adb uninstall <包名>", "卸载指定应用"),
    ("应用管理", "清除应用数据", "adb shell pm clear <包名>", "清除指定应用的数据和缓存"),

    # 日志调试
    ("日志调试", "实时查看日志", "adb logcat", "持续输出设备日志，使用停止按钮结束。"),
    ("日志调试", "查看已有日志", "adb logcat -d", "导出当前日志缓冲区内容"),
    ("日志调试", "清空日志缓冲区", "adb logcat -c", "清除设备当前日志缓冲区"),
    ("日志调试", "日志显示时间", "adb logcat -v time", "以时间格式输出日志"),
    ("日志调试", "只看错误日志", "adb logcat *:E", "只显示 Error 及以上级别日志"),
    ("日志调试", "按 TAG 过滤日志", "adb logcat -s <TAG>", "将 <TAG> 替换为实际日志 TAG"),
    ("日志调试", "查看 Activity 信息", "adb shell dumpsys activity activities", "查看当前 Activity 任务栈等信息"),
    ("日志调试", "查看 Window 信息", "adb shell dumpsys window", "查看窗口和焦点相关信息"),

    # 文件操作
    ("文件操作", "查看存储目录", "adb shell ls -la /sdcard/", "列出设备内部共享存储目录"),
    ("文件操作", "查看当前目录", "adb shell pwd", "查看设备 Shell 当前工作目录"),
    ("文件操作", "查看存储空间", "adb shell df -h", "查看设备文件系统空间使用情况"),
    ("文件操作", "创建目录", "adb shell mkdir -p /sdcard/test", "在设备上创建目录"),
    ("文件操作", "推送文件到设备", 'adb push "C:\\本地文件路径" "/sdcard/"', "将电脑文件复制到设备"),
    ("文件操作", "从设备拉取文件", 'adb pull "/sdcard/文件路径" "C:\\本地保存路径"', "将设备文件复制到电脑"),
    ("文件操作", "读取设备文件", "adb shell cat <设备文件路径>", "将路径替换为实际文件路径"),
    ("文件操作", "删除设备文件", "adb shell rm <设备文件路径>", "删除设备上的指定文件，请谨慎使用。"),

    # 系统信息
    ("系统信息", "查看全部系统属性", "adb shell getprop", "查看设备全部系统属性"),
    ("系统信息", "查看电池信息", "adb shell dumpsys battery", "查看电池状态、电量和温度等信息"),
    ("系统信息", "查看内存信息", "adb shell cat /proc/meminfo", "查看 Linux 内存信息"),
    ("系统信息", "查看应用内存", "adb shell dumpsys meminfo <包名>", "将 <包名> 替换为实际包名"),
    ("系统信息", "查看 CPU 信息", "adb shell cat /proc/cpuinfo", "查看 CPU 型号和核心信息"),
    ("系统信息", "查看 CPU 使用情况", "adb shell dumpsys cpuinfo", "查看系统进程 CPU 使用情况"),
    ("系统信息", "查看温控信息", "adb shell dumpsys thermalservice", "查看设备温度和温控状态"),
    ("系统信息", "查看电源信息", "adb shell dumpsys power", "查看电源管理相关信息"),
    ("系统信息", "查看服务列表", "adb shell service list", "列出系统 Binder 服务"),

    # 屏幕显示
    ("屏幕显示", "查看屏幕分辨率", "adb shell wm size", "查看设备当前屏幕分辨率"),
    ("屏幕显示", "查看屏幕密度", "adb shell wm density", "查看设备当前屏幕 DPI"),
    ("屏幕显示", "获取屏幕截图", "adb shell screencap -p /sdcard/screen.png", "将截图保存到设备 /sdcard/screen.png"),
    ("屏幕显示", "拉取屏幕截图", 'adb pull /sdcard/screen.png "C:\\screen.png"', "将设备截图复制到电脑"),
    ("屏幕显示", "查看屏幕亮度", "adb shell settings get system screen_brightness", "读取当前屏幕亮度值"),
    ("屏幕显示", "开始屏幕录制", "adb shell screenrecord /sdcard/demo.mp4", "开始录屏，使用停止按钮结束"),
    ("屏幕显示", "发送返回键", "adb shell input keyevent 4", "模拟 Android 返回键"),
    ("屏幕显示", "发送 Home 键", "adb shell input keyevent 3", "模拟 Android Home 键"),
    ("屏幕显示", "发送电源键", "adb shell input keyevent 26", "模拟电源键，可能会改变屏幕状态。"),

    # 网络信息
    ("网络信息", "查看 IP 地址", "adb shell ip addr", "查看设备网络接口和 IP 地址"),
    ("网络信息", "查看路由信息", "adb shell ip route", "查看设备网络路由"),
    ("网络信息", "查看网络连接", "adb shell dumpsys connectivity", "查看 Android 网络连接状态"),
    ("网络信息", "查看端口转发", "adb forward --list", "查看当前 ADB forward 规则"),
    ("网络信息", "查看反向端口转发", "adb reverse --list", "查看当前 ADB reverse 规则"),

    # 进程管理
    ("进程管理", "查看全部进程", "adb shell ps -A", "列出设备当前运行的进程"),
    ("进程管理", "查看进程状态", "adb shell top -n 1", "查看一次进程资源使用情况"),
    ("进程管理", "查看 Activity 服务", "adb shell dumpsys activity services", "查看 ActivityManager 中的服务信息"),
]

CATEGORIES = [
    "全部命令",
    "设备信息",
    "应用管理",
    "日志调试",
    "文件操作",
    "系统信息",
    "屏幕显示",
    "网络信息",
    "进程管理",
]
