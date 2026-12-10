# OKWW-GB 提交记录

仓库位置：`D:\MCWW`（本地，无远程）。`git log --oneline` 可以直接对照。

口径说明：

- **项目仓库从 2026-12-10 17:23 才开始记录**，此前的 v3.8.20 → v3.8.25 升级过程没有提交历史，只有 `README.txt` 与 `CHANGELOG.md` 里的文字记录。
- 首个提交是当时状态的快照（基线），此后每次改动一次提交。
- `329d45c` 是换行符统一提交，改动行数很大但**内容无变化**，只是 CRLF/LF 归一，看 diff 时跳过它。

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
