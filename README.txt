注：本文件是开发记录，早期把发行包叫 MCWW；自 v3.8.25.5 起统一为 OKWW-GB，
    文中出现的 MCWW 均指同一个项目。

==================================================================
 MCWW —— ok-ww + stealth 框架 自包含整合包
==================================================================

文档索引
  · 首次使用.txt      给拿到压缩包的人：三步上手、常见问题、还原
  · CHANGELOG.md      版本号规则（v<官方>.<修订位>）与完整更新日志
  · docs/GIT-LOG.md   每次 git 提交改了什么、为什么
  · docs/PACKAGE.md   分享包里到底有哪些文件、排除了什么
  · NOTICE.md         组件来源、许可证、修改记录、源码提供方式
  · 本文件            逐次升级的技术记录与各开关含义

本体版本：ok-ww 本体 v3.8.24（2026-12-09 由 v3.8.20 手动合入官方 release，当晚再从 3.8.23 升到 3.8.24），
stealthfw 2.0.0、队伍工坊 1.1.4 原样保留。

双击：MCWW 启动.cmd
  ├─ 自动提权（ok-ww 注入输入必须是管理员）
  ├─ 定位安装目录 → 本目录下的 ok-ww（不再依赖桌面上的那份）
  ├─ 复用/构建属于本包的影子运行时
  ├─ 检测面预检（11 项）
  └─ 从影子宿主启动 ok-ww

参数（和原 patch 一致）
  MCWW 启动.cmd                 正常启动
  MCWW 启动.cmd -SkipCheck      跳过预检直接启动
  MCWW 启动.cmd -Yes            预检有暴露项也照常启动
  MCWW 启动.cmd -NoLaunch       只部署 + 预检，不启动
  MCWW 启动.cmd -Restore        把 ok-ww 还原为原版（卸掉框架）
  MCWW 启动.cmd -Target "路径"  指定别的 ok-ww 安装目录

目录结构
  MCWW\
  ├── MCWW 启动.cmd          一键启动（自提权）
  ├── ok-ww\                 ok-ww 完整安装副本（820 MB，含自带 Python 运行时）
  │   └── data\apps\ok-ww\
  │       ├── working\       应用代码 + 已部署的 stealthfw
  │       └── python\        运行时（PySide6 / cv2 / openvino / onnxocr）
  ├── stealth\               原 stealth 目录 的完整副本
  │   ├── Run-OkWW.cmd run.ps1 apply.ps1 files\ restore\
  │   └── README.md STEALTH.md
  └── README.txt             本文件

相对原包做的 3 处改动（只改副本，原目录没动）
  1. run.ps1 / apply.ps1 的目录解析：优先用「本包的上一级\ok-ww」
     （原来的自动查找会命中 桌面\ok-ww），install.txt 也支持相对路径。
  2. 换了 stealth.json 的 seed → 影子运行时、中性进程名、互斥体、临时前缀
     全部重新派生，落在 %LOCALAPPDATA%\Local\Binaries\<新目录>\，
     与原来那套（%LOCALAPPDATA%\Packages\<影子目录>\）互不干扰，可同时存在。
  3. stealth.json 开关：identity.unlink_modules 打开（预检 module_list 才全绿）、
     integrate.window_sweep 关闭（这个窗口巡检会让 Qt 主窗口 3~5 秒后被关掉）。

整包搬家
  整个 MCWW 目录可以直接剪切到别的盘/路径，双击启动即可——
  没有绝对路径依赖（唯一例外：影子运行时在 %LOCALAPPDATA% 下，
  搬完第一次启动会自动重建并重新指向新位置）。

2026-12-09 升级：ok-ww 3.8.20 → 3.8.23（手动合入官方 release，非自动更新）
  - 只换应用代码：ok-ww\data\apps\ok-ww\working 下的 ok/、src/、i18n、assets、
    pyappify/、CHANGELOG、requirements.txt 全部来自官方
    ok-ww-win32-China-full-v3.8.23.zip；python 运行时与 site-packages 官方未变
    （python312.dll / python.exe 哈希一致），所以没动。
  - 原样保留：stealthfw\、stealth_main.py、stealth.json、stealth_shadow.txt、
    stealth_launch.cmd、ok_import\ok_team_workshop、configs\、logs\、cache\、
    screenshots\。
  - 重新打上的两处 config.py 改动：version = "v3.8.23"、'plugin': True
    （插件加载总开关）；另外删掉新版本自带的 'mirrorchyan_rid'（本包手动更新，
    不接 MirrorChyan 在线更新源）。
  - app.json 换成新版再把 update_method 改回 MANUAL_UPDATE；
    stealth_launch.cmd 已按新 app.json 重新生成（PYAPPIFY_APP_VERSION=v3.8.23）。
  - 适配 3.8.23 的框架变化（stealthfw/adapters.py）：
      * get_exe_by_hwnd 在 3.8.23 搬到 ok.util.win32_window，window_probe 现在
        直接 patch 那个模块（否则低权限探测挂不上）；
      * 新增 update_check 适配：关掉主窗口启动时的自动更新检查
        （影子 app 是 junction 不是 git checkout，自动检查只会报错；而且它会在
        界面语言落到 zh_CN 前先调 tr()，把 gettext 翻成 Failed 导致整个 UI 变英文）。
  - 新增 configs\ui_config.json：language=zh_CN（3.8.20 用 qfluentwidgets 默认中文，
    3.8.23 改成 AUTO 跟随系统，本机系统语言是英文，不写这个文件界面会变英文）。
  - 已验证：预检 11 项 + module_list 91 modules 全 [ok]（未提权时 elevated 一项
    按设计为 fail）；窗口标题 "Recorder v3.8.23 China"；工坊
    compatibility {'loader': 'vendored', 'helper': 'attached', 'hook': 'wrapped'}；
    新会话无 ERROR。
  - 备份：升级前的 3.8.20 备份已按用户要求于 2026-12-09 21:50 删除
    （官方 v3.8.20/v3.8.23 full 包与 OKWW-GB v1.5 都在 GitHub，可重建）。
  - 快捷方式：程序里「Create Desktop/Start Menu Shortcut」两个开关已关，
    stealth.json 里 artifacts.disable_shortcuts=true，运行时直接不写 lnk。
    启动入口只有 MCWW 启动.cmd（每次启动都双击它，它会提权→部署→预检→从影子启动）。
    想放桌面就给它建个快捷方式（右键 → 发送到 → 桌面快捷方式），不用手动设管理员，
    cmd 自己会提权。程序自动生成的 4 个 AppService*.lnk 已随备份一起删掉。
  - 打包分发：python tools\build_share_zip.py → dist\MCWW_v3.8.24_share.zip（约 300 MB）。
    会自动去掉 logs/screenshots/cache/__pycache__、本机配置（只留 ui_config.json 和
    Basic Options.json）、stealth_shadow.txt / stealth_launch.cmd、以及 stealth.json
    里的 seed —— 对方第一次启动会在他自己的 %LOCALAPPDATA% 重建影子、生成他自己的一套中性名。

2026-12-10 21:45 v3.8.25.1：移除卡死看门狗
  - `IsHungAppWindow` 那套从未抓到过现场（窗口卡死时 Python 线程一起停住；外部
    py-spy 因 unlink_modules 认不出进程），整段删除，stealth.json 的 diagnostics 一并去掉。
  - watchdog.py 只留“插件加载后安装护栏”这一件事，装完线程即退出。
  - 保留：安全删队伍、任务运行中不替换角色。

2026-12-10 17:52 撤回“切换卡顿”相关的全部尝试
  - 撤回：插件 WorkshopTab.py 的 >800 行跳过着色（已恢复插件原样）、
    watchdog 里的 slow_ui_log 计时、ui_lag 事件循环监控、stealth.json 的
    diagnostics.slow_ui_log / ui_lag_ms 两个键。
  - 保留：卡死取证（hang_dump）、工坊护栏（任务中不替换角色）、安全删队伍
    （os.replace 到 .trash）、日志页路径、自动更新检查关闭、OpenVINO 遥测、
    禁止自动建快捷方式。
  - 结论：切换卡顿定位到编辑器重绘层，不属可安全修复范围，停止折腾。

2026-12-10 17:40 修“切换队伍顿一下”（插件侧，不碰 ok-ww / 不动隐蔽层）
  - 实测：QSyntaxHighlighter 在 setPlainText 时逐 block 跑正则，252 行 12ms、2016 行 91ms、
    4032 行 184ms、上万行 500ms+，全在 GUI 线程 —— 这就是“点一下顿一下”的来源。
  - 修法：在插件自带的本地补丁区（WorkshopTab.py 的 `# >>> ok-workshop extras ...`，
    插件自更新会整段保留）加阈值 _OK_WORKSHOP_HIGHLIGHT_LIMIT = 800：超过 800 行不着色，
    纯文本显示；小文件照旧有颜色。实测同样 4032 行，加载从 184ms 降到 12.8ms。
  - 隐蔽层的 window.hide_from_capture 曾临时改成 false 做过对照，已还原为 true 并提交。

2026-12-10 17:45 版本库
  - D://MCWW 现在是 git 仓库（本地，无远程）：45.3 MB / 873 个文件 / 基线标签 v3.8.25。
  - 收录：ok-ww 代码 824 个、stealthfw 36 个、队伍工坊源码+补丁、tools、文档。
  - 不收录：python 运行时（724MB）、dist、logs/cache/screenshots/configs、
    stealth_shadow.txt / stealth_launch.cmd（本机生成）、__pycache__。
  - 注意 working/.gitignore 里官方忽略了 ok_import/，工坊是用 git add -f 强制纳入的。

2026-12-10 17:15 工坊切换卡顿的测量手段
  - 日志里没有任何 >80ms 的工坊切换记录 → 点选/加载代码本身不慢，顿感来自界面重绘。
  - 新增 ui-lag 监控：MainWindow 构造完成后装 QTimer(100ms)，事件循环被拖慢
    >120ms 就写一行 “ui event loop lag N ms”。开关 diagnostics.ui_lag_ms。
    （configure 阶段 QApplication 还没创建，直接建 QTimer 不生效，所以挂到 MainWindow 构造之后。）
  - 工坊函数计时阈值从 80ms 降到 40ms。

2026-12-10 15:05 升级 v3.8.25 + 工坊切换计时
  - 官方 3.8.25 改动 14 个文件：ok-script 3.0.24、RDP 下显卡检查异步化、WGC 切窗竞态、
    日常副本内重登修复、技能冷却 OCR 暗色回退。ok/ 只动了 start_controller、
    DeviceManager、hwnd_window、gpu_driver_settings，stealthfw 注入点全部照旧。
  - 新增 diagnostics.slow_ui_log：给工坊 _team_selected/_member_selected/
    _load_editor_code/_refresh_team_list 加计时，超过 80ms 写一行
    “workshop xxx took N ms”到日志，用来定位“切换队伍卡顿”。

2026-12-10 14:45 针对“F9 暂停后删队伍必卡死”的处理
  5) 安全删除：工坊删队伍原来是 GUI 线程里直接 shutil.rmtree，目录 ACL 异常/被占用
     时整个界面一起卡住。新增 integrate.safe_team_delete（默认 true）：
     先同盘 os.replace 秒移到 configs\custom_teams\.trash\<名字>-<时间>（只改父目录项，
     不碰子项 ACL），真正删除丢给后台线程；移不动就退化成后台删除。界面立刻返回。
     想恢复原行为：stealth.json 里 "safe_team_delete": false。
  6) 卡死取证工具：tools\dump_hang.cmd（双击、UAC 点“是”）。用 py-spy 从进程外抓
     Python 堆栈，写到 MCWW\hang-<时间>.txt 并自动打开记事本。窗口卡死时日志线程
     也会停，只有它能拿到现场。
  7) watchdog 启动时会往 logs\watchdog.log 写一行心跳，用来确认它确实起来了。

2026-12-10 13:20 追加：卡死取证 + 工坊护栏（同样只改 stealthfw）
  3) 卡死取证：新增 stealthfw\watchdog.py，后台每 2 秒用 IsHungAppWindow 检查
     自己的主窗口（任务管理器“未响应”同款判断），持续 >8 秒就把全部线程堆栈
     写进 logs\hang-<时间>.log。窗口卡死时日志线程本身也会停，只能靠这个现场快照。
     开关：stealth.json 的 diagnostics.hang_dump / hang_seconds。
  4) 工坊护栏：工坊删/存队伍会在 GUI 线程里 _reload_live_team_code，把战斗中
     已实例化的角色对象替换成新类 — 战斗线程还在用它们，最可能卡死在这里。
     新增 integrate.guard_workshop_reload（默认 true）：任务运行中跳过替换并记日志，
     下次开始任务自然用新代码。运行时给 WorkshopTab 挂补丁，插件文件不改。

2026-12-10 13:10 修两个实际影响使用的毛病（都在 stealthfw 里，没碰 ok-ww 代码）
  1) 日志页空白：ok-ww 的日志页默认读 logs\ok-script.log，而 stealthfw 第 3 步
     把日志改成了 activity-699a.log，页面永远显示“等待 ok-script.log”。
     新增 adapters.patch_log_page()：把日志页的默认路径指到真实文件。
  2) 关程序卡死/未响应：OpenVINO 的 GA4 遥测把 urlopen 丢进线程池且没设超时，
     网络不通时退出会一直等（logs\shutdown_thread_dumps.txt 里能抓到：
     backend_ga4._send_func -> urlopen -> socket.create_connection）。
     新增 adapters.patch_openvino_telemetry()：把 _send_func 置空，退出恢复正常，
     顺带满足“关遥测”。install() 里新增 telemetry 一步，configure() 里新增 log_page 一步。
  说明：工坊“删除队伍”本身在日志里没有异常记录（插件删除不打日志）；12:25 那次
  “卡死”的实际时间线是 12:25:48 关窗口 → 12:25:51 强制退出，属于上面第 2 条。

2026-12-09 22:12 再升一级：v3.8.23 → v3.8.24（同样只换应用代码）
  - 官方改动仅 12 个文件：CHANGELOG 六份、config.py、src/OnnxYolo8Detect.py、
    src/globals.py、src/task/{CultivationTask,FarmEchoTask,GalGameTask}.py；
    ok/ 框架与 python 运行时一字未动，stealthfw 的注入点全部照旧。
  - config.py 重打：version = "v3.8.24"、'plugin': True、删 mirrorchyan_rid。
  - app.json 换成 v3.8.24 + MANUAL_UPDATE；stealth_launch.cmd 已重新生成。
  - 已验证：日志 ok:runtime init v3.8.24、窗口标题 "Recorder v3.8.24 China"、
    translation installed for zh_CN、工坊兼容层正常、无 ERROR、且没有再生出任何 lnk。
  - configs\custom_teams\Hsin__ShoreKeeper__Suoming 这个目录 ACL 拒绝访问
    （工坊 22:00 导入留下的空目录），备份/读取会跳过它，新版运行不受影响。

已验证（2026-12-05）
  - 定位：<MCWW 目录>\ok-ww（不是桌面那份）
  - 影子：%LOCALAPPDATA%\Local\Binaries\ccc4268b\ClientHost.exe
          app/Lib/DLLs/Scripts 四个 junction 全部指向 MCWW\ok-ww\...
  - 预检：11 项全部 [ok]，含 module_list 90 modules、environment clean、
          command_line/working_directory 均为中性路径
  - 运行：ClientHost.exe 存活，窗口标题 "Notes v3.8.20 China"，40 秒稳定
  - 原目录未动：Desktop\ok-ww 的 stealth_shadow.txt 仍指向 Packages\<影子目录>\SessionHost.exe

注意（与框架本身无关的两点）
  - 原包 README 里的那句结论仍然成立：客户端伪装只能去掉黑名单式命中，
    内核加载回调 / 内存字符串 / 行为统计这三层覆盖不到。
  - 如果以后想更换中性名字，删掉 MCWW\ok-ww\...\working\stealth.json 里的 seed 键，
    下次启动会重新生成一套，并重建影子运行时。
------------------------------------------------------------------
 团队工坊（ok-team-workshop 1.1.4 插件）
------------------------------------------------------------------
恢复旧版 OK-WW 的「角色代码 / 团队配队工坊」：浏览社区配队、一键导入、
按角色编辑自动化代码、导出分享，并在内置代码与导入代码之间切换。

  位置         左侧导航「团队工坊」（插件自带页签，和任务/计划任务/日志同级）
  插件目录     ok-ww\data\apps\ok-ww\working\ok_import\ok_team_workshop\
  安装方式     已预装；把 zip 解压到 ok_import\ 下、目录名必须是 ok_team_workshop
  版本         1.1.4（manifest: file_name=ok_team_workshop，script_name=队伍工坊）

功能
  · 工坊浏览：按队伍/角色/作者/描述搜索，查看版本与详情
  · 一键导入：下载配队 ZIP，预览确认后导入并自动重载
  · 团队管理：新建、删除、导入本地 ZIP、导出配队
  · 代码编辑：按角色改自动化代码，可保存为导入代码，或重置回内置代码
  · 内置/导入切换：单个队伍切换，也可一键切换全部队伍
  · Ask AI：把当前代码和提示词复制到剪贴板，交给 AI 修改
  · 插件内更新：左侧「更新插件」检查 GitHub Release 并暂存，重启生效

日志确认（logs\ok-script.log）
  Loading imported script '队伍工坊' from ...\ok_import\ok_team_workshop
  ok-workshop compatibility: {'loader': 'vendored', 'helper': 'attached', 'hook': 'wrapped'}

注意事项
  · 目录名与 manifest 的 file_name 必须一致（ok_team_workshop，下划线），
    否则主程序直接跳过，日志只留一行 Plugin folder must match its manifest file_name
  · 配队本质是 Python 代码，导入前请确认来源可信，重要配队先导出备份
  · 插件只增加一个页面，不改主程序、不读游戏内存
  · 更新/删除：退出 OK-WW 后替换或删除 ok_import\ok_team_workshop，再启动