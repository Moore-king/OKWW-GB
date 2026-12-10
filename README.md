# OKWW-GB

[![license](https://img.shields.io/badge/license-AGPL--3.0-blue.svg)](LICENSE)
[![release](https://img.shields.io/github/v/release/Moore-king/OKWW-GB?display_name=tag)](https://github.com/Moore-king/OKWW-GB/releases)
[![platform](https://img.shields.io/badge/platform-Windows%2010%20%2F%2011-lightgrey.svg)](#)
[![checks](https://github.com/Moore-king/OKWW-GB/actions/workflows/checks.yml/badge.svg)](https://github.com/Moore-king/OKWW-GB/actions/workflows/checks.yml)

**鸣潮自动化工具 ok-ww 的便携整合包**：自带 Python 运行时、队伍工坊插件，以及一层让程序不像 ok-ww 的运行时处理。
解压到英文目录、双击一个 cmd 就能用，不写注册表，不依赖你电脑上已装的 ok-ww。

> 非官方项目。与 ok-ww 作者、stealth 层作者、队伍工坊作者均无隶属关系，未获其背书。
> 自动化工具可能违反游戏服务条款并导致账号处罚，**风险自负**。

---

## 这是什么

| | |
|---|---|
| **基于** | [ok-ww](https://github.com/ok-oldking/ok-wuthering-waves) v3.8.25（游戏逻辑、识别模型、任务流程一行未改） |
| **附带** | 队伍工坊插件 1.1.4、stealth 运行时处理（进程名 / 窗口 / 输入 / 痕迹） |
| **形态** | 便携目录，解压即用；自带 Python 3.12 运行时，不需要装环境 |
| **更新** | 手动跟随上游，不自动更新（原因见下） |

**适合**：想开箱即用、不想自己配 Python 环境的人。
**不适合**：想改游戏逻辑或加新功能的人——那应该直接用上游 ok-ww。

## 下载与使用

1. 到 [Releases](https://github.com/Moore-king/OKWW-GB/releases/latest) 下载 `OKWW-GB_v<版本>_share.zip`（约 299 MB）；
2. 解压到**纯英文路径**，例如 `D:\OKWW-GB`；不要放桌面、中文路径、OneDrive 同步目录；
3. 双击 `OKWW-GB 启动.cmd`，UAC 点“是”。

首次启动约 10~20 秒：部署运行时处理 → 在 `%LOCALAPPDATA%` 建影子运行时 → 跑 12 项预检。
预检全绿后主窗口出现即可使用；以后每次启动都双击同一个 cmd（约 5~8 秒）。

> 仓库里**不含** 724 MB 的 Python 运行时，clone 下来不能直接运行。要跑请用 Release 包。

详细步骤、常见问题、还原方法：见包内 `首次使用.txt`。

## 与官方 ok-ww 的差别

| 项 | 官方 ok-ww | 本整合包 |
|---|---|---|
| 安装 | 安装器 / 自行配置 Python | 解压即用，自带运行时 |
| 队伍工坊 | 需另装插件 | 已内置并默认加载 |
| 进程与窗口 | 原名 | 中性名（由 seed 生成，每台机器不同） |
| 输入方式 | 前台 / 后台常规 API | 后台私有 syscall + 随机抖动 |
| 更新 | 自动更新 | 手动跟随上游 |
| 版本号 | `v3.8.25` | `v3.8.25.x` |

游戏逻辑、角色代码、识别模型与官方一致；差异只在“怎么启动、怎么呈现”。

## 版本号规则

```
OKWW-GB 版本 = <ok-ww 官方版本>.<修订位>
```

- 上游发新版（如 v3.8.26）→ 本项目同步，版本变 **v3.8.26.0**，修订位归零；
- 上游不变、本项目修改 → 修订位递增：**v3.8.26.1**、`v3.8.26.2`……

当前：**v3.8.25.5**（上游基线 ok-ww v3.8.25）。完整历史见 [CHANGELOG.md](CHANGELOG.md)。

## 为什么不做自动更新

1. 官方更新器会覆盖 `config.py`，`plugin=True` 等补丁当场丢失，工坊直接不加载；
2. 上游更新可能挪动运行时处理挂钩的位置（3.8.23 就搬过一次），需要人工复核；
3. 影子运行时的目录结构不适合让更新器直接写入。

升级由维护者执行：`python tools\upgrade_from_zip.py "<官方 full 包.zip>" --apply`。

## 目录结构

```
OKWW-GB\
├─ OKWW-GB 启动.cmd     唯一入口
├─ 首次使用.txt          操作说明与常见问题
├─ README.txt           逐次升级的技术记录
├─ CHANGELOG.md         版本与改动
├─ NOTICE.md            来源、许可、修改记录
├─ LICENSE              AGPL-3.0
├─ stealth\             运行时处理的部署包
├─ tools\               升级 / 打包 / 取证脚本
├─ docs\                开发文档
└─ ok-ww\               程序本体（含 python 运行时）
```

## 已知问题

- **关闭时可能多等约 3 秒**：BitBlt 的 `DeleteDC` 偶尔卡住，随后由内置看门狗强制退出，不影响数据；
- **工坊切换队伍有短暂停顿**：代码较长的队伍重绘耗时，属 Qt 文本控件行为，不在本项目改动范围；
- **卡死抓不到堆栈**：运行时处理会把 `python312.dll` 从模块表摘掉，外部 py-spy 认不出进程；需要抓栈时先把 `stealth.json` 的 `unlink_modules` 改成 `[]`。

## 参与

- 问题与建议：用 [Issues](https://github.com/Moore-king/OKWW-GB/issues)（有模板）；
- 使用问题、配队讨论：用 [Discussions](https://github.com/Moore-king/OKWW-GB/discussions)；
- 改代码前请读 [CONTRIBUTING.md](CONTRIBUTING.md)：**不要修改 `ok-ww/` 下的官方文件**。

## 许可与致谢

整体按 **AGPL-3.0** 分发，见 [LICENSE](LICENSE) 与 [NOTICE.md](NOTICE.md)。
`ok-ww/data/apps/ok-ww/python/` 为 CPython 运行时，按 PSF 许可证分发，不在本项目 AGPL 范围内。

- [ok-oldking/ok-wuthering-waves](https://github.com/ok-oldking/ok-wuthering-waves)：ok-ww 本体
- [luisy686/OKWW-GB](https://github.com/luisy686/OKWW-GB)：stealth 运行时处理（原作者仓库，本项目的起点）
- [Ryshcyn/ok-team-workshop](https://github.com/Ryshcyn/ok-team-workshop)：队伍工坊插件
