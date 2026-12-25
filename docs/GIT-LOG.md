# OKWW-GB 提交记录

仓库位置：`D:\automated software\OKWW-GB`（原名 `D:\MCWW` → `D:\OKWW-GB` → 2026-12-11 17:23 挪到现在的路径）；远程 `https://github.com/Moore-king/OKWW-GB`。
`git log --oneline` 可以直接对照。

口径说明：

- **项目仓库从 2026-12-10 17:23 才开始记录**，此前的 v3.8.20 → v3.8.25 升级过程没有提交历史，只有 `README.txt` 与 `CHANGELOG.md` 里的文字记录。
- 首个提交是当时状态的快照（基线），此后每次改动一次提交。
- `329d45c` 是换行符统一提交，改动行数很大但**内容无变化**，只是 CRLF/LF 归一，看 diff 时跳过它。
- 本文件是 v3.8.25～v3.8.28 初期（2026-12-10 至 12-12）的提交记录存档；之后的改动见
  `CHANGELOG.md`、`docs/DEVLOG.md` 与 `git log`。

| # | 提交 | 时间 | 改了什么 | 为什么 |
|---|---|---|---|---|
| 1 | `4eba6fa` | 12-10 17:23 | 全量基线：ok-ww v3.8.25 代码、stealthfw 2.0.0、工坊 1.1.4、tools、README | 建立版本库，之后每次改动都可对比 |
| 2 | `bb7b303` | 12-10 17:23 | `tools/upgrade_from_zip.py`：检测到 `.git` 就不再复制 83 MB 备份，改为自动 `git commit` + 打 tag | 备份目录堆在 D 盘根目录，体积大且难管理 |
| 3 | `8a6d6d8` | 12-10 17:24 | `stealthfw/watchdog.py`：缓存主窗口句柄，只在句柄失效时重新枚举 | 原实现每 2 秒枚举全系统顶层窗口，怀疑是周期性卡顿源（后证实不是） |
| 4 | `d423633` | 12-10 17:37 | `stealth.json`：`window.hide_from_capture` 由 `false` 还原为 `true` | 曾为对照实验临时关闭防录屏，按要求还原，不动隐蔽层 |
| 5 | `0504308` | 12-10 17:38 | 工坊插件源码纳入版本库（`working/.gitignore` 默认忽略 `ok_import/`，用 `git add -f` 强制纳入）；`WorkshopTab.py` 加“>800 行不着色” | 插件和补丁原本不在备份里；尝试修切换卡顿 |
| 6 | `7828448` | 12-10 17:52 | 撤回上一条里的高亮阈值；删除 `slow_ui_log` 计时、`ui_lag` 监控及对应配置键 | 实测无效，按要求全部撤回 |
| 7 | `a66c89e` | 12-10 18:01 | `tools/build_share_zip.py`：剔除 `tools/`、`.gitignore`、`hang-*.txt` | 分享包只留能运行的文件 |
| 8 | `329d45c` | 12-10 18:24 | 新增 `.gitattributes` 并 `git add --renormalize`：py/md/json 用 LF，cmd/bat/ps1 用 CRLF，二进制不做转换 | 之前几次提交的 diff 被行尾变化淹没（如 `__init__.py` 显示改了 684 行，实际只改十几行） |
| 9 | `a05312d` | 12-10 18:30 | 版本体系：`config.py`、`app.json`、`stealth_launch.cmd`、`ok-ww.cmd` 统一为 `v3.8.25.0`；升级工具改为“官方版本 + `.0`”；新增 `CHANGELOG.md`、`docs/`；重写 `首次使用.txt` | 项目要有自己的版本线，修订位跟随本项目改动 |

## v3.8.28.07（2026-12-12）：修好影子清理 + 两位修订位

| 改了什么 | 为什么 |
|---|---|
| `stealthfw/shadow.py`：`_looks_like_shadow` 改为结构判断（`python312.dll` + `app` 入口 + owner/app.json/顶层 `.py`），不再要求 `startup.py` 与 `app.json` 同时存在 | 加载器名按 seed 六选一、coco 影子没有 app.json，旧条件在任何 seed 下都认不出影子，v3.8.28.1～.6 的“清理”删了 0 个 |
| 同上：新增 `LEGACY_PATH_HINTS`、`_is_in_use()`；`cleanup_others` 增加 `current_app` / `skipped` / `failed` | 老包改名后也要认得出来；正在运行的影子必须跳过并如实报告，不能假装清干净 |
| `stealthfw/cli.py`：`repair` 与 `cleanup --purge-others` 传出 `skipped` / `failed` | 同上，让使用者看得见没清掉的部分 |
| 新增 `tools/version_rule.py`、`tools/check_version.py`；CI 改用后者 | 版本号规则此前散落各处、写法不统一；CI 旧正则 `v\d+\.\d+\.\d+\.\d+` 不强制两位修订位 |
| `tools/upgrade_from_zip.py`：改用 `version_rule`，上游不变时保留修订位；**不再自动打 tag** | 重跑同一份官方包不该白白 +1；打 tag 属于发版动作，要维护者同意 |
| `tools/publish_release.py`：要求原样输入 tag 确认；拒绝非两位修订位的 tag | 发 Release 是公开且难收回的动作，不能误触 |
| 文档：README / CHANGELOG / CONTRIBUTING / MAINTENANCE / DEVLOG / PACKAGE / 模板统一口径 | 之前 README 写 `.0`/`.1` 与 CHANGELOG 的 `.07` 自相矛盾，清理说明重复且互相打架 |
| `tools/sync_framework.py` 同步部署源 | `stealth\files` 里的 `cli.py` / `shadow.py` 落后于运行副本，CI 会挂 |

验证：`tools/check_version.py` 通过；`sync_framework.py --check` 一致；合成影子端到端 17 项全过
（已发布的 HEAD 代码对照：识别 0 个、删除 0 个）。

## v3.8.28.1（2026-12-12）：清理孤儿影子

| 改了什么 | 为什么 |
|---|---|
| `stealthfw/shadow.py` 新增 `cleanup_orphans`；`cli.py` 的 `repair` 每次启动调用，并新增 `cleanup` 命令 | 换包会生成新影子，旧影子指向的安装删掉后不应永久残留 |
| 只删 `app` 联接目标缺失的孤儿；目标仍在的跳过 | 两个版本可能并存，不能抢正在用的影子 |
| README / 首次使用 / MAINTENANCE / CHANGELOG 写清规则与手动清理 | 使用者需要知道旧影子去哪了、怎么处理 |

## v3.8.28.0（2026-12-12）：跟随官方 3.8.28

| 改了什么 | 为什么 |
|---|---|
| 官方应用文件整体替换：新增 4 / 变更 42 / 清理 302 个 `__pycache__` | 官方新增兑换码任务、ok-script 3.0.27b1、云游戏 CDP、精简 OpenCV/OpenVINO |
| `config.py` 重打：`version=v3.8.28.0`、`plugin=True`、去 `mirrorchyan_rid` | 与历次升级一致，官方更新器会覆盖这些 |
| `app.json` → `v3.8.28.0` + `MANUAL_UPDATE`；`ok-ww.cmd` 同步官方新版 | 版本号一致；启动脚本里的版本号要跟着走 |
| 官方包根新增 `ok-ww-updater.cmd` / `pyappify-package.json`，继续排除 | 会激活整包自动更新，覆盖 `config.py` 的本地改动 |
| python 运行时只补 `websockets 17.4`，其余不动 | 新任务浏览器控制懒加载 websockets；`python312.dll` 与官方一致 |
| 隐蔽层双份一致；`stealth.json`、工坊、`configs`、`ok_import` 未动 | 升级只换官方应用代码，本地层保持原样 |

验证：CI 四项通过；自检 11/12（`elevated` 未提权为红）；实启动 `Recorder v3.8.28.0 China`、
日志 `runtime init v3.8.28.0`、关闭正常、无更新检查记录。

## 以后每次升级会看到什么

`python tools\upgrade_from_zip.py "<官方包>" --apply` 会：

1. 打印“新增 / 变更 / 删除”文件清单（预览时不改任何文件）；
2. 用官方文件整体替换 `working/`（保留 `stealthfw/`、`ok_import/`、`configs/`、`logs/` 等）；
3. 重打 `config.py`（`plugin=True`、去 `mirrorchyan_rid`、版本 `<官方版本>.0`）与 `app.json`；
4. 重新生成 `stealth_launch.cmd`；
5. `git add -A` → 提交 `upgrade: vX.Y.Z.n -> vA.B.C.0` → 打 tag。

所以一条 `git log` 就能看出“哪一天、从哪个官方版本升到哪个、动了哪些文件”。

## 补充

- `v3.8.25.1`（12-10 21:45）：移除卡死看门狗与 `diagnostics` 配置，护栏线程改为装完即退出。
- 这一版只做减法，不涉及游戏行为，属于“官方版本不变、本修订位递增”的例子。

- `v3.8.25.2`（12-10 22:10）：补 `LICENSE-AGPL-3.0.txt` 与 `NOTICE.md`（授权合规），不动运行逻辑。

> 本文件记录的是本地仓库的提交；仓库公开后，远端新增的提交以 GitHub 为准。

- 2026-12-10 23:5x：发行物与启动器统一为 `OKWW-GB`（原 `MCWW`），仓库/发行包/文档命名一致。

## v3.8.25.8（2026-12-11）：整包改名后启动器 exit code 1

| 改了什么 | 为什么 |
|---|---|
| `stealthfw/shadow.py`：`_junction` 用 `lexists` 认断链、先 `rmdir` 摘链接、失败再复制；`is_ready` 核对实际指向 | 断链联接的 `isdir` 是 False，旧代码因此以为没有链接 → mklink 撞 WinError 183 → 复制兜底也撞 183，整条影子链断掉 |
| 同上：mklink 输出按控制台代码页解码 | `text=True` 按 UTF-8 解 GBK 报错会抛 UnicodeDecodeError，错误文本变空白，用户只看到乱码 |
| `stealthfw/cli.py`：新增 `repair` 子命令 | 只要核对/修复链接，不重装各层（启动器每次都要用，不能带副作用） |
| `stealth/run.ps1`：临时切 `Continue`、统一在 working 目录调用、失败打印排查顺序并 `exit 4`；就绪判断改用 `[IO.Directory]::Exists` + 退出码 | PS 5.1 把子进程 stderr 当终止性错误，脚本在兜底逻辑之前就退出了；另外 `Test-Path` 对断链联接返回 True，会假装成功 |
| 删除 `shadow_copybuild.py`、`apply_fix.ps1`、`安装补丁.cmd`、`working/shadow.py` | 三套影子构建/补丁机制互相重复、各自演化，正是「修 A 不修 B」的来源；启动器现在自己会修 |
| 新增 `tools/sync_framework.py`，CI 加 `--check` | `stealth\files` 部署源已停更（缺 watchdog.py、shadow.py 是 12-05 老版本、stealth.json 留着作者 seed），补装等于装回旧代码 |
| `README.txt` → `docs/DEVLOG.md`；README/首次使用修正预检项数与影子路径写法 | 文件名与 README.md 混淆，且开发记录不该随包分发 |

验证：断链现场跑启动器 → 5 个联接全部改指、11 项预检只 `elevated` 红（未提权）；
把发行包解压到新路径首次启动 → 自己生成 seed 与影子、预检通过；
再把包改名后启动 → 联接自动改指到新路径。

## v3.8.26.0（2026-12-11）：第一次随官方发版

| 改了什么 | 为什么 |
|---|---|
| `ok-ww` 代码整体换成官方 v3.8.26（实际代码只变 3 个文件：DeviceManager、child_session_tab、kit/tabs） | 上游修了"关闭时误杀 OK-Manager 共用子会话"和标签文字被切 |
| `config.py` 重打：`version=v3.8.26.0`、`plugin=True`、去 `mirrorchyan_rid` | 官方更新器会覆盖这些，手动重打是唯一办法 |
| `app.json` → v3.8.26.0 + `MANUAL_UPDATE`；`stealth_launch.cmd` 重新生成 | 影子启动器里的版本号要跟着走 |
| 删除 299 个 `__pycache__/*.pyc` | 升级脚本把本地编译缓存当成"新版没有的文件"，逐条确认过无源码 |

隐蔽层与工坊没有改动；`docs/DEVLOG.md` 里记了逐文件 diff 与验证结果。
