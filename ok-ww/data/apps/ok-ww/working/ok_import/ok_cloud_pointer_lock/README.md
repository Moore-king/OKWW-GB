<div align="center">

# ok-cloud-pointer-lock

_✨ OK-WW「云鸣潮视角锁」插件 · 云鸣潮真实鼠标锁 / 假指针锁定一键实时切换 ✨_

<a href="./LICENSE">
  <img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="license">
</a>
<a href="https://github.com/Ryshcyn/ok-cloud-pointer-lock/releases">
  <img src="https://img.shields.io/badge/version-v1.0.0-orange.svg" alt="release">
</a>
<img src="https://img.shields.io/badge/OK--WW-v3.8.4%2B-brightgreen.svg" alt="ok-ww">
<img src="https://img.shields.io/badge/platform-Windows-blue.svg" alt="platform">
<img src="https://img.shields.io/badge/deps-zero%20extra-lightgrey.svg" alt="zero-deps">

</div>

---

## 🔧 OKWW-GB 适配版说明

本目录是 **OKWW-GB 内置副本**（上游 [Ryshcyn/ok-cloud-pointer-lock](https://github.com/Ryshcyn/ok-cloud-pointer-lock) v1.0.0，MIT），
随 OKWW-GB 发行包整包分发与更新：

- 已移除插件自更新（`plugin_updater.py` 与插件页「更新插件」按钮）——插件不再自行从 GitHub 下载并覆盖
  内置目录，更新一律随 OKWW-GB 整包下发；
- **默认关闭**（上游默认开启）：装上不会立刻被锁鼠标，需要的用户在任务页自行开启；关闭状态下注入的可逆
  桥接脚本初始即 `fake` 模式，与原版假指针锁定行为一致；
- 上游发行 zip 未附许可证文件，此处按上游仓库补入 MIT `LICENSE`。

其余功能与上游 v1.0.0 相同。

---

## 📖 介绍

面向 **OK-WW 云游戏模式（云·鸣潮）** 的视角与鼠标锁定切换插件：不修改任何 OK-WW 原版文件，在内存中注入可逆的 Pointer Lock 桥接脚本，让你随时在 **「手动大世界正常 360° 转视角」** 与 **「后台 CDP 挂机假指针锁定」** 之间一键实时切换，无需重启游戏或 OK-WW。

> 原生兼容 **OK-WW v3.8.4+**，直接放入 `working\ok_import\ok_cloud_pointer_lock\` 即可加载，无需安装任何额外依赖。

### ✨ 核心特性

- **运行中实时切换（无需重启）**：
  - **开启**：恢复浏览器原生真实鼠标锁定（`requestPointerLock`），云鸣潮大世界可 360° 顺滑转动视角，按 `Alt` / `Esc` 正常呼出鼠标。
  - **关闭**：立即切回 OK-WW 原版假指针锁定，适合后台自动挂机刷日常/副本，不抢占系统焦点。
- **手动模式自动恢复菜单光标**：开启真实鼠标锁时自动临时关闭云游戏设置的 `Hide System Cursor`，保证按 `Alt` / `Esc` 打开菜单时光标可见；关闭开关时自动还原原设置。
- **零侵入纯内存桥接**：仅在加载时于内存中替换 `FAKE_POINTER_LOCK_JS`，不修改任何官方文件，OK-WW 升级后无残留冲突。
- **插件内一键更新**：页面右上角「更新插件」按钮直接检查 GitHub Release、下载并交给主程序暂存，重启 OK-WW 生效，不依赖被隐藏的 Plugins 页。

---

## 🖼️ 效果示例

**插件界面：独立侧栏入口，一键实时切换视角锁模式**

![云鸣潮视角锁插件界面](docs/images/ui-preview.png)

---

## 💿 安装

> **OK-WW v3.8.4 起「插件」页默认隐藏**
>
> v3.8.4 把 `working/config.py` 里的 `'plugin'` 设为 `False`，左侧不再创建 Plugins 页。已安装的插件仍会加载，只是没有图形入口安装/更新。
> - **v3.8.4 及更新**：按下方「手动安装」解压放入 `working\ok_import\ok_cloud_pointer_lock\` 即可；安装后可直接用插件内的 **「更新插件」** 按钮在线更新。
> - **v3.8.3 及更早**（或手动恢复 Plugins 页）：可通过 Plugins 页 **Add from GitHub** / **Add from ZIP** 安装。

### 推荐方式：手动安装（OK-WW v3.8.4+，无需 Plugins 页）

1. 前往 [Releases](https://github.com/Ryshcyn/ok-cloud-pointer-lock/releases) 下载 `ok-cloud-pointer-lock-<版本>.zip`。
2. **完全退出** OK-WW（包括系统托盘）。
3. 将压缩包解压到 `OK-WW 安装目录\data\apps\ok-ww\working\ok_import\ok_cloud_pointer_lock\`（若没有 `ok_import` 文件夹，直接新建即可）。
4. 确认解压后的目录结构为 `ok_import\ok_cloud_pointer_lock\manifest.json`，且 `manifest.json` 与 `CloudPointerLockTask.py` 在同一层。
5. 启动 OK-WW，左侧出现 **「云鸣潮视角锁」** 页面即安装成功。

> [!WARNING]
> **目录名必须是 `ok_cloud_pointer_lock`（下划线）**，不能是 `ok-cloud-pointer-lock`（连字符）。若目录名与 `manifest.json` 里的 `file_name` 不一致，OK-WW 会静默跳过该插件。

<details>
<summary>从 GitHub / ZIP 安装（需 Plugins 页）</summary>

- **从 GitHub**：OK-WW → **Plugins** → **Add from GitHub**，填入 `https://github.com/Ryshcyn/ok-cloud-pointer-lock`，选择 Release 中的 `ok-cloud-pointer-lock-<版本>.zip` 安装。
- **从本地 ZIP**：下载 Release ZIP → OK-WW → **Plugins** → **Add from ZIP**。首次安装直接生效，覆盖安装按提示重启 OK-WW。

</details>

<details>
<summary>本地源码一键打包并安装</summary>

```powershell
D:\ok-ww\data\apps\ok-ww\python\python.exe scripts\build_plugin.py --install
```

脚本会自动打包 `dist/ok-cloud-pointer-lock-<版本>.zip` 并覆盖安装到 `working\ok_import\ok_cloud_pointer_lock`，重启 OK-WW 生效。

</details>

---

## 🔄 更新与卸载

- **插件内一键更新（推荐，v3.8.4+ 无需 Plugins 页）**：在左侧 **「云鸣潮视角锁」** 页面右上角点击 **「更新插件」**——插件会自动检查 GitHub Release、下载新版压缩包并交给 OK-WW 主程序暂存，重启 OK-WW 后自动应用生效。
- **有 Plugins 页**：点 **Update to vX.Y.Z** 暂存更新，按提示重启 OK-WW 生效；重启前可点 **Cancel pending change** 取消。
- **手动覆盖更新**：到 [Releases](https://github.com/Ryshcyn/ok-cloud-pointer-lock/releases) 下载新版 ZIP，完全退出 OK-WW，解压覆盖 `working\ok_import\ok_cloud_pointer_lock` 后重启。
- **卸载插件**：完全退出 OK-WW，直接删除 `working\ok_import\ok_cloud_pointer_lock` 文件夹即可。

---

## 🎉 使用

在左侧 **「云鸣潮视角锁」** 页面直接拨动 **云鸣潮真实鼠标锁** 开关即可实时切换：

| 选项 | 默认值 | 说明 |
| :--- | :---: | :--- |
| **云鸣潮真实鼠标锁（开关）** | 开启 | 开启 = 浏览器真实鼠标锁定（手动大世界 360° 转视角）；关闭 = 原版假指针锁定（后台自动挂机） |
| **手动模式恢复菜单光标** | 开启 | 开启真实鼠标锁时临时关闭 `Hide System Cursor`，使按 `Alt` / `Esc` 打开菜单时可见鼠标；关闭开关时自动恢复原设置 |

---

## ⚠️ 兼容与说明

- 仅作用于 OK-WW 云游戏（`BrowserCaptureMethod`）模式，不影响本地客户端窗口捕获。
- 插件仅通过浏览器页内标准 DOM API（`requestPointerLock` / `exitPointerLock`）切换指针锁定模式，不读取游戏内存、不修改任何 OK-WW 原版文件。

---

## 📄 许可证

本插件基于 [OK-WW](https://ok-script.com/ok-ww) 与 [ok-script](https://ok-script.com) 开发，采用 **MIT** 开源许可证，详见 [LICENSE](LICENSE)。
