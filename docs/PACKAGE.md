# 分享包说明（`OKWW-GB_v<版本>_share.zip`）

由 `tools\build_share_zip.py` 生成，白名单打包：**只放能跑起来的东西**。

## 包内结构

```
OKWW-GB\
├─ OKWW-GB 启动.cmd            唯一入口（自提权 → 部署 → 核对影子 → 预检 → 启动）
├─ 首次使用.txt             给拿到包的人看的操作说明（含怎么更新到新版）
├─ CHANGELOG.md            版本与改动
├─ NOTICE.md               组件来源、许可证、修改记录、源码提供方式
├─ LICENSE    AGPL-3.0 全文（本包整体按此分发）
├─ stealth\                 隐蔽层补丁包（stealthfw 被删时从 files\ 补装）
└─ ok-ww\                   完整程序：ok-ww 代码 + python 运行时
   ├─ ok-ww.cmd             原版启动入口（不带隐蔽层，一般不点它）
   ├─ STEALTH.md            隐蔽层说明（原包自带）
   ├─ data\apps\ok-ww\
   │  ├─ app.json           版本、更新方式（MANUAL_UPDATE）
   │  ├─ working\           ok-ww 程序本体（ok/、src/、i18n、assets、工坊插件…）
   │  └─ python\            约 712 MB python 3.12 运行时 + 全部依赖库
   └─ data\config\          运行时配置骨架
```

体积构成：`ok-ww` 约 830 MB（其中 `python\` 约 712 MB、`working\` 约 120 MB），其余合计不到 1 MB。压缩后约 318 MB。

> v3.8.25.8 起，包根目录不再有 `README.txt`（改名 `docs\DEVLOG.md`，属于开发记录）、
> `apply_fix.ps1` / `安装补丁.cmd`（临时补丁安装器）和 `shadow_copybuild.py`
> （与 `stealthfw\shadow.py` 重复的第二套影子构建器）。

## 明确不包含

| 内容 | 原因 |
|---|---|
| `logs\`、`screenshots\`、`cache\` | 本机运行残留，含路径与使用痕迹 |
| `configs\`（除 `ui_config.json`、`Basic Options.json`） | 打包者的任务配置、账号相关设置 |
| `stealth_shadow.txt`、`stealth_launch.cmd` | 指向打包者本机的影子路径，对方首次启动会自己重建 |
| `stealth.json` 的 `seed` | 中性名种子，删掉后每个接收者生成自己的一套名字 |
| `.git`、`.gitattributes`、`.gitignore`、`tools\`、`docs\`、`README.md`、`CONTRIBUTING.md`、`.github\` | 开发用，与运行无关 |
| `apply_fix.ps1`、`安装补丁.cmd`、`shadow_copybuild.py`、`working\shadow.py` | v3.8.25.8 已删除：启动器自己会修影子，重复的构建器正是「修 A 不修 B」的来源 |
| `__pycache__`、`*.pyc` | 首次运行会自动生成 |
| `dist\`、`hang-*.txt`、`OKWW-GB_backup_*` | 打包产物与调试转储 |

## 对方怎么用

1. 解压到**纯英文路径**（如 `D:\OKWW-GB`），不要放桌面/中文/OneDrive；
2. 双击 `OKWW-GB 启动.cmd`，UAC 点“是”；
3. 首次启动约 10–20 秒：把 `stealth\` 部署进 `ok-ww`，在 `%LOCALAPPDATA%` 下建影子运行时；
4. 预检 19 项全绿 → ok-ww 主窗口出现即可使用（未提权手跑时 `elevated` 一项为红属正常）；
5. 以后每次启动都双击同一个 `OKWW-GB 启动.cmd`（约 5–8 秒），启动器每次都会先核对影子链接。

## 会和打包者不一样的地方

| 项 | 说明 |
|---|---|
| 中性名（进程名 / 窗口标题 / 影子目录） | seed 已剔除，每台机器生成自己的一套，不会所有人一样 |
| 配置 | 全部默认值，不含发布者的任务设置 |
| 影子运行时 | 在对方自己的 `%LOCALAPPDATA%` 下新建 |
| 日志 | 从零开始 |

程序本身（ok-ww v4.0.7 + 已登记的上游文件补丁、stealthfw、工坊 v1.4.1、ok_coco_battle v3.0.8、ok-cube-duel v1.2.6（规则补丁 rev1；与官方方块对决任务互斥）、ok-cloud-pointer-lock v1.0.0、ok-darts v1.0.3；侧边栏「原版运行 / 插件运行」分组与栏目移动、插件页仅列表+操作条）与发布者逐字节相同。

## 文件名与校验

- 包名：`OKWW-GB_v<OKWW-GB 版本>_share.zip`，例如 `OKWW-GB_v4.0.7.00_share.zip`
- 同目录会生成 `.sha256`，接收方可用 `certutil -hashfile <文件> SHA256` 比对
