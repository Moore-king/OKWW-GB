# Moonlight 串流模式使用说明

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
| 交互方式 | StealthPostMessage/PostMessage/Pynput | **仅 Pynput**（串流窗口必须前台；旧的 PostMessage 保存值会被自动丢弃） |
| 截图方式 | WGC / WGC_HDR / BitBlt RenderFull | WGC / BitBlt RenderFull（无 HDR 检查） |

## 已知注意点

- **不要开启"Launch with DX11"**：该选项会给启动命令追加 `-dx11` 前缀，会污染 moonlight 的命令行（普通模式的 DX11 需求与串流模式无关）；
- 串流画面是主机硬件解码渲染，若 WGC 截到黑帧，在游戏窗口对话框里手动切换成 **BitBlt RenderFull** 试；反之亦然；
- 串流窗口必须保持**前台且不被遮挡**（Pynput 是真实前台输入）；虚拟机里不要最小化 Moonlight；
- 首次串流建议先手动点一次"启动鸣潮"验证全链路，再开自启动；
- 虚拟机分辨率建议与串流分辨率一致（默认 1080p），避免画面缩放影响 OCR。

## 故障速查

| 现象 | 排查 |
|---|---|
| "Game path does not exist" 提示 | 自动查找没找到 moonlight-qt.exe，手填"Moonlight 程序路径" |
| 启动只弹 Moonlight 界面没串流 | "Sunshine 主机地址"没填，或应用名与 Sunshine 里不一致 |
| 提示配对失败/未配对 | 先在 Moonlight 里手动完成一次主机配对 |
| 截图黑屏/花屏 | 游戏窗口对话框里切换截图方式（WGC ↔ BitBlt RenderFull） |
| 点了没反应 | 检查 Moonlight 窗口是否前台；虚拟机里键鼠是否被其他程序占用 |
