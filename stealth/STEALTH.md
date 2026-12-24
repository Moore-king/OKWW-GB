# stealthfw 技术说明（v2 · 独立框架）

> 2026-12-14 审计更新：文档与实现对齐（ConsoleHost 影子宿主 / Programs 中性目录 /
> 巡检标题含版本号也收敛）。机制本身没变，v2 的分层与边界描述继续有效。

`ok` / `pyappify` 源码零修改。所有能力在 `working\stealthfw\` 里，通过运行时属性替换与
配置注入生效，进程结束即失效，不留补丁文件。

---

## 一、为什么这么分层

内核级反作弊（鸣潮为腾讯 AntiCheatExpert）能读到的东西里，**只有内核记录无法在用户态改写**：

| 数据源 | 能否用户态伪造 | 本框架对策 |
|---|---|---|
| `EPROCESS` 镜像路径（创建时记录） | **否** | 改启动位置：影子运行时（`shadow.py`） |
| `PEB.ProcessParameters`（命令行/环境/当前目录） | 是 | `identity.py` 重写 |
| `PEB.Ldr` 模块链表 | 是 | `identity.unlink_module`（退出恢复） |
| 窗口类名 / 标题 / 是否参与截屏 | 是 | `win_guard.py` + `adapters.patch_overlay_class` |
| `NtUserPostMessage` / `SendInput` 调用 | 部分（只绕用户态钩子） | `native.gui_call` 自建 syscall 存根 |
| 对外部进程的访问权限 | 是 | `proc_guard.py`（只 `QUERY_LIMITED_INFORMATION`） |
| 磁盘 / 注册表 / 网络痕迹 | 是 | `artifact_guard.py` |

所以策略是两条腿：**换地方启动**（解决内核路径）＋ **运行时重写呈现层**（解决其余）。

---

## 二、启动链路

```
Run-OkWW.cmd  (提权)
   └─ run.ps1  (部署 / 预检 / 启动)
        └─ working\stealth_launch.cmd   (设置环境变量 + cd 到影子 app)
             └─ %LOCALAPPDATA%\Programs\<中性hex目录>\ConsoleHost.exe  startup.py
                  └─ runpy → working\stealth_main.py
                       ├─ stealthfw.install()      进程身份 / 窗口 / 输入 / 日志 / 遥测
                       ├─ from config import config  （原样）
                       ├─ stealthfw.configure(config)  注入输入后端 / 标题 / 采集顺序
                       └─ OK(config).start()        原版框架，任务逻辑不动
```

影子目录（目录联接 + 宿主独立拷贝，几乎零额外磁盘）：

```
%LOCALAPPDATA%\Programs\<中性hex目录>\      （位置与 hex 名按安装路径稳定派生，不随每次启动变化）
    ConsoleHost.exe      ← pythonw.exe 独立拷贝 + 版本资源中性化（v3.8.30.21：
                           FileDescription 等换成系统 conhost 身份，任务管理器
                           进程名不再显示 "Python"；代价是文件哈希与官方 pythonw
                           不再一致。v4.0.1.04 起不再每次启动自动加 Defender 排除项，
                           需要时由用户手动把安装目录加排除）
    python312.dll / python3.dll / vcruntime140*.dll
    Lib / DLLs / Scripts / tcl   ← junction 指向原运行时
    app                          ← junction 指向 working
    startup.py                   ← 加载器（chdir + runpy stealth_main.py）
    owner.txt                    ← 影子目录归属标记（repair 用；hex 编码，v3.8.30.23 起不再明文）
    app.json                     ← 中性化副本（PEB 里的变量指向它）
```

效果：`sys.executable`、`sys.prefix`、镜像路径、当前目录全部落在中性目录，
而 stdlib / site-packages / 资源目录经 junction 正常解析（numpy/cv2/PySide6 实测可用）。

---

## 三、对接层（adapters.py）

**这是唯一碰别人代码的地方，且只做属性替换**：

| 步骤 | 目标 | 手段 | 效果 |
|---|---|---|---|
| `input` | `win32gui.PostMessage` | 换 syscall 直发 | `NtUserPostMessage` 直接下发，不被 user32 钩子记录 |
| `window_probe` | `ok.util.window.get_exe_by_hwnd` | 低权限查询 | 不再对游戏进程要 `PROCESS_VM_READ` |
| `logger` | `ok.util.logger.config_logger` | 注入中性名 | `logs\runtime-9e26.log` |
| `mutex_owner` | `ok.util.process._read_owner_info/_read_owner_pid/_retain_mutex` | 统一改名 | `%TEMP%` 里不再有 `ok-script-*.pid` |
| `shortcut` | `pyappify.create_shortcut` | 注入 name/target/arguments/icon | `ConsoleHost.lnk` → 影子宿主（旧文档写 SessionHost.lnk，已随宿主改名同步） |
| `overlay_class` | `win32_gdi._window_class_name` | 改值 | 覆盖层类名 `FrameSinkHost_00a2` |
| `window_title` | `QWidget.setWindowTitle` / `QWindow.setTitle` | 包一层 | 写入源头拦截：标题含产品关键词或版本号（`Recorder v3.8.30.21 China`）当场换中性名；普通对话框标题原样保留。巡检追不上 Qt 内部重设标题，源头拦截才是根治 |
| `window_icon` | `QWidget.setWindowIcon` / `QWindow.setIcon` | 包一层 | 窗口图标一律换进程内绘制的中性图标（32x32 圆角方块）；exe 层的图标资源由 verres 换成 conhost 图标组（v3.8.30.23） |
| `analytics` | `ok.util.Analytics.Analytics.__init__` | 置空 | 遥测不上报 |
| `legacy_input` | `user32.BlockInput`、`genshin.SendInput` | 替换 | `BlockInput` 特征消失 |
| `capture_jitter` | `BaseCaptureMethod.get_frame` | 包一层 | 每帧按概率加 1~6ms 抖动 |
| `window_sweep` | 自身窗口 | 后台线程巡检 | 中性标题（含版本号收敛：标题出现 `v\d+.\d+` 一律改中性名，每轮复核应用重设）/ `WS_EX_TOOLWINDOW` / `WDA_EXCLUDEFROMCAPTURE` |

每个替换都带 `_sfw` 标记，重复安装跳过；`adapters.uninstall()` 可整体撤回。

---

## 四、参数（`working\stealth.json`）

```jsonc
{
  "enabled": true,                  // 总开关
  "seed": "e9e9…",                  // 所有伪装名的种子；删掉=整套换名（需 prepare --force）
  "identity": {
    "scrub_command_line": true,
    "scrub_environment": true,      // PATH 只删含产品名的段，其余保留（adb/启动器要用）
    "scrub_current_directory": true,
    "spoof_image_path": false,      // 故意关闭：PEB 与内核路径不一致本身更可疑
    "unlink_modules": ["python312.dll", "python3.dll"],
    "neutral_thread_names": true,
    "restore_on_exit": true
  },
  "window":   { "hide_from_capture": true, "toolwindow": true, "disguise_title": true,
                "title": null, "sweep_seconds": 5.0 },
  "input":    { "direct_syscall": true, "humanize": true, "jitter_ms": [2, 16],
                "avoid_block_input": true,
                "activate_before_input": true,   // 改 false 可减少 WM_ACTIVATE 流量
                "sendinput_syscall": true },
  "capture":  { "prefer": ["WGC","WGC_HDR","BitBlt_RenderFull"], "jitter": true,
                "sweep_every": 0.125, "max_extra_ms": 6.0 },
  "artifacts":{ "sanitize_logs": true, "disable_analytics": true, "disable_update": true,
                "scrub_shell_history": true, "scrub_userassist": false },
  "integrate": { /* 每个 adapter 一个开关，见 adapters.py */ }
}
```

调参口诀：想更隐蔽 → `activate_before_input: false`、`capture.prefer` 只留 WGC；
怀疑输入不生效 → 先把它改回 `true`；怀疑某层有副作用 → 把 `integrate.<名字>` 置 false。

---

## 五、边界（客户端伪装到不了的地方）

1. **内核镜像加载回调**：`PsSetLoadImageNotifyRoutine` 在 `Qt6Core.dll`/`cv2.pyd`/`openvino.dll`
   被映射的瞬间就被驱动看到。摘模块链表是"事后"动作，只影响事后枚举。
2. **内核钩子 vs 用户态钩子**：syscall 存根只绕 user-mode 钩子；win32k 侧记录照样成立，
   而且"消息没有 RIT 硬件来源"这个事实无法伪造。
3. **内存字符串**：堆里有 `assets\templates\*.png`、任务类名、窗口匹配规则，内存扫描不需要钩子。
4. **行为 / 服务端统计**：固定路线、毫秒级反应、每天十几小时、同账号同节奏 —— 客户端无解。
5. **磁盘**：安装目录仍叫 `ok-ww`，`assets\templates` 几千张模板、CHANGELOG 带产品名。

实测加固后仍可见的模块指纹（90 个模块中的一部分）：

```
cv2.pyd   openvino.dll   tbb12.dll   _pyopenvino.cp312-win_amd64.pyd
Qt6Core.dll   Qt6Widgets.dll   Qt6Gui.dll   QtCore.pyd   QtWidgets.pyd
```

结论：**能去掉黑名单式命中，不能保证不封号。** 要实质改变结论只有两条路：
双机（游戏机 + 采集卡 + 硬件 HID）或接受行为层风险。

---

## 六、还有哪些可以继续推

| 方向 | 手段 | 代价 |
|---|---|---|
| 真硬件输入 | Arduino/Kmbox HID 键鼠 | 要买硬件；输入来源判定基本无解 |
| 双机分离 | 采集卡 + B 机跑识别，A 机只跑游戏 | 千元级硬件 + 改动 capture/interaction 后端 |
| 行为随机化 | 任务间隔/路线顺序/每日时长抖动 | 纯代码，收益最大（服务端统计是主因） |
| 扩展摘链 | 把 Qt/cv2/openvino 也摘出 Ldr | 只影响事后枚举，对加载回调无效 |
| 进程对象隐藏 | 自签驱动摘 `ActiveProcessLinks` | 需关 DSE，风险高 |
| 安装目录改名 | 改目录 + `prepare --force` | 一次性，收益明显 |

---

## 附：v4.0.1.04 P0 收敛（2026-12-24）

- 影子目录 / 宿主名 / 加载器 / 日志基名 / 窗口类按**安装路径**稳定派生；只有窗口标题、互斥体、
  临时前缀随每次启动 seed 轮换。`seed_rotator` 清扫保留当前稳定影子目录，不再每启重建。
- `run.ps1` 不再调用 `Add-MpPreference`；管理员首次启动一次性清理历史影子路径排除项并写标记
  （`working/cache/defender_exclusions_cleaned.flag`），之后启动不查询、不修改排除列表。
- 目录链接失败时 `Lib` / `app` 直接报错（写入安装根 `stealth_build.log`），不再静默 copytree；
  只有 `DLLs` / `Scripts` / `tcl` 允许 ≤64MB 降级复制。
- `artifact_guard` 只匹配工作目录、影子目录与安装根已知启动器/解释器的精确路径；UserAssist
  注册表清理默认关闭（`artifacts.scrub_userassist=true` 开启）。
- 回归测试：`ok-ww\data\apps\ok-ww\python\python.exe -m unittest discover -s tools\tests -p "test_stealthfw.py"`。


---

## 附：v4.0.1.05 P1 中期优化（2026-12-24）

- **启动链（P1-6）**：seed 轮换 + 影子 repair/清扫/日志清理合并为一个 Python 准备进程
  （`stealthfw/launch_prep.py`，run.ps1 一次调用）；`启动.cmd` / `Run-OkWW.cmd` 通过环境变量
  把脚本入口交给系统外壳，子进程命令行不再出现安装路径/stealth 目录；自检进程也用 base64
  代码 + 环境变量传参。入口仍不可避免留在父 cmd 与安装目录解释器镜像路径中（无原生启动器时）。
- **自检（P1-7）**：明确输出「仅用户态；内核/内存/行为层不验证」；新增 `shadow_mode`、
  `shadow_count`、`logs`、`defender_exclusions`、`process_chain`、`window_class` 检查；JSON 增加
  `scope.verified/not_verified`。`defender_exclusions` 非管理员显示 unverified 不算失败。
- **插件浮窗白名单（P1-8）**：插件创建浮窗（如后续 keybar）后调用
  `stealthfw.win_guard.register_overlay(widget)` 登记，或使用 Qt `WindowTransparentForInput`
  （带 `WS_EX_TRANSPARENT`）即可被周期窗口巡检跳过，不会自动加 toolwindow/截屏排除/改名。
- **串流模块懒加载（P1-9）**：`adapters.py` 默认不再导入 `moonlight_stream` / `browser_stream`，
  仅在重新启用对应补丁时才导入；`uninstall()` 只撤销已加载的模块。

---

## 附：v4.0.1.07 行为层低风险第一批（2026-12-24）

- **任务等待双侧有界抖动**（`stealthfw/rhythm.py` + `adapters.patch_task_wait_jitter`）：
  中档（2~5s）与超长档（≥5s，纯流程间隔）50% 小幅提前 / 50% 重尾延后，提前上限
  `behavior.task_wait_medium_early=0.03` / `behavior.task_wait_long_early=0.06`（且不低于原时长 50%），
  延后仍用 `task_wait_max_extra=0.30` / `task_wait_long_extra=0.35`；**短档与微档（战斗内）只加不减**，
  绝不提前、不加停顿；`debug_mode` 保持精确；所有参数 0=关。
- **非战斗流程停顿**：中/超长档每次有 `behavior.pause_prob=0.06` 概率追加
  `behavior.pause_ms=[100,700]` 停顿；每 `behavior.rest_every=25` 次流程等待追加
  `behavior.rest_ms=[400,1200]` 长停顿（周期计数模块级，短/微档不计数）。
- **输入同毫秒保护**：`input.min_gap_ms=1.0` 保证相邻输入消息不落同一毫秒。
- **行为观测**：`stealthfw/behavior_stats.py` 每会话向 `logs/behavior_stats.jsonl` 写一行 JSON
  （duration/tasks/sleeps/by_tier/sleep_interval_s/inputs.interval_ms；保留最近
  `behavior.stats_max_sessions=200` 条；`behavior.stats_enabled=false` 可关），只读不参与决策。
