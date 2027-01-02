<div align="center">

# ok-cloud-pointer-lock

_✨ OK-WW「云鸣潮视角热切换」插件 · 手操转视角 / 后台挂机免重启一键切换 ✨_

<a href="./LICENSE">
  <img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="license">
</a>
<a href="https://github.com/Ryshcyn/ok-cloud-pointer-lock/releases">
  <img src="https://img.shields.io/badge/version-v1.1.0-orange.svg" alt="release">
</a>
<img src="https://img.shields.io/badge/OK--WW-v3.8.4%2B-brightgreen.svg" alt="ok-ww">
<img src="https://img.shields.io/badge/platform-Windows-blue.svg" alt="platform">
<img src="https://img.shields.io/badge/deps-zero%20extra-lightgrey.svg" alt="zero-deps">

</div>

---

## 🔧 OKWW-GB 适配版说明

本目录是 **OKWW-GB 内置副本**（上游 [Ryshcyn/ok-cloud-pointer-lock](https://github.com/Ryshcyn/ok-cloud-pointer-lock) v1.1.0，MIT），
随 OKWW-GB 发行包整包分发与更新：

- 已移除插件自更新（`plugin_updater.py` 与插件页「更新插件」按钮）——插件不再自行从 GitHub 下载并覆盖
  内置目录，更新一律随 OKWW-GB 整包下发；
- **默认关闭**（上游默认开启）：装上不会立刻被锁鼠标，需要的用户在任务页自行开启；关闭状态下桥接脚本
  初始即 `fake` 模式，与原版假指针锁定行为一致；
- 上游发行 zip 未附许可证文件，此处按上游仓库保留 MIT `LICENSE`。

除上述适配外，功能与上游 v1.1.0 相同（热切换桥接重构、手操时临时显示菜单鼠标、刷新/重连自动重同步状态）。

---

## 📖 介绍

面向 **OK-WW 云游戏模式（云·鸣潮）** 的视角锁免重启热切换插件：不修改任何 OK-WW 原版文件，在内存中注入可逆桥接脚本，让你**不关云鸣潮、不重新排队**，随时在 **「手操 360° 转视角」** 和 **「后台自动挂机」** 之间一键切换。

> 兼容 **OK-WW v3.8.4+ / v4.0+**，放入 `working\ok_import\ok_cloud_pointer_lock\` 即可加载，零额外依赖。

### ✨ 核心特性

- **游戏中随时热切换（无需重启）**：
  - **开启（手操模式）**：恢复真实鼠标锁，大世界可 360° 顺滑转视角，按 `Alt` / `Esc` 正常呼出鼠标。
  - **关闭（挂机模式）**：立即切回假鼠标锁，后台自动刷日常 / 声骸 / 飞镖时不抢实体鼠标。
- **手操时自动显示菜单鼠标**：不修改 `Cloud Game.json`，仅在手操开启期间临时解除鼠标隐藏，按 `Alt` / `Esc` 开菜单可见鼠标，关闭后自动恢复。
- **刷新 / 重连自动保持状态**：网页 F5 刷新或云游戏重连后自动重新同步当前开关状态，不丢模式、不卡界面、不刷启动报错。
- **零侵入 & 随 OKWW-GB 整包更新**：不改官方文件；已移除插件内自更新入口，随 OKWW-GB 发行包整包更新。

---

## 🎉 使用

在左侧 **「云鸣潮视角热切换」** 页面直接拨动 **视角热切换（免重启）** 开关即可：

| 选项 | 默认值 | 说明 |
| :--- | :---: | :--- |
| **视角热切换（免重启）** | 开启 | 开启 = 手操模式（真实鼠标锁，360° 正常转视角）；关闭 = 挂机模式（假鼠标锁，后台不抢鼠标） |
| **手操时显示菜单鼠标** | 开启 | 开启手操模式时，按 `Alt` / `Esc` 打开菜单、地图或背包可正常看到鼠标，关闭后自动恢复隐藏 |

---

## ⚠️ 兼容与说明

- 仅作用于 OK-WW 云游戏模式，不影响本地客户端。
- 在 **OK-WW v4.0.3+** 中，请保持 **设置 → 云游戏 → 锁定鼠标模式** 为默认的 **「伪锁定（旧）」**，以便插件接管并支持免重启热切换。
- 插件仅使用浏览器标准 DOM API（`requestPointerLock` / `exitPointerLock`），不读取游戏内存、不修改任何 OK-WW 原版文件。

---

## 📄 许可证

本插件基于 [OK-WW](https://ok-script.com/ok-ww) 与 [ok-script](https://ok-script.com) 开发，采用 **MIT** 开源许可证，详见 [LICENSE](LICENSE)。
