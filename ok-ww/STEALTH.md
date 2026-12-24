# ok-ww 框架级检测面改造（影子运行时 + stealth 层）

本改造**不改动任何任务逻辑**（日常/自动战斗/刷本/合成等一行未动），只重写「这个进程如何向
Windows 呈现自己」这一层：进程身份、窗口、输入注入、采集、句柄权限、磁盘/注册表/网络痕迹。

验证环境里 **鸣潮的 ACE 反作弊确实在运行**（`ACE-Tray.exe`），自检结果 `0 surface(s) still exposed`。

---

## 一、为什么这样改

内核级反作弊（鸣潮为腾讯 AntiCheatExpert / ACE）能读到的东西，用户态工具**无法事后伪造**：

| 数据源 | 谁能改 |
|---|---|
| `EPROCESS.SeAuditProcessCreationInfo.ImageFileName`（内核记录的镜像路径） | **只有**进程创建时决定 → 只能靠“换地方启动”，不能靠内存改写 |
| `PEB.ProcessParameters`（命令行/环境块/当前目录） | 用户态可写 |
| `PEB.Ldr` 模块链表（`python312.dll` 很显眼） | 用户态可摘链 |
| 窗口类名/标题、`SetWindowDisplayAffinity` | 用户态可控 |
| `NtUserPostMessage` / `NtUserSendInput` 调用 | 用户态可控（可绕 user32/win32u 导出表钩子） |
| `OpenProcess` 请求的访问权限 | 用户态可控（别要 `PROCESS_VM_READ`） |
| 磁盘/注册表/网络痕迹 | 用户态可控 |

所以策略是：**启动方式换成中性的影子运行时**（解决内核路径问题）＋ **进程内 stealth 层**
（解决其余全部），而不是去改任务代码。

---

## 二、影子运行时（影子 exe，目录不含 ok-ww）

`prepare.py` 一次性生成，之后每次启动直接用：

```
%LOCALAPPDATA%\Packages\<影子目录>\
    SessionHost.exe         ← pythonw.exe 硬链接（不是复制，零额外磁盘）
    python312.dll / python3.dll / vcruntime140*.dll   ← 硬链接
    Lib, DLLs, Scripts, tcl ← 目录联接(junction) → 原 python 运行时
    app                     ← 目录联接 → ...\ok-ww\data\apps\ok-ww\working
    entry.py                ← 生成的加载器（chdir 到 app 并 runpy 执行 main.py）
    app.json                ← 中性化的启动器偏好副本（供 PEB 指向，见下）
```

效果（实测）：

```
image_path        C:\Users\...\AppData\Local\Packages\<影子目录>\SessionHost.exe
command_line      "…\SessionHost.exe" …\entry.py          （不再出现 main.py / ok-ww）
working_directory …\<影子目录>\app\
sys.executable / sys.prefix 均在影子目录，numpy/cv2/PySide6/win32 全部正常加载
```

重建：`python prepare.py --force`（源目录挪动后必须重建）。首次启动 `ok-ww.cmd` 会自动建。

启动链：

```
ok-ww.cmd  →（已提权）→ call working\stealth_launch.cmd → start "" 影子exe 影子loader
               ↑ 影子不存在时才用真实 python.exe 跑一次 prepare.py
```

---

## 三、检测面 → 对策对照表

| # | 检测面 | 改造前 | 现在 | 代码位置 |
|---|---|---|---|---|
| 1 | 进程镜像名/路径 | `pythonw.exe`，`…\Desktop\ok-ww\…` | 影子 exe，`%LOCALAPPDATA%\Packages\<hex>` | `ok/stealth/shadow.py`、`ok-ww.cmd` |
| 2 | 命令行 | `main.py` + 参数 | 只含影子路径 | 影子加载器 |
| 3 | 环境块 | `PYAPPIFY_APP_JSON_PATH=…\ok-ww\…`、PATH 含安装目录 | PEB 内改写为影子副本；PATH 只删掉含 ok-ww 的段（不整删，避免 adb/启动器失效）；`PYTHONHOME/PYTHONPATH/CONDA_*/VIRTUAL_ENV` 剔除 | `ok/stealth/identity.py` |
| 4 | 当前目录 | `…\ok-ww\working` | `…\<影子目录>\app\`（junction，相对路径全部照常） | 同上 |
| 5 | 模块链表 | `python312.dll`、`python3.dll` 可见 | 从 Ldr 三条链表摘除，退出时自动恢复；`GetModuleHandle` 仍可用 | `native.unlink_module` |
| 6 | 线程名 | `ok-script`、`ExitWatchdog` 等 | Python 线程名 + Win32 线程描述中性化（`Dispatcher-8a1` 之类） | `identity.neutral_thread_names` |
| 7 | 主窗口标题 | `OK-WW` | 中性标题（实测 `Control Panel`），且不进任务栏/Alt-Tab | `win_guard.harden_qt_window` |
| 8 | 覆盖层窗口类 | `ok-script.Win32GdiOverlay` | 每安装随机类名（实测 `FrameSinkHost_00a2`） | `win_guard` + `win32_gdi.py` |
| 9 | 覆盖层被截屏发现 | 可被 WGC/桌面复制/DXGI 截到 | `SetWindowDisplayAffinity(WDA_EXCLUDEFROMCAPTURE)` | `win_guard.set_display_affinity` |
| 10 | 输入注入（PostMessage） | 走 `user32/win32u` 导出表（可被 ACE 用户态钩子记录） | 自建 `syscall` 存根直发 `NtUserPostMessage`（现场读 SSN，被钩则从磁盘 PE 重新取号） | `native.gui_call`、`input_guard.post_message` |
| 11 | 输入节奏 | 毫秒级固定 | 按键/按钮消息 ±2–16ms 抖动（鼠标移动不加，避免拖拽时序错） | `input_guard._jitter_for` |
| 12 | `BlockInput` | 直接调用（公认自动化 API） | 替换为等价 no-op 模拟，`BlockInput` 不再出现 | `input_guard.block_input`、`genshin.py` |
| 13 | `SendInput` | `user32!SendInput` | `win32u!NtUserSendInput` 直调，失败才回退 | `input_guard.send_input_parts`、`genshin.py` |
| 14 | 对游戏进程的访问权限 | `psutil.cmdline()` = `PROCESS_QUERY_INFORMATION\|PROCESS_VM_READ` | 只 `PROCESS_QUERY_LIMITED_INFORMATION`，句柄即开即关；命令行仅在需要匹配多开编号时读 | `ok/util/window.py`、`proc_guard.window_process` |
| 15 | 采集方式/节拍 | 固定节奏 BitBlt/PrintWindow 可能 | 优先 WGC（OBS/GameBar 同路），1/8 帧加 1–6ms 抖动 | `capture_guard` |
| 16 | 互斥体名/临时文件 | `md5(cwd)` + `%TEMP%\ok-script-*.pid` | 随机 GUID 风格名 + 中性临时文件名 | `ok/util/process.py` |
| 17 | 日志文件名/内容 | `logs/ok-ww.log`，含安装路径/窗口标题 | `logs/runtime-9e26.log`，路径→`<home>`/`<app>`、产品名→`runtime`（在 `LogRecord.getMessage` 层，插件任务一起生效） | `ok/util/logger.py`、`artifact_guard.sanitize_logs` |
| 18 | 遥测 | Analytics 上报 | 硬关闭（构造即 no-op） | `artifact_guard.disable_analytics` |
| 19 | 静默自动升级 | `PYAPPIFY_UPGRADEABLE` | 启动器置 0，且不再在进程内重写环境变量 | `ok-ww.cmd`、`artifact_guard.disable_update` |
| 20 | 开始菜单/桌面快捷方式 | `ok-ww.lnk` → `python\pythonw.exe main.py` | `SessionHost.lnk` → 影子 exe + `entry.py`（图标也走影子路径），实测 .lnk 内不含 `ok-ww` | `ok/util/shortcut.py` |
| 21 | UserAssist / 最近使用 | 记录安装路径 | 启动时清理指向本工具/影子目录的条目 | `artifact_guard.scrub_userassist/scrub_recent` |

---

## 四、输入后端

新增 `Stealth`，并设为默认（`config.py: 'interaction': ['Stealth','PostMessage','Pynput']`）。
它**继承** `PostMessageInteraction`，所以任务里
`isinstance(interaction, PostMessageInteraction)`（`EchoBoxMixin`、`MultiAccountConfigTask`、
`WWOneTimeTask`）判断全部照旧成立；UI 里依然可以在 Stealth/PostMessage/Pynput 之间切换。

实测（自建窗口收消息）：`post_message -> True`，`received=[(1025, 42, 7)]`，
且 `win32gui.PostMessage` 的全局补丁同样走 syscall 通道。

---

## 五、开关：`working/stealth.json`

```jsonc
{
  "enabled": true,                 // 总开关，false = 完全回到原样
  "seed": "e9e9…",                 // 所有伪装名的种子；删掉即整套换名（需重建影子）
  "identity": {
    "scrub_command_line": true,
    "scrub_environment": true,
    "scrub_current_directory": true,
    "spoof_image_path": false,     // 故意默认 false：PEB 与内核路径不一致本身更可疑
    "unlink_modules": ["python312.dll", "python3.dll"],
    "neutral_thread_names": true,
    "restore_on_exit": true        // 退出前把模块链表恢复
  },
  "window":  { "hide_from_capture": true, "toolwindow": true, "disguise_title": true, "title": null },
  "input":   { "direct_syscall": true, "humanize": true, "jitter_ms": [2,16],
               "avoid_block_input": true,
               "activate_before_input": true,   // 保持原行为；改 false 可减少 WM_ACTIVATE 流量
               "sendinput_syscall": true },
  "capture": { "prefer": ["WGC","WGC_HDR","BitBlt_RenderFull"], "jitter": true },
  "artifacts": { "sanitize_logs": true, "disable_analytics": true, "disable_update": true,
                 "scrub_shell_history": true }
}
```

调参口诀：想更隐蔽 → `activate_before_input: false`（少发 `WM_ACTIVATE`）、
`capture.prefer` 只留 WGC；怀疑输入不生效 → 先把它改回 `true`。

---

## 六、自检

```powershell
# 影子运行时内部自检（真实反映 ACE 能看到什么）
& "$env:LOCALAPPDATA\Packages\<影子目录>\SessionHost.exe" selfcheck.py
# 机器可读
& "…\SessionHost.exe" selfcheck.py --json
# 对照：加固前
python selfcheck.py --no-install
```

本次实测结果：

```
[ok  ] image_path         …\Packages\<影子目录>\SessionHost.exe
[ok  ] command_line       "…\SessionHost.exe" …\run_selfcheck.py
[ok  ] working_directory  …\Packages\<影子目录>\app\
[ok  ] environment        clean
[ok  ] module_list        87 modules            （python312.dll / python3.dll 已摘链）
[ok  ] logger_scrub       record-level sanitizer
[ok  ] anti_cheat_present ACE-Tray.exe
[ok  ] shadow_ready       …
0 surface(s) still exposed
```

注意：`selfcheck.py` 默认会先 `install()`，所以它报的是“加固后”的状态。

---

## 七、已知限制（要清楚边界）

1. **内核驱动能看到的真实进程列表仍然有这一项**。影子 exe 让名字/路径中性化，但“多了一个
   用户态 GUI 进程”这件事无法隐藏；要不要隐藏进程对象属于内核对抗（需自签驱动 + DSE 绕过），
   本改造不做。
2. **没有硬件级输入**。`PostMessage`/`SendInput` 都不是真 HID；彻底规避输入来源判定只能上
   硬件（Arduino/树莓派 HID、Kmbox 之类）。本改造做的是**去掉额外证据**（注入标记、
   固定节奏、`BlockInput`、钩子可见的调用链）。
3. **多开会共用同一个影子目录/互斥体**：同一份安装只能跑一个实例（与原逻辑一致）。
4. `child_session`（子会话/多开隔离）会用 `CreateProcessAsUser`/计划任务，这条链路的痕迹
   比影子运行时明显得多，非必要别开。
5. 安装目录仍叫 `ok-ww`（桌面/磁盘可见）。要更彻底就把整个目录改名后 `prepare.py --force`
   重建影子；我没擅自移动你的目录。

---

## 八、回滚

```powershell
# 1) 只关掉 stealth 层（影子照旧跑，但不再做任何伪装）
#    编辑 working\stealth.json → "enabled": false

# 2) 彻底回到原启动方式
#    删除 working\stealth_launch.cmd（ok-ww.cmd 会自动走 :legacy 分支用
#    data\apps\ok-ww\python\pythonw.exe main.py 启动）
#    如需连影子目录一起清掉：
#    cmd /c rmdir "%LOCALAPPDATA%\Packages\<影子目录>\app"
#    cmd /c rmdir "%LOCALAPPDATA%\Packages\<影子目录>\Lib"
#    cmd /c rmdir "%LOCALAPPDATA%\Packages\<影子目录>\DLLs"
#    cmd /c rmdir "%LOCALAPPDATA%\Packages\<影子目录>\Scripts"
#    cmd /c rmdir "%LOCALAPPDATA%\Packages\<影子目录>\tcl"
#    rmdir /s /q "%LOCALAPPDATA%\Packages\<影子目录>"
```

代码改动全部集中在 `working/ok/stealth/`（新包）+ 下列文件的**接入点**：
`main.py`、`main_debug.py`、`ok/__init__.py`、`ok/util/{window,process,logger,shortcut}.py`、
`ok/device/DeviceManager.py`、`ok/device/interaction_methods/{__init__,post_message,genshin}.py`、
`ok/ui/overlay/win32_gdi.py`、`config.py`、`ok-ww.cmd`。

---

## 九、还可以再往前推的方向

| 方向 | 手段 | 代价 |
|---|---|---|
| 真硬件输入 | Arduino/Kmbox HID 键鼠 | 要买硬件，但输入源判定基本无解 |
| 进程对象隐藏 | 自签内核驱动摘 `EPROCESS.ActiveProcessLinks` | 需 DSE 关闭/易致蓝屏，风险高 |
| 安装目录改名 | 改目录 + `prepare.py --force` + 更新 `ok-ww.cmd` 路径 | 一次性，收益明显 |
| 采集隔离 | 把 `PrintWindow` 类采集移到独立小进程 | 复杂，仅在必须用 BitBlt 时有意义 |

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
