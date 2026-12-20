# Moonlight 串流模式使用说明

> **【状态：未完善，当前版本默认停用（维护者 2026-12-19 决定）】**
> Moonlight 适配未跑通（能截图但问题多），本功能相关补丁已默认停用，
> 代码保留等人开发。当前推荐的串流方案见 [browser-streaming.md](browser-streaming.md)。
> 以下说明保留，供后续开发参考。

> 形态：一台电脑跑两摊事——**主机（物理机）跑鸣潮 + Sunshine**，**虚拟机跑 okwwgb + Moonlight**。
> okwwgb 在虚拟机里对"Moonlight 串流窗口"截图、发前台键鼠输入，输入经 Moonlight 传回主机游戏。
> 本功能全部在应用层（config.py）实现，零 ok/ 框架改动。

## 主机端（物理机）

1. 安装 [Sunshine](https://github.com/LizardByte/Sunshine)，Web 管理页（默认 https://localhost:47990）里配置好显示/音频捕获；
2. 建议直接串流 **Desktop**（整个桌面），或在 Sunshine 里添加"鸣潮"应用（启动 exe 填游戏的 `Wuthering Waves Game\Wuthering Waves.exe`）；
3. 防火墙放行 Sunshine 的端口（安装器默认会加）。

## 虚拟机端（跑 okwwgb）

1. 安装 [Moonlight](https://moonlight-stream.org/)（moonlight-qt），**先完成一次配对**：
   Moonlight 里能搜索到主机、输入 PIN 完成配对（这步只需做一次）；
2. 打开 okwwgb → 设置 → **Moonlight Streaming** 分组：
   - **启用 Moonlight 串流模式**：打开（**切换后需重启软件生效**）；
   - **Moonlight 程序路径**：留空自动查找（PATH / 常见安装目录 / 注册表），找不到再手填 moonlight-qt.exe 完整路径；
   - **Sunshine 主机地址**：主机 IP（如 192.168.1.100）；留空则"启动"只拉起 Moonlight 界面、不自动串流；
   - **串流应用名**：与 Sunshine 里的应用名一致，默认 `Desktop`；
   - **串流命令行参数**：默认 `--1080 --display-mode borderless`（无边框最利于截图）；
3. 重启 okwwgb → 游戏窗口下拉里会出现 **Moonlight 的串流窗口**，选中它；
4. 想让 okwwgb 一启动就自动串流：把设置里的"**程序启动后自动启动游戏**"也打开——
   启动链路会自动执行 `moonlight-qt.exe stream <主机> <应用名> <参数>`，窗口稳定后即就绪；
   右上角"启动鸣潮 F9"按钮同一条链路。

## 串流模式下的行为差异（自动切换，无需手配）

| 项 | 普通模式 | Moonlight 串流模式 |
|---|---|---|
| 游戏窗口定位 | Client-Win64-Shipping.exe（UnrealWindow） | moonlight-qt.exe 串流窗口 |
| 启动目标 | Wuthering Waves.exe（库罗启动器） | moonlight-qt.exe + stream 参数 |
| 交互方式 | StealthPostMessage/PostMessage/Pynput | **Pynput**（必须前台真实键鼠：战斗转视角靠相对鼠标，Moonlight 用 Raw Input 读取，PostMessage 投递的消息到不了主机，表现为"角色会动但容易愣住"；确实要试 PostMessage 在 `stealth.json` 写 `moonlight.allow_postmessage=true`） |
| 截图方式 | WGC / WGC_HDR / BitBlt RenderFull | **BitBlt RenderFull**（虚拟机无真实显卡，WGC 启动报错或中途丢帧；确认 WGC 可用的机器可在 `stealth.json` 写 `moonlight.prefer_wgc=true`） |

## 串流没开时按 F9

下拉里显示"Moonlight（未运行）"时按 F9/启动，**不会再替你拉起 Moonlight**（没配 Sunshine 主机地址时拉起来的只是一个空白客户端窗口），只提示"请先在 Moonlight 里连接主机开始串流"。串流窗口一出现会自动接上。只有 V+ 外壳的主界面/设置窗在时不算串流已开启。

## 已知注意点

- **不要开启"Launch with DX11"**：该选项会给启动命令追加 `-dx11` 前缀，会污染 moonlight 的命令行（普通模式的 DX11 需求与串流模式无关）；
- 串流画面是主机硬件解码渲染，若 WGC 截到黑帧，在游戏窗口对话框里手动切换成 **BitBlt RenderFull** 试；反之亦然；
- 串流窗口必须保持**前台**（Pynput 是真实前台输入）；虚拟机里不要最小化 Moonlight。
  okwwgb 主窗默认不会被自动改动——自己把 okwwgb 窗口放到后台（最小化）即可，跑任务期间不要再点它。
- 首次串流建议先手动点一次"启动鸣潮"验证全链路，再开自启动；
- 虚拟机分辨率建议与串流分辨率一致（默认 1080p），避免画面缩放影响 OCR。
- **串流窗必须完整落在虚拟机屏幕内**：框架要求游戏窗口不出屏（超出会自动暂停任务），并会把
  串流窗客户区调成分辨率清单里第一个放得下屏幕的尺寸（优先 1080p，其次 1600x900、1280x720）。
  所以 VMware 窗口要最大化或全屏，让客户机屏幕 ≥ 1920x1080，才能拿到 1:1 的 1080p 画面；
  客户机只有 1655x926 这类小屏时，1080p 串流会被 Moonlight 缩到 1280x720 再被截图（能用，
  但模板/OCR 精度下降）。客户机分辨率由 VMware 的"自适应客户机"跟随 VMware 窗口大小决定，
  在客户机内部改显示分辨率会被 VMware Tools 立即改回，要调就调 VMware 窗口或 VMware 的显示设置。
- **Moonlight 客户端设置建议**（社区版 V+ 同理）：显示模式"窗口化"+ 拉伸画面开启；码率不要用
  20 Mbps 的推荐值，本地虚拟机链路没有带宽压力，调到 40~50 Mbps，UI 小字更清晰；HDR 关闭；
  解码器保持"自动"，若截图出现黑帧/花屏再改成软件解码。

## 前台守护（防止"人和 bot 抢键鼠"）

Moonlight 只在前台时接收真实键鼠。以前人在虚拟机里点一下 okwwgb，输入就被丢掉，
日志刷几十条 `window in background, not clickable`，任务一路走到 10 秒超时才报错，
看不出原因。现在串流模式下（`stealth.json` 的 `moonlight` 分组）：

| 开关 | 默认 | 行为 |
|---|---|---|
| `pause_on_focus_loss` | `true` | 前台守护总开关 |
| `focus_loss_limit` / `focus_loss_window_seconds` | `3` / `10` | 10 秒内丢前台 3 次 → 暂停任务，弹出提示并释放按住的键 |
| `focus_lost_pause_seconds` | `15` | 持续 15 秒不在前台 → 暂停；设 `0` 关闭这条 |
| `minimize_gui_while_running` | `false` | 默认不动窗口；打开后任务运行时最小化到任务栏（不隐藏、不进托盘），暂停/结束自动恢复 |
| `key_trace` | `false` | 打开后每次发按键存一帧到 `working/screenshots/keytrace/`，用于确认按键是否送到游戏；平时保持关闭 |
| `log_noise_reduction` | `true` | 串流运行时把 `not clickable` / 尺寸变化压到每 2 秒一条，`find_one ... too many 2` 压到每 10 秒一条 |

暂停时日志会写明"是谁抢走了前台"（窗口标题 / 类名 / 进程名）。**想避免触发，跑任务期间
请只在主机上操作**；鼠标移出 VMware 窗口不会改变客户机前台。恢复后在 okwwgb 点"继续"
即可。

## 窗口句柄与自动重连

- `devices.json` 里的 `selected_hwnd` 会跨次保存，但 Moonlight 每次重启窗口句柄都会变。只要
  下拉里选中的是 Moonlight 项，程序每次找窗口都会直接重新定位当前的串流窗（按进程名 + SDL_app
  窗口类），旧句柄自动改指，不需要再点一次下拉。
- 社区版 V+ 的 Qt 主界面/设置窗也叫 Moonlight，但只有 SDL_app 串流窗会被当作捕获目标；
  串流没开时下拉项显示"Moonlight（未运行）"，开串流后自动接上。

## 故障速查

| 现象 | 排查 |
|---|---|
| "Game path does not exist" 提示 | 自动查找没找到 moonlight-qt.exe，手填"Moonlight 程序路径" |
| 启动只弹 Moonlight 界面没串流 | "Sunshine 主机地址"没填，或应用名与 Sunshine 里不一致 |
| 提示配对失败/未配对 | 先在 Moonlight 里手动完成一次主机配对 |
| 截图黑屏/花屏 | 游戏窗口对话框里切换截图方式（WGC ↔ BitBlt RenderFull） |
| 点了没反应 | 检查 Moonlight 窗口是否前台；虚拟机里键鼠是否被其他程序占用 |
| 任务提示"串流窗口已 N 秒不在前台，任务已暂停" | 有人在虚拟机里操作别的窗口。别在虚拟机里点任何东西，准备好后在面板点"继续" |
| 想查按键到底有没有送到游戏 | `stealth.json` 打开 `moonlight.key_trace`，重跑一次，看 `working/screenshots/keytrace/` 的帧和 `index.txt`；排查完关掉 |

## 失败原因复盘（2026-12-19 归档，留给后来开发完善）

> 本方案在虚拟机里实测**能截到画面但整体未跑通**，维护者决定停用并把方向转向
> 浏览器串流（云玩加）。**现状注（2026-12-20）：后续转向的浏览器串流方案也已停用**
> （技术验证通过、方案方向调整，两套串流适配层均代码保留待未来维护）。
> 以下是已知问题与根因，供后续开发参考。

### 已跑通的部分
- 下拉点选即时切换捕获目标与输入方式（零重启）；
- 串流窗识别（SDL_app / 任意含 moonlight 进程名）、最小化/遮挡时四级尺寸兜底；
- 串流窗 1080p 1:1 定位、重启后句柄自动重定位；
- 输入时序加固（按压 >=40ms、按住键释放看护、日志降噪）。

### 没跑通的原因（按致命程度排序）
1. **输入模型固有缺陷——必须占用真实前台**：Pynput 是真实键鼠，点"开始运行任务"
   后 Moonlight 串流窗必须一直在前台，自动化期间人不能碰这台电脑；做过"自动抢前台"
   （bring_to_front + Alt 键技巧绕前台锁），但那等于和真人直接对抢鼠标，挂机/人机
   并行场景无解。这是方案级死结，不是 bug。
2. **虚拟机内抓帧链路问题多**：WGC 在 Win10 的 20348 无边框门槛强开是实验性实现，
   真机未验证是否解决识别问题；BitBlt RenderFull 兼容性最好但同样依赖前台；
   串流窗最小化/被遮挡时 DWM 边界是 (-32000,-32000) 假坐标，窗口识别需要四级兜底
   （已做，但长稳未验证）。
3. **窗口句柄漂移**：Moonlight 重启/改分辨率后 hwnd 变化，自动重定位已实现，
   未经过长时间挂机验证。
4. **串流画质波动对模板匹配的影响未系统评估**：压缩画质下的置信度衰减没有数据。

### 为什么转向浏览器串流（云玩加）
CDP（Chrome DevTools Protocol）通道的键鼠是**合成事件**，不需要任何窗口在前台；
抓帧直接从页面 WebRTC 视频流抽取，窗口遮挡/最小化都不影响。前台死结从根上解除，
输入时序/释放看护经验已移植到 `stealthfw/browser_stream.py`。见
[browser-streaming.md](browser-streaming.md)。

### 复活指引
- 代码全部保留：补丁装在 `stealthfw/moonlight_stream.py`（约 1600 行），
  在 `stealthfw/adapters.py` 的 `apply()` 列表里取消 4 行注释即可重新启用
  （dm_find_hwnd / window_switch / moonlight_stream / wgc_win10），装卸幂等；
- 配置结构保留：`stealth.json` 的 `moonlight` 组 + 本页 GUI 配置组；
- 主机侧脚本（Sunshine 时代）已废弃，现方案见 `D:/wuwa_stream_scripts`。
