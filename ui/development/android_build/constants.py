COMMANDS = [
    # 设备信息
    ("设备信息", "查看已连接设备", "adb devices -l", "列出已连接设备及其状态"),
    ("设备信息", "查看设备状态", "adb get-state", "获取当前设备连接状态"),
    ("设备信息", "查看设备序列号", "adb get-serialno", "获取当前设备序列号"),
    ("设备信息", "查看 Android 版本", "adb shell getprop ro.build.version.release", "获取 Android 系统版本"),
    ("设备信息", "查看 SDK 版本", "adb shell getprop ro.build.version.sdk", "获取 Android SDK API 级别"),
    ("设备信息", "查看设备型号", "adb shell getprop ro.product.model", "获取设备型号"),
    ("设备信息", "查看设备厂商", "adb shell getprop ro.product.manufacturer", "获取设备制造商"),
    ("设备信息", "查看设备品牌", "adb shell getprop ro.product.brand", "获取设备品牌"),
    ("设备信息", "查看系统指纹", "adb shell getprop ro.build.fingerprint", "获取系统构建指纹"),
    ("设备信息", "查看设备运行时间", "adb shell uptime", "获取设备开机运行时间"),

    # 应用管理
    ("应用管理", "查看全部应用包名", "adb shell pm list packages", "列出设备上的全部应用"),
    ("应用管理", "查看第三方应用", "adb shell pm list packages -3", "列出第三方安装的应用"),
    ("应用管理", "查看系统应用", "adb shell pm list packages -s", "列出系统预装应用"),
    ("应用管理", "查看应用 APK 路径", "adb shell pm path <包名>", "获取指定应用的 APK 路径"),
    ("应用管理", "查看应用详细信息", "adb shell dumpsys package <包名>", "查看指定应用的详细信息"),
    ("应用管理", "启动指定应用", "adb shell monkey -p <包名> 1", "启动指定应用"),
    ("应用管理", "强制停止应用", "adb shell am force-stop <包名>", "强制停止指定应用"),
    ("应用管理", "安装 APK", 'adb install "C:\\路径\\应用.apk"', "安装本地 APK 文件"),
    ("应用管理", "覆盖安装 APK", 'adb install -r "C:\\路径\\应用.apk"', "保留应用数据并覆盖安装"),
    ("应用管理", "卸载应用", "adb uninstall <包名>", "卸载指定应用"),
    ("应用管理", "清除应用数据", "adb shell pm clear <包名>", "清除指定应用的全部数据"),

    # 日志调试
    ("日志调试", "实时查看日志", "adb logcat", "实时输出设备日志"),
    ("日志调试", "查看已有日志", "adb logcat -d", "导出当前日志缓冲区"),
    ("日志调试", "清空日志缓冲区", "adb logcat -c", "清除设备日志缓冲区"),
    ("日志调试", "日志显示时间", "adb logcat -v time", "以时间格式显示日志"),
    ("日志调试", "只看错误日志", 'adb logcat "*:E"', "仅显示错误及以上级别日志"),
    ("日志调试", "按 TAG 过滤日志", "adb logcat -s <TAG>", "仅显示指定 TAG 的日志"),
    ("日志调试", "查看 Activity 信息", "adb shell dumpsys activity activities", "查看 Activity 任务栈信息"),
    ("日志调试", "查看 Window 信息", "adb shell dumpsys window", "查看窗口及焦点信息"),

    # 文件操作
    ("文件操作", "查看存储目录", "adb shell ls -la /sdcard/", "列出设备共享存储目录"),
    ("文件操作", "查看当前目录", "adb shell pwd", "获取当前 Shell 工作目录"),
    ("文件操作", "查看存储空间", "adb shell df -h", "查看文件系统空间使用情况"),
    ("文件操作", "创建目录", "adb shell mkdir -p /sdcard/test", "创建指定目录"),
    ("文件操作", "推送文件到设备", 'adb push "C:\\本地文件路径" "/sdcard/"', "将本地文件复制到设备"),
    ("文件操作", "从设备拉取文件", 'adb pull "/sdcard/文件路径" "C:\\本地保存路径"', "将设备文件复制到电脑"),
    ("文件操作", "读取设备文件", "adb shell cat <设备文件路径>", "输出指定文件内容"),
    ("文件操作", "删除设备文件", "adb shell rm <设备文件路径>", "删除设备上的指定文件"),

    # 系统信息
    ("系统信息", "查看全部系统属性", "adb shell getprop", "列出设备全部系统属性"),
    ("系统信息", "查看电池信息", "adb shell dumpsys battery", "查看电池状态及电量信息"),
    ("系统信息", "查看内存信息", "adb shell cat /proc/meminfo", "查看系统内存信息"),
    ("系统信息", "查看应用内存", "adb shell dumpsys meminfo <包名>", "查看指定应用内存占用"),
    ("系统信息", "查看 CPU 信息", "adb shell cat /proc/cpuinfo", "查看 CPU 型号及核心信息"),
    ("系统信息", "查看 CPU 使用情况", "adb shell dumpsys cpuinfo", "查看进程 CPU 使用情况"),
    ("系统信息", "查看温控信息", "adb shell dumpsys thermalservice", "查看设备温控状态"),
    ("系统信息", "查看电源信息", "adb shell dumpsys power", "查看系统电源管理信息"),
    ("系统信息", "查看服务列表", "adb shell service list", "列出系统 Binder 服务"),

    # 屏幕显示
    ("屏幕显示", "查看屏幕分辨率", "adb shell wm size", "查看当前逻辑屏幕分辨率"),
    ("屏幕显示", "查看屏幕密度", "adb shell wm density", "查看当前逻辑屏幕密度"),
    ("屏幕显示", "获取屏幕截图", "adb shell screencap -p /sdcard/screen.png", "将屏幕截图保存到设备"),
    ("屏幕显示", "拉取屏幕截图", 'adb pull /sdcard/screen.png "C:\\screen.png"', "将设备截图保存到电脑"),
    ("屏幕显示", "查看屏幕亮度", "adb shell settings get system screen_brightness", "获取当前屏幕亮度值"),
    ("屏幕显示", "开始屏幕录制", "adb shell screenrecord /sdcard/demo.mp4", "录制设备屏幕并保存为视频"),
    ("屏幕显示", "发送返回键", "adb shell input keyevent 4", "模拟按下 Android 返回键"),
    ("屏幕显示", "发送 Home 键", "adb shell input keyevent 3", "模拟按下 Android Home 键"),
    ("屏幕显示", "发送电源键", "adb shell input keyevent 26", "模拟按下设备电源键"),

    # 网络信息
    ("网络信息", "查看 IP 地址", "adb shell ip addr", "查看网络接口及 IP 地址"),
    ("网络信息", "查看路由信息", "adb shell ip route", "查看设备网络路由"),
    ("网络信息", "查看网络连接", "adb shell dumpsys connectivity", "查看网络连接状态"),
    ("网络信息", "查看端口转发", "adb forward --list", "列出 ADB 正向端口转发规则"),
    ("网络信息", "查看反向端口转发", "adb reverse --list", "列出 ADB 反向端口转发规则"),

    # 进程管理
    ("进程管理", "查看全部进程", "adb shell ps -A", "列出设备当前运行的进程"),
    ("进程管理", "查看进程状态", "adb shell top -n 1", "查看进程资源使用情况"),
    ("进程管理", "查看 Activity 服务", "adb shell dumpsys activity services", "查看 ActivityManager 服务信息"),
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
