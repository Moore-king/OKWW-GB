# OKWW-GB

[![license](https://img.shields.io/badge/license-AGPL--3.0-blue.svg)](LICENSE)
[![release](https://img.shields.io/github/v/release/Moore-king/OKWW-GB?display_name=tag)](https://github.com/Moore-king/OKWW-GB/releases)
[![platform](https://img.shields.io/badge/platform-Windows%2010%20%2F%2011-lightgrey.svg)](#)
[![checks](https://github.com/Moore-king/OKWW-GB/actions/workflows/checks.yml/badge.svg)](https://github.com/Moore-king/OKWW-GB/actions/workflows/checks.yml)

鸣潮自动化工具 **ok-ww** 的非官方整合包：自带 Python 运行时、队伍工坊插件、以及一层运行时隐蔽处理。
解压即用，不写注册表，不依赖已安装的 ok-ww。

> 发行包沿用早期代号 `MCWW`（`MCWW 启动.cmd`、`MCWW_v*_share.zip`），与仓库名 OKWW-GB 是同一个项目。
>
> 非官方项目，与 ok-ww 作者、stealth 层作者、队伍工坊作者均无隶属关系，未获其背书。
> 使用自动化工具可能违反游戏服务条款并导致账号处罚，**风险自负**。


## 下载

前往 [Releases](https://github.com/Moore-king/OKWW-GB/releases/latest) 下载 `MCWW_v<版本>_share.zip`（约 299 MB），
解压到纯英文路径后双击 `MCWW 启动.cmd`。

> 仓库里没有 python 运行时（724 MB），clone 下来不能直接运行；要跑请用 release 包。

## 版本

```
OKWW-GB 版本 = <ok-ww 官方版本>.<修订位>
```

- 上游发新版（如 v3.8.26）→ 本项目同步，版本变为 **v3.8.26.0**，修订位归零；
- 上游不变、本项目修改 → 修订位递增：**v3.8.26.1**、`v3.8.26.2`……

当前：**v3.8.25.3**（上游基线 ok-ww v3.8.25）。完整历史见 [CHANGELOG.md](CHANGELOG.md)。

## 组成

| 部分 | 来源 | 许可 |
|---|---|---|
| ok-ww 本体 | [ok-oldking/ok-wuthering-waves](https://github.com/ok-oldking/ok-wuthering-waves) | AGPL-3.0 |
| stealth 隐蔽层 | [luisy686/OKWW-GB](https://github.com/luisy686/OKWW-GB)（原作者仓库） | 原作者未声明 |
| 队伍工坊插件 | [Ryshcyn/ok-team-workshop](https://github.com/Ryshcyn/ok-team-workshop) | AGPL-3.0 |
| 本项目的集成与修复 | 本仓库 | AGPL-3.0 |

详见 [NOTICE.md](NOTICE.md)。

## 使用

1. 从 [Releases](../../releases) 下载 `MCWW_v<版本>_share.zip`；
2. 解压到**纯英文路径**（如 `D:\MCWW`），不要放桌面、中文路径或 OneDrive；
3. 双击 `MCWW 启动.cmd`，UAC 点“是”；
4. 首次约 10~20 秒：部署隐蔽层、在 `%LOCALAPPDATA%` 建影子运行时、跑 12 项预检；
5. 预检全绿后 ok-ww 窗口出现即可使用；以后每次启动都双击同一个 cmd。

详细步骤与常见问题见包内 `首次使用.txt`。

## 更新方式

本项目**不自动更新**。上游发版后由维护者同步：

```
python tools\upgrade_from_zip.py "<官方 full 包.zip>" --apply
```

会替换官方文件、重打 `config.py` / `app.json`、重建启动器、提交并打 tag。

## 目录

```
├─ ok-ww/            完整程序（代码 + python 运行时）
├─ stealth/          隐蔽层部署包
├─ tools/            升级、打包、取证脚本
├─ docs/             开发文档（git 记录、打包清单）
├─ CHANGELOG.md      版本与改动
├─ NOTICE.md         来源、许可、修改记录
└─ LICENSE
```


## 已知问题

- 关闭程序时可能多等约 3 秒（BitBlt 的 `DeleteDC` 偶尔卡住，之后由内置看门狗强制退出）。不影响数据。
- 队伍工坊切换队伍时，代码很长的队伍会有短暂停顿（Qt 文本控件重绘，非本项目的改动范围）。
- 上游更新后，`stealthfw` 的部分挂钩位置可能需要重新适配，因此**不做自动更新**。

## 许可

本仓库整体按 **AGPL-3.0** 分发，见 [LICENSE](LICENSE)。
`ok-ww/data/apps/ok-ww/python/` 为 CPython 运行时，按 PSF 许可证分发，不在本项目的 AGPL 范围内。

## 致谢

- [ok-oldking/ok-wuthering-waves](https://github.com/ok-oldking/ok-wuthering-waves)：ok-ww 本体
- [luisy686/OKWW-GB](https://github.com/luisy686/OKWW-GB)：stealth 隐蔽层（原作者仓库，本项目的起点）
- [Ryshcyn/ok-team-workshop](https://github.com/Ryshcyn/ok-team-workshop)：队伍工坊插件
