# 浏览器串流（云玩加）使用与实现说明

> 形态：**主机**跑鸣潮 + 云玩加（被控端），鸣潮铺满"虚拟显示器 2"；
> **本机（虚拟机）**跑 okwwgb + 浏览器查看串流画面。与 Moonlight 方案的关键
> 区别：键鼠和截图都走浏览器 CDP 通道，**不需要任何窗口在前台**——本机可以
> 正常使用，不与自动化抢输入。

## 一、架构与链路

```
主机（Win10/11, 云玩加被控端）
  鸣潮 ── 铺满 ──> 虚拟显示器 2 (Parsec Virtual Display Adapter, 1920x1080@120Hz)
  云玩加 ── 串流 ──> WebRTC
                            │  浏览器(Edge) 打开共享链接
本机/虚拟机                  ▼
  okwwgb ── CDP(DevTools 协议) ──> 浏览器页面
     ├ 截图: WebRTC 抽页面视频帧（遮挡/最小化都可用）→ 页面截图兜底
     └ 键鼠: CDP 合成事件 → 云玩加页面 → 主机鸣潮
```

- 框架原生 browser 设备（`BrowserCaptureMethod` + `BrowserInteraction`，上游
  云鸣潮网页版功能）承担全部捕获与交互；本层（`stealthfw/browser_stream.py`）
  只做配置重定向与两处 Win10 适配。
- 2026-12-19 真机实测（扩展接管 = 真 CDP 通道）：合成键鼠对云玩加页面全部
  生效——鼠标扫动镜头转动、W 键角色位移、右键菜单、Esc 关菜单；**无需
  pointer lock**（云玩加"鼠标"输入模式把客户端光标位置转成主机相对位移）。
  框架自带 `fake_pointer_lock` 兜底页面主动请求锁定的情况。

## 二、一次性准备

1. **主机**：安装云玩加；创建虚拟显示器 **1920x1080 @ 120Hz**（16:9 预设）；
   云玩加设置：输入模式=鼠标，显示器=虚拟显示器 2。
2. **主机**：用一键脚本把鸣潮搬进虚拟屏（自动提权、自动找游戏目录）：
   双击 `start_wuwa.bat`（见下文"主机侧脚本"）。游戏内显示模式设为
   "全屏（无边框）1920x1080"。
3. **本机**：浏览器缩放保持 100%（Ctrl+0）；VM 屏幕分辨率 1920x1080。

## 三、okwwgb 配置与启动

1. 云玩加里创建共享链接：控制权限选**协作控制**（实测够用；"直接控制"也可，
   "仅观看"不行——软件要控制主机），音频勾选，**分享持续时间选"无限制"**；
   注意**链接有效期最长只有 1 小时**——生成后 1 小时内把链接填进软件并启动，
   过期后回主机重新生成一个再填一次即可；
2. **本机软件里填链接（界面操作，推荐）**：打开软件设置页
   **"浏览器串流(云玩加)"**，把链接填进"云玩加共享链接"→ 保存即生效
   （v3.8.31.54 起**无需重启**，直接在下拉选"浏览器串流(云玩加)"点"启动鸣潮"；
   界面值存到 `configs/浏览器串流(云玩加).json`，普通用户不需要碰任何文件）。
   高级用户也可以改 `stealth.json`（和 config.py 同目录：
   `<安装目录>\ok-ww\data\apps\ok-ww\working\stealth.json`，改这个才要重启）：

```json
{
  "browser_stream": {
    "url": "https://app.cloudplayplus.com/share#token=..."
  }
}
```

   界面配置优先于 stealth.json；stealth.json 可选项：`nick`（下拉显示名）、
   `resolution`（默认 [1920,1080]）、`channels`（默认 ["msedge"]）、`capture`
   （默认 "webrtc"，Win11 且确认 WGC 可用可改 "wgc"）、`args`（额外浏览器参数）。
   **链接留空 = 未配置**：下拉里的"浏览器串流(云玩加)"项会显示"（未配置链接）"，
   点"启动鸣潮"会弹出配置指引；云游戏网页版默认配置原样保留。
3. 游戏窗口下拉里选"浏览器串流(云玩加)" → 点"启动鸣潮"：软件自动拉起 Edge
   （独立 user-data-dir，登录状态保留在 `cache/playwright`），打开共享页；
   首次需要在页面里勾协议、进共享、选显示器 2（之后浏览器记住登录）；
   选中浏览器串流后，弹窗的"截图方式"显示 **浏览器串流抓帧(WebRTC)**、
   "交互方式"显示 **浏览器串流键鼠(CDP)**，各只有一项、无需选择；
4. F9 或"开始运行任务"即可。选回"游戏窗口"项即恢复普通模式，两者互不影响。

## 四、主机侧脚本（D:\wuwa_stream_scripts，不在 okwwgb 包内）

- `start_wuwa.bat`：自动提权（UAC 点"是"）→ 找鸣潮目录（注册表 → 各盘根
  目录 → 运行中进程三级探测，手动 `$GameDir` 兜底）→ 启动游戏 → 等待
  Parsec 虚拟屏出现（最多 180 秒）→ 无边框铺满虚拟屏；
- 虚拟屏识别按适配器层真名匹配 `Parsec Virtual Display`（云玩加自带
  ParsecVDD；设备管理器里显示为"Parsec Virtual Display Adapter"，其监视器
  子设备叫"Generic PnP Monitor"——不能按监视器名匹配）；
- 已知坑（均已修，勿重蹈）：
  1. 鸣潮客户端以管理员运行 → 非管理员脚本搬不动它的窗口（SetWindowPos
     错误码 5），所以 bat 必须自提权；
  2. PowerShell 传 NULL 给 string 型 DllImport 参数会被 marshal 成
     "0"/""——适配器层枚举必须用 `EntryPoint` 拆出 IntPtr 版本；
  3. 虚拟屏未创建时脚本会等待而不是乱搬或退出。

## 五、实现要点（维护者向）

- **配置重定向**：链接（GUI 配置页优先，stealth.json 兜底）非空时，
  `config['browser']` 字典原地改写（url/nick/resolution/channels/capture/args/
  fake_pointer_lock/navigation_timeout），进程内快照可恢复；GUI 配置页是
  config.py 新增的 ConfigOption 组（已登记 host_patches），运行时重定向本身
  仍零文件改动。
- **两个 webrtc 门禁补丁**（原版把 WGC 可用性当 browser 的前置条件，Win10
  19044 上 `windows_graphics_available()=False`，browser 设备整个不出现）：
  ① `DeviceManager.update_browser_device`：原调用后若无 browser 项且重定向
  已启用 → 补一个（去 WGC 前置条件）；② `BrowserCaptureMethod.start_browser`：
  `capture_mode=='webrtc'` 时跳过 WGC 检查（wgc 模式保持原语义）。
- **启动链路加固**（.54~.56）：③ 启动前重跑配置重定向（GUI 链接保存即生效）；
  ④ `connected()` 纠偏——页面开着但不是串流域=未连接（同域判定，云玩加加入
  会话后的地址跳变不误判），显式启动时精确比对（换新链接必切新页）；
  ⑤ `_launch_browser_async` webrtc 容错——上游找不到浏览器原生窗口就自毁
  关浏览器，而 webrtc 抓帧/CDP 键鼠都不需要窗口，浏览器已起来时豁免继续；
  ⑥ 启动失败不再静默：`run_in_loop` 吞异常后兜底检查，失败给出排查指引。
- **串流输入时序**（§10 串流链路输入时序同款）：`BrowserInteraction.click/
  send_key` 按压 >= 40ms（仅 browser 设备选中时生效）；`send_key_down` 记入
  按住表，看护线程在暂停/断线/退出时释放（防主机粘键）。
- 卸载对称：config 快照还原 + 三处补丁还原 + 按住键释放。
- 验证：内置运行时 20/20 PASS（dormant/重定向/补丁装卸/stub 下拉门禁/真机
  Edge 端到端：启动→抓帧 720p→键鼠→关闭）。真机链路实测见 2026-12-19 日志。

## 六、已知边界

- 共享链接会过期：**链接有效期最长 1 小时**，过期（如软件重启需重连）回主机
  重新生成并重新填入；已连接的会话按"分享持续时间"走（选无限制可长期挂机）；
  链接是用户数据（stealth.json/configs 机器本地），不随更新清单走；
- 浏览器视口由 CDP 锁定为 `resolution`（默认 1920x1080），窗口本体可能超出
  屏幕边界——不影响抓帧与输入（都不走窗口）；窗口"找不到"在 webrtc 模式下
  也不再是错误（.56 容错，页面保留继续抓帧），介意观感可把 VM 屏幕调大或把
  resolution 降到 1280x720（识别精度降一档）；
- 云玩加页面 DOM 对无障碍工具不可见（canvas 渲染），WebRTC 抽帧的 TAP_JS
  走 CDP evaluate，不受影响；若页面结构变化导致抽帧失败，自动回落页面截图；
- 转视角依赖页面把光标位移转成相对增量（云玩加"鼠标"模式实测可用）；若某
  页面坚持用真 pointer lock 且 fake_pointer_lock 兜底不住，属于页面差异，
  反馈维护者另行处理。
