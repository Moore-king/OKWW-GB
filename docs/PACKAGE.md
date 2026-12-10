# 分享包说明（`OKWW-GB_v<版本>_share.zip`）

由 `tools\build_share_zip.py` 生成，白名单打包：**只放能跑起来的东西**。

## 包内结构

```
OKWW-GB\
├─ OKWW-GB 启动.cmd            唯一入口（自提权 → 部署 → 预检 → 从影子启动）
├─ 首次使用.txt             给拿到包的人看的操作说明
├─ README.txt              项目记录：每次升级改了什么、各开关是什么意思
├─ NOTICE.md               组件来源、许可证、修改记录、源码提供方式
├─ LICENSE    AGPL-3.0 全文（本包整体按此分发）
├─ 安装补丁.cmd             把 stealth\ 里的文件部署进 ok-ww（启动脚本会自动调用）
├─ apply_fix.ps1            部署脚本本体（补文件、写配置）
├─ shadow_copybuild.py      mklink 不可用时的复制模式影子构建器
├─ working\shadow.py        影子运行时构建辅助
├─ stealth\                 隐蔽层补丁包（首次启动时部署进 ok-ww）
└─ ok-ww\                   完整程序：ok-ww 代码 + python 运行时
   ├─ ok-ww.cmd             原版启动入口（不带隐蔽层，一般不点它）
   ├─ STEALTH.md            隐蔽层说明（原包自带）
   ├─ data\apps\ok-ww\
   │  ├─ app.json           版本、更新方式（MANUAL_UPDATE）
   │  ├─ working\           ok-ww 程序本体（ok/、src/、i18n、assets、工坊插件…）
   │  └─ python\            724 MB python 3.12 运行时 + 全部依赖库
   └─ data\config\          运行时配置骨架
```

体积构成：`ok-ww` 约 736 MB（其中 `python\` 724 MB），其余合计不到 1 MB。压缩后约 299 MB。

## 明确不包含

| 内容 | 原因 |
|---|---|
| `logs\`、`screenshots\`、`cache\` | 本机运行残留，含路径与使用痕迹 |
| `configs\`（除 `ui_config.json`、`Basic Options.json`） | 打包者的任务配置、账号相关设置 |
| `stealth_shadow.txt`、`stealth_launch.cmd` | 指向打包者本机的影子路径，对方首次启动会自己重建 |
| `stealth.json` 的 `seed` | 中性名种子，删掉后每个接收者生成自己的一套名字 |
| `.git`、`.gitattributes`、`.gitignore`、`tools\`、`docs\`、`CHANGELOG.md` | 开发用，与运行无关 |
| `__pycache__`、`*.pyc` | 首次运行会自动生成 |
| `dist\`、`hang-*.txt`、`OKWW-GB_backup_*` | 打包产物与调试转储 |

## 对方怎么用

1. 解压到**纯英文路径**（如 `D:\OKWW-GB`），不要放桌面/中文/OneDrive；
2. 双击 `OKWW-GB 启动.cmd`，UAC 点“是”；
3. 首次启动约 10~20 秒：把 `stealth\` 部署进 `ok-ww`，在 `%LOCALAPPDATA%` 下建影子运行时；
4. 预检窗口 12 项全绿 → ok-ww 主窗口出现即可使用；
5. 以后每次启动都双击同一个 `OKWW-GB 启动.cmd`（约 5~8 秒）。

## 会和打包者不一样的地方

| 项 | 说明 |
|---|---|
| 中性名（进程名 / 窗口标题 / 影子目录） | seed 已剔除，每台机器生成自己的一套，不会所有人一样 |
| 配置 | 全部默认值，不含发布者的任务设置 |
| 影子运行时 | 在对方自己的 `%LOCALAPPDATA%` 下新建 |
| 日志 | 从零开始 |

程序本身（ok-ww v3.8.25、stealthfw 2.0.0、工坊 1.1.4）与发布者逐字节相同。

## 文件名与校验

- 包名：`OKWW-GB_v<OKWW-GB 版本>_share.zip`，例如 `OKWW-GB_v3.8.25.5_share.zip`
- 同目录会生成 `.sha256`，接收方可用 `certutil -hashfile <文件> SHA256` 比对
