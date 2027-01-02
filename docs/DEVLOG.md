# OKWW-GB DEVLOG（当前版本 v4.0.7.01；最新在上，版本索引见下）

<!-- 版本索引（最新在上；详细逐轮见 开发者工作流程-历史复盘.md；发布说明见 docs/release-notes/）

| 版本 | 轮次（时间） | 主题 |
|---|---|---|
| v4.0.7.01 | 2027-01-03 02:40（流程优化轮：发布工具并行化 + 工作流程 §17，无包体变化）/ 02:05（**发布轮**：tag v4.0.7.01 发布 + 三源独立复核；ok_coco_battle v3.0.9 / 工坊 v1.4.2 Release）/ 01:35（实施轮：内置 coco v3.0.9 快速刹停 / 工坊 v1.4.2 已导入标注 / 云视角锁 v1.1.0） |
| v4.0.7.00 | 2027-01-03 00:58（**发布轮**：rev9 发布构建 → tag v4.0.7.00 发布 + 三源复核；ok_coco_battle v3.0.8 / 工坊 v1.4.1 Release；工作流程整理）/ 00:36（rev8：改动记录补齐 + 临时文件清理，无代码改动）/ 00:30（rev7：方块对决双任务强制互斥 + ok-cube-duel 1.2.6）/ 2027-01-02 23:40（rev6：ok-cube-duel 规则补丁 rev1 + 插件页区别说明）/ 23:00（同号重建 rev5）/ 22:00（rev4）/ 21:50（rev3）/ 21:15（rev2）/ 20:30 / 19:18 | 同步官方 ok-ww v4.0.7（含 v4.0.6）+ 内置 ok-darts + 侧边栏分组/移动 + 插件页最终形态（全插件打开独立页面）+ 工坊/COCO 描述 + 关于页括号统一 + 内置插件同步 coco-ww v4.0.19（ok_coco_battle v3.0.8 / 工坊 v1.4.1 rev2）+ 剧情对话界面按 F 不开战 + ok-cube-duel 规则补丁 rev1 + **方块对决双任务互斥 / ok-cube-duel 1.2.6**；待审核 |
| v4.0.5.00 | 2027-01-02 03:15（v4.0.5.00 发布轮）/ 03:05（审核通过：插件发版）/ 02:50 / 02:30 / 01:55 / 01:36 / 00:50 / 00:10 / 01-01 23:55 / 23:40 / 23:15 / 21:55 | 同步 ok-ww v4.0.5 + 三插件对齐上游 v4.0.18、界面重做、切前台与兼容壳、特性参考图、独立更新窗口（待审核） |
| v4.0.3.00 | 2026-12-30 23:45 | 同步 ok-ww v4.0.3 + coco v3.0.6（已被 v4.0.5.00 取代） |
| v4.0.2.03 | 2026-12-28 | 已发布 |
| v4.0.2.02 及更早 | 2026-12-27 及之前 | 见文件下方与 release-notes |

-->
2027-01-03 02:40 流程优化与文档整理轮（维护者 02:06：「你这是误删了什么？整理下开发者工作流程以及其他文档…处理时间都很长，不优化下工作流程吗？自己复盘下」；tools 不进包，版本/包体不变仍 v4.0.7.01）：
- **误删范围（回答维护者）**：rev8 清理误删的是 `OKWW-GB/cache/playwright/`（12.7 MB，CDP / 浏览器串流的持久化 Chromium 浏览器资料：登录 Cookies / Local Storage / IndexedDB；代码引用 `src/user_data_transfer.py` `LOGIN_DIRS`、`browser.py` `user_data_dir`）。影响仅限本机该 profile 的云鸣潮/浏览器串流登录态（目录当前不存在，下次使用自动重建并需重新登录一次）；未波及游戏账号、`working/configs/`、游戏代码或其他用户数据；送回收站但无条目、不可恢复。误判根源：`.gitignore` 旧注释把它写成缓存 + 清理扫描按目录名；已改正注释并在 §1/§5/§10/§16 固化红线，本轮 §17 再固化"永不清理区"。
- **耗时复盘（v4.0.7.01 发布轮 ~17 分钟）**：GitHub 串行上传 4 资产 210s + 镜像串行同步 154s + 内联脚本串行三源全量校验 162s ≈ 9 分钟；另有 3 次返工：① 归档时把当前 v4.0.7.01 索引一并移出 dist；② 发布后改插件 CHANGELOG 使 40/40→39/40；③ 工坊 `test_no_self_update.py` 版本断言漏改。
- **工具并行化（`tools/`，不进包）**：
  1. `publish_release.py`：新增 `upload_stream`（http.client 1MB 分块流式上传，不整读 300MB）+ `ThreadPoolExecutor` 四资产并行上传；失败/缺资产时返回非 0。
  2. `sync_mirrors.py`：新增 `stream_upload`；CNB/AtomGit 两镜像 × 四资产 4 并发上传（单资产失败不影响其余，合并汇总）；`--git-only` 不再 stat 资产（dist 缺文件也能只推 git）；AtomGit 重试加 2s 间隔。
  3. 新增 `verify_release.py`：一条命令 33 项三源复核（本地自洽 / GitHub API size+digest / 三源 index sha256 / 三源 HEAD Content-Length / CNB+AtomGit 四资产全量流式 sha256 / 三源 master 与 tag refs），轻请求与流式分别并行；`--skip-stream` / `--dry-run`；实测 **33/33 PASS，64.2s**（原内联脚本 ~180s）。
- **工作流程/文档整理**：`开发者工作流程.md` 新增 **§17 效率与文档治理**（哈希绑定复用 / 发布后只改非包内文件 / 并行化 / 文档单一事实源 / 发布轮标准节奏 / 文档分工表 / 不假装优化项）；§0-6、§5-3/6/7/9、§8-6 引用 §17；§10 补 4 条踩坑（归档误移 index、发布后改插件 CHANGELOG、工坊版本断言漏改、三源校验/上传慢）；§14 加 `verify_release.py`；§2.1 tools 顶层 13→14 py；附录补 §64、§67；`docs/OKWWGB-vs-upstream.md` 三处 `13 py`→`14 py`；历史复盘 §67；`改动总账索引.md` 加发布效率行与 §67；`.workbuddy/memory/2027-01-03.md`。
- **验证**：`compileall tools` 过；`publish_release.py --dry-run`、`sync_mirrors.py --dry-run`、`sync_mirrors.py --git-only --dry-run`、`verify_release.py --dry-run` 正常；`verify_release.py --tag v4.0.7.01` 实跑 33/33 PASS（64.2s）；`check_release_ready` 40/40；上传并发路径本轮未实发（无发布动作），待下次发布首用验证并记录。
2027-01-03 02:05 v4.0.7.01 发布轮（维护者 01:48「审核通过」；tag v4.0.7.01 发布 + 三仓 Release + 三源同步）：
- **发布前复核**：OKWW-GB master `84c9ff0` 与远端一致、工作树干净；`check_release_ready` 干净树 **40/40**；dist 产物与实施轮构建一致（share 325,643,603 B `1c7719f4…` + sidecar 95 B、update 325,640,874 B `d415cff3…`、index 1,292 B notes 421 字）。
- **OKWW-GB 发布**：tag `v4.0.7.01` → `84c9ff0`；`publish_release.py --tag v4.0.7.01 --zip dist/OKWW-GB_v4.0.7.01_share.zip --yes` 上传四资产：share **325,643,603 B** `sha256 1c7719f4c16aa868ddcff5ad3e08f2d5a6ff40963bb8c699b448aa9522a8c2f4` + sidecar 95 B；update **325,640,874 B** `d415cff36fda5e1565f899a9b5c5c8114029376e25e76a0a19f75b11090a164b`；index **1,292 B** `sha256 378e877932ba04b054616bfa3e6c3536f625843fb2db295e11a3ef0705bb88ac`；API 复核 latest=`v4.0.7.01`、4 资产 size+digest 与本地一致、正文内部词 0。`sync_mirrors.py` 推 CNB/AtomGit master+tag 与 stable 四资产全 [OK]。
- **三源独立复核（全部 PASS）**：GitHub / CNB / AtomGit 三源拉 `okww-gb-win32-update.json` 均 1,292 B sha256 `378e8779…` 与本地一致；三源四资产 HEAD Content-Length 与本地一致；CNB/AtomGit 四资产**全量流式 sha256** 与本地相等（share 1c7719f4… 325,643,603 B、update d415cff3… 325,640,874 B、sidecar 82af0016… 95 B、index 378e8779… 1,292 B）；三源 `master` 与 `v4.0.7.01` 均指向 `84c9ff0`。
- **插件发版（审核通过；zip 从已提交源码重建，文件集合与上一版一致）**：① `ok_coco_battle` **v3.0.9**：176 文件 **1,130,227 B** `sha256 d6c44d2aa6a4167eb3c8db7ff812fa35fa976201dc0a118d690f82000e72d72a` + sidecar 93 B；包内 manifest 3.0.9、`_GbAbortWatcher`、总账 v3.0.9 均在；push main `872ae52..4f5b961`、tag `v3.0.9`→`4f5b961`；Release `ok_coco_battle v3.0.9`（zip+sidecar，API digest 一致）；发布后文档提交 `f3ca1a6`（总账/CHANGELOG 标已发布）→ 复核发现 OKWW 包内 CHANGELOG 与插件仓 HEAD 不一致（`check_release_ready` 39/40），补提交 `980eb00` 将 CHANGELOG 恢复为发布包快照（总账已发布标记保留；CHANGELOG 状态随下个版本提交更新）。② `ok-team-workshop-GB` **v1.4.2**：16 文件 **347,321 B** `sha256 24395cdb170c7c9e757eb86d8b4bc994c45e809e1a1d541e6f9f7b6777de1db7` + sidecar 95 B；包内 manifest 1.4.2、`local_team_import_status`、CHANGELOG 1.4.2 均在；push main `89ce527..fc4516e`、tag `v1.4.2`→`fc4516e`；Release `队伍工坊 v1.4.2`（zip+sidecar，API digest 一致）；发布后文档提交 `3375e60`（README/总账/CHANGELOG 标已发布）→ 同上补提交 `54150f5` 恢复 CHANGELOG 快照（README/总账已发布标记保留）。
- **发布后收尾**：dist 旧版 v4.0.7.00 三文件（share/update/sidecar）移入 `归档/OKWW-GB_v4.0.7.00_本地旧构建/`（dist 只留 v4.0.7.01 四文件）；**更正**：首次移动时误把 dist 的 v4.0.7.01 索引（1,292 B `378e8779…`）一并移入归档，`sync_mirrors.py --git-only` 报缺 index 时发现——立即放回 dist，并从 GitHub Release `v4.0.7.00` 取回该版 `okww-gb-win32-update.json`（4,038 B sha256 `1863823f8595388322777effa3f54303483eff94e919086400aa690b721e3643`）入档；归档超期项 `OKWW-GB_v4.0.3.00_本地旧构建/` 送回收站清理（rc=0 aborted=0，复核不存在）；归档保留：v3.8.31 特殊包 / v3.8.37.03 旧加密包 / v4.0.5.00 / v4.0.7.00；`check_release_ready` 复核 **40/40**（首跑因插件 CHANGELOG 快照差异 39/40，恢复后通过）。
- **发布轮复验**：`check_version`（v4.0.7.01）/ `sync_framework --check`（27 文件一致）/ `check_runtime_deps` / `version_rule` doctest 通过；单测 **360 项全过**（宿主 104 + 插件 215；工坊首跑 39/41——`test_no_self_update.py` 仍断言 1.4.1/`## 1.4.1`（实施轮升 1.4.2 时漏改版本断言），补提交 `7f1d632` 改为 1.4.2 断言后 41 项全过；`tests/` 不进包，不影响已发布 zip）；`check_release_ready` 干净树 **40/40**；五套 E2E 与 zip 实测沿用实施轮同一构建（share/update 字节哈希一致，未重跑）。
- **文档**：本文件；`docs/OKWWGB-vs-upstream.md` 发布状态；工作流程手册当前状态/§2/§2.1/§13/§13b/附录 §66；历史复盘 §66；`改动总账索引.md`；`.workbuddy/memory/2027-01-03.md`；两插件仓发布状态文档提交（docs-only，tag 不变；工坊另补 `7f1d632` 修正测试版本断言）。
2027-01-03 01:35 v4.0.7.01 实施轮（维护者 01:25「都可以开动」：实施上一轮评估的 ① coco 快速刹停、② 云视角锁 1.1.0、③ 工坊已导入标注、④ 评估 Wuwa 新包；待审核，未打 tag/未发布）：
- **① ok_coco_battle v3.0.8 → v3.0.9（176 文件；仅改 `coco_src/combat_tasks.py`）**：新增「重开 / 暂停菜单快速刹停 + 清空角色实例」——`_GbAbortWatcher` 后台 50ms 线程（物理 ESC 上升沿，脚本自按 ESC 用 send_key/send_key_down/send_key_up 时间窗过滤；非前台/F9 暂停不计）+ 每 200ms 对 `executor._last_frame` 32 步长纯黑采样（`max<12`，连续 ≥0.35s）；`AutoCombatTask.sleep()`/`next_frame()` 末尾只查两个布尔位，ESC 后 0.15s 核对 `in_team()[0]`（2s 窗口）→ `reset_auto_combat`（清 `chars`/`freeze_durations`）+ 抛 `NotInCombatException`；`run_auto_combat` 正常结束清 `chars`/`freeze_durations`；不镜像改动、不加设置项、不改默认值。新增 `tests/test_combat_fast_abort.py` 10 项（14 模块 215 项）；E2E `fast_abort` 探针。
- **② ok-cloud-pointer-lock v1.0.0 → v1.1.0（4 文件）**：本地仓 `66c68c1` 上游 v1.1.0 基线（zip 原样）→ `679c57e` 适配（删 `plugin_updater.py` 与 `install_updater_ui()` 接线、`_enabled=False`、桥接初始 `fake` 上游已自带、README 适配说明 v1.1.0；MIT LICENSE 保留）。新增宿主单测 `tools/tests/test_ok_cloud_pointer_lock.py` 2 项（manifest/许可、无自更新 + 默认关/初始 fake）。
- **③ ok-team-workshop-GB v1.4.1 → v1.4.2（16 文件；仅改 `WorkshopTab.py`）**：`local_team_import_status(code, team_classes)`（读 `custom_teams/<队伍>/team.json`，版本忽略大小写与 `v` 前缀、作者任一侧缺失只看版本）→ 同版本按钮「已导入」(`secondary`) + 「本地已导入该版本，点击可重新导入。」；不同版本/作者悬停「本地已有该队伍代码（vX 作者），导入将覆盖。」；`WorkshopDialog.refresh_import_status()` 导入成功后刷新；五语言词条（zh_CN/zh_TW/ja_JP/ko_KR/es_ES）。新增 `tests/test_workshop_import_status.py` 3 项（41 项）。
- **④ WuwaSquareUp-Assistant v1.2.14 评估**：解包 `程序包.dat` 对比 `wwduel/cube` 引擎/数据——`fatedice_rules.json` 与 `dp_tables.npz` 与本地一致，`scoring.py` 数值（聚响/共舞/特效骰）与已吸收规则补丁 rev1 一致（差异仅注释/风格与有意未搬的 fast/chase、天气码特判）；v1.2.11–1.2.14 更新为配装/后台挂机/信标 OCR 修复（`wardrobe`/`prep`/`routes`/`DuelPolicy.exe`），无新的战斗内规则事实 → `ok-cube-duel` 不动。
- **⑤ 附加评估**：`ok-plugin-workshop` 1.1.1（插件工坊）与 `ok-team-workshop` 1.1.9 仍不引入（在线商店/自更新与红线冲突；工坊 FStartCompat 与 coco 上游 FKeyStart 重复且 hook 打不中 `coco_src.*`），仅借鉴其快速刹停思路重写进桥接层；`ok-cloud-pointer-lock` 1.1.0 zip 来自用户 Downloads（sha256 `41e20a41…`）。
- **版本/文档**：宿主 `v4.0.7.00` → `v4.0.7.01`（`working/config.py`、`app.json`、`host_patches/files/config.py` + manifest `config.py` patched_sha1 `6531699c…`、E2E 默认包名/版本）；CHANGELOG/README/NOTICE/PACKAGE/vs-upstream（增补 8）/release-notes/v4.0.7.01.md；ok_coco_battle CHANGELOG/README/总账/上游同步；工坊 CHANGELOG/README/总账；cloud README 适配说明；内置副本同步。
- **验证**：单测 **360 项全过**（宿主 104：扩展原 102 + `test_ok_cloud_pointer_lock.py` 2；插件 215：14 模块，含 `test_combat_fast_abort.py` 10；工坊 41：含 `test_workshop_import_status.py` 3）；`compileall` / `check_version`（v4.0.7.01）/ `sync_framework --check`（27 文件一致）/ `check_runtime_deps` / `version_rule` doctest 全过；五套 E2E 全 PASS（isolated_host 含 `fast_abort` 探针；switch_persist；updater_local；updater_window 急修 `v4.0.7.01`；upgrade old v4.0.5.00 → v4.0.7.01 ranged + full 均 `hard_diffs=0 soft_diffs=5`）；`check_release_ready` 干净树 **40/40**。
- **构建**：share `OKWW-GB_v4.0.7.01_share.zip` **325,643,603 B** sha256 `1c7719f4c16aa868ddcff5ad3e08f2d5a6ff40963bb8c699b448aa9522a8c2f4` + sidecar 95 B；update **325,640,874 B** sha256 `d415cff36fda5e1565f899a9b5c5c8114029376e25e76a0a19f75b11090a164b`；index **1,292 B**（notes 421 字）；zip 实测 share 7908 / update 7899 条目、manifest 7844 / root_files 52，包内 coco 3.0.9（`_GbAbortWatcher`）、工坊 1.4.2（`local_team_import_status`）、云视角锁 1.1.0（无 `install_updater_ui`、无 `plugin_updater` 文件）、config `v4.0.7.01` 均在 share/update。
- **提交**：OKWW-GB `1d684ad`（代码/内置副本/文档）+ 文档回填提交；`ok_coco_battle` `4f5b961`、`ok-team-workshop-GB` `fc4516e`、`ok-cloud-pointer-lock` `66c68c1`→`679c57e`（本地，未推）；未打 tag / 未发 Release（待审核）。
（维护者 00:42「开发者工作流程整理下，全部审核通过」；发布构建 rev9 + 三仓 Release + 三源同步 + 工作流程整理）：
- **发布前收尾（rev9，无功能改动）**：订正 `.gitignore` 中 `cache/` 注释——`cache/playwright` 是 CDP 浏览器持久化资料（`src/user_data_transfer.py` `LOGIN_DIRS`、`browser.py` `user_data_dir`，存登录 Cookies/Local Storage），**用户数据绝不可清理**；订正 CHANGELOG rev8 清理记录措辞。重建 share/update/index，`check_release_ready` **40/40**（首跑 39/40 是 sidecar 未更新，更新后通过）。
- **清理事故更正（如实记录）**：00:33–00:34 rev8 清理误将 `OKWW-GB/cache`（12.7MB，playwright 登录资料）送回收站；回收站无对应条目，无法恢复（`%TEMP%` 内旧条目仍在，排除回收站被清空）；影响仅本机该 profile 的云鸣潮/浏览器串流登录态，下次启动自动重建目录并需重新登录。已修正 `.gitignore` 误导注释并在工作流程踩坑速查/§5-9 固化「`cache/playwright` 用户数据禁止清理」；最终 rev8 记录（CHANGELOG/历史复盘/记忆）同步更正。
- **验证（发布轮完整跑）**：单测 **345 项全过**（宿主 102 + 插件 205 + 工坊 38）；插件 205 首跑 keybar `LayerTest` 2 项桌面窗口层级时序失败，单跑该类与整套重跑均 OK（环境敏感项）；五套 E2E 全 PASS（isolated_host / switch_persist / updater_local / updater_window / upgrade_old_release：old v4.0.5.00→v4.0.7.00 ranged+full 均 `hard_diffs=0 soft_diffs=5`，用 rev9 包实测）。
- **OKWW-GB 发布**：tag `v4.0.7.00` → `31ac9fd`（master 已推）；GitHub Release（`publish_release.py`）四资产：`OKWW-GB_v4.0.7.00_share.zip` **325,635,673 B** `sha256 ca1a305f4588ef030e091f9ac330e6f0b1dd96b26e15e245776a51d40a84abd2` + sidecar 95 B；`OKWW-GB_v4.0.7.00_update.zip` **325,632,944 B** `c9878d86b667dd94310d749f0cf972fd0bbd0d8b5e7d7cf428a1fc1267f59252`；`okww-gb-win32-update.json` 4,038 B（notes 1490 字）；API 复核 4 资产 size/digest 与本地一致；正文内部词检查 0。`sync_mirrors.py` 推 CNB/AtomGit：源码/tag 推送 OK，stable 四资产上传 OK；三源 index 拉取 sha256 均 `1863823f8595388322777effa3f54303483eff94e919086400aa690b721e3643`（4038 B），四资产 HEAD Content-Length 与本地一致。
- **插件发版（审核通过）**：① `ok_coco_battle` **v3.0.8**：打包前发现 3.0.8 旧 zip 含过时 docs（适配改动总账），按规则重建（176 文件、排除 tests/tools/dist/.gitignore/settings.json/__pycache__、文档更新后）→ **1,125,077 B** `sha256 5fb71824dc649de0f9b8437a2b05b149435e7857b4bc5d512177c01b769cd781` + sidecar 93 B；push main `dbfb122..872ae52`、tag `v3.0.8`→`872ae52`；Release 名称 `ok_coco_battle v3.0.8` 资产 zip+sidecar，API 复核 digest 一致。② `ok-team-workshop-GB` **v1.4.1**：zip 16 文件 **346,504 B** `sha256 879bf1281a9f22283ec7999a85161863ee5f7febe185f92c7230d407761fa04d`（与旧包内容逐文件一致，未改） + sidecar 95 B；push main `225c5be..48e84d5`、tag `v1.4.1`→`48e84d5`；Release 名称 `队伍工坊 v1.4.1`，API 复核一致。
- **文档**：工作流程手册整理（保留 §0–§16 编号，压缩历史细节、更新发布后状态与计数）；历史复盘 §63；总账索引更新；`.workbuddy/memory/2027-01-03.md` 追加。仓库侧 `docs/DEVLOG.md`、`docs/OKWWGB-vs-upstream.md` 更新发布状态（文档提交，tag 后只改文档）。
2027-01-03 00:36 v4.0.7.00 同号重建 rev8（维护者 00:29「okwwgb 对原版 okww 的改动、各个插件对上游的改动都要记录好，还有临时测试文件该删的删，不准删错」；无代码改动、待审核）：
- **改动记录补齐**：① `docs/OKWWGB-vs-upstream.md`：tools/docs 计数改「顶层 13 py + 2 cmd、host_patches/files 21 py + po/mo/清单、tools/tests 18 py、release-notes 43 md」；工坊段改 v1.4.1 rev2 / 16 文件 / v4.0.19；cube 段改发布版 1.2.6（含规则补丁 rev1 + README 指引）；cloud 段加 README 指引；**补 `working/ok_import/ok_darts/` 段**（8 文件 + input_driver 适配 + README 指引）；§四 version 行改「按版本写入，当前 v4.0.7.00」；§六 更新清单 7615→**7844 条（v4.0.7.00 rev7 包实测）**；§七 自检 ok_import 四插件 235→**五插件 246 文件**；§八 增补 6（rev6 规则补丁）、增补 7（rev7 互斥 + cube 1.2.6）。② `改动总账索引.md`：22 上游文件 / manifest 23 条；新增 `ok-cube-duel` / `ok-cloud-pointer-lock` / `ok-darts` 三行（改动记录在各自 README「OKWW-GB 适配版说明」）。③ `开发者工作流程.md` §2.1：coco adapted 25 / NOT_MIRRORED 67；工坊/第三方改动记录指引；`config.py` 版本行 v4.0.7.00；`start_controller`/`task_manager` 补 rev7；`PluginTab` rev4（全插件打开独立页面，sha `c9366720…`）；`AboutTab` 11 项与统一括号；补 `ok/task/task.py`、`src/task/SquareUpTask.py` 两行；保留项 18→22；tools 计数。④ `ok-team-workshop-GB/docs/对上游coco-ww的改动总账.md`：v4.0.19 实测行数（TeamDetails 572/606、CharacterCodeTab 2677 行）、`test_workshop_coco_ww418.py` 13 项、manifest `description`、§4 标题 v4.0.19。⑤ `ok_coco_battle/docs/适配改动总账.md`（含内置副本同步）：§1 补 `coco_src/` 桥接层（combat_tasks/run_cleanup/keybar_settings）与 v3.0.8/新增测试清单。⑥ `ok-cloud-pointer-lock/README.md`（含内置副本）：清掉残留「插件内一键更新 / 更新插件」旧文案（改随 OKWW-GB 整包更新）。⑦ `NOTICE.md`：工坊改 v1.4.1 rev2 / 16 文件 / coco-ww v4.0.19；`README.md` 工坊链 1.4.1；`CHANGELOG.md` 头部工坊 1.4.1 + rev8 小节。
- **临时文件清理（只读扫描 130 项 → SHFileOperationW 送回收站，逐项复验；**更正：清单里的 `OKWW-GB/cache` 实为 CDP 浏览器登录资料，属误删用户数据，见 00:58 发布轮条目**）**：`__pycache__`/`.pytest_cache` 117 个（OKWW-GB 工作树与 tools、两插件仓、cube/cloud 本地仓、内置副本；不含 `python/` 运行时）、`OKWW-GB/stealth_build.log`、`working/logs`（1.8MB，重建为空目录）、`working/screenshots`（30MB 旧 BrowserCaptureMethod 测试截图，重建为空目录）、`ok_team_workshop/.cache`（工坊网络缓存 0.6MB）、`.workbuddy/tmp/tog0~2.png`、`%TEMP%/okww_e2e_old_ranged-incremental_u6iuu06v`（14MB；首次回收 rc=124，查明被残留 E2E 子进程 PID 23096 占用 → 终止后回收成功）+ `e2e_host.log`/`e2e_out.txt`/`e2e_upg.txt`。**未动**：`working/configs/` 用户数据、`working/cache/`（83MB 运行缓存，非测试遗留）、`working/stealth.json`/`stealth_launch.cmd`/`stealth_shadow.txt`、`python/`、`dist/`、`归档/`、`.workbuddy/memory/`。
- **验证/构建**：无代码改动，未重跑单测/E2E（rev7 已全过）；`check_release_ready` **40/40**（干净树，首跑通过）；zip 实测 share 7908 / update 7899 条目、manifest 7844 / root_files 52、包内 NOTICE 已为「v1.4.1 rev2，16 文件」且无 1.4.0 残留、CHANGELOG 含 rev8。
- **构建**：share `OKWW-GB_v4.0.7.00_share.zip` **325,635,539 B** sha256 `e7f520d3e2e1b9eb043655aac0e6056bc82978973d934bcccd4572b2a221362e` + sidecar 95 B；update **325,632,810 B** sha256 `b716977a1305973d96da1b65760ca132b54bb551d1e1bded43db8517118a73a3`；index **4,038 B**（notes 1490 字）。
- **提交**：OKWW-GB `cbbfbe5`（文档/记账/NOTICE/README/CHANGELOG + 内置副本同步）+ 文档回填提交；`ok_coco_battle` `872ae52`、`ok-team-workshop-GB` `48e84d5`、`ok-cloud-pointer-lock` `4078b85`（本地，未推）；未打 tag / 未发 Release（待审核）。
2027-01-03 00:30 v4.0.7.00 同号重建 rev7（维护者 23:56：截图两个方块对决触发任务都开着，要求「确保两者只能独自开一个」；ok-cube-duel 更新后版本迭代为 1.2.6（原作者后续更新会发）；整体再查 OKWW-GB：哪些不该上传源码、哪些不该打包装进发行包、发行包默认开启/关闭清单、整理开发者工作流程、更新过时文档；待审核，未打 tag/未发布）：
- **方块对决双任务强制互斥**：宿主 `ok/task/task.py` `TriggerTask` 新增类属性 `exclusive_group` + `exclusive_group_peers()` + `disable_exclusive_group_peers()`，`enable()` 后自动停用同组其它已启用任务并写回 `_enabled`；`src/task/SquareUpTask.py` 与插件 `CubeDuelBattleTask` 同声明 `exclusive_group = "square_up"`；`ok/core/task_manager.py` 新增 `_enforce_exclusive_triggers()`（启动加载/插件重载后同组只留 1 个启用：配置 mtime 最近者胜，平手/取不到时内置任务优先；`__init__`/`load_imported_tasks`/`_reload_tasks` 末尾调用）；`ok/core/start_controller.py` `_mark_task_enabled` 启用后调用 `disable_exclusive_group_peers()`。host_patches 21→**23 条**（新增 `ok/task/task.py` base `f41f0541…`→`2166f2c7…`、`src/task/SquareUpTask.py` base `f9e145fb…`→`6b0a5855…`；`task_manager.py` `2ad50c20…`、`start_controller.py` `d2848b46…`）。
- **ok-cube-duel 升版 1.2.6**（本地仓 `ee7539f`；前序 `64b4752` 规则补丁 rev1）：`manifest.json` version 1.2.5→1.2.6、description 写「开一个自动停用另一个」；`CubeDuelBattleTask` 加 `exclusive_group="square_up"`、任务描述同；README 徽章 1.2.6、适配说明、对照表、更新记录；仍 42 文件、默认关；内置副本同步（`diff -rq` 零差异）。
- **测试**：新增 `tools/tests/test_trigger_exclusive.py` **6 项**（启用一侧停用同组另一侧正反两向、组外/无组不受影响、启动收敛取最近启用者正反两向、mtime 相同/缺失内置优先、单开 noop）；宿主 96→**102**（合计 **345** 项 = 宿主 102 + 插件 205 + 工坊 38）；`e2e_isolated_host.py` 新增 `exclusive_guard` 探针（真实 `SquareUpTask`/`CubeDuelBattleTask` 同组、双向 `disable_exclusive_group_peers`、`_enforce_exclusive_triggers` 只留一个并写回 `_enabled`）。
- **仓库/发行包/默认开关审查（workflow §16）**：GitHub 跟踪文件无密钥/用户配置；本机路径/主机名脱敏（`docs/DEVLOG.md`、`docs/GIT-LOG.md`、`tools/upgrade_from_zip.py`、`ok_coco_battle/docs/适配改动总账.md`、`ok-team-workshop-GB/docs/对上游coco-ww的改动总账.md` → 工作区/占位符）；share zip 无 tools/tests/内部文档/pyc/用户数据；可讨论项（空目录 logs/cache、内置插件 CHANGELOG/NOTICE、ok/agent_resources、ok/test）未动待维护者定；默认开关清单：原版触发显示 6 个（自动拾取/自动登录/任务中跳过对话/防止鸣潮移动鼠标=开；快速旅行/官方方块对决=关），COCO 自动战斗=开、其余 COCO 任务手动、命运博弈/云视角锁/飞镖插件=关；插件总开关缺省全启用，插件页面默认全在侧边栏。
- **文档**：OKWW-GB CHANGELOG/NOTICE/README/PACKAGE/vs-upstream（22 上游文件 / 23 条补丁 / 工具 17 测试）/release-notes（v1.2.6 + 互斥，1491 字内）；ok-cube-duel README；`okwwgb-plugin-guide`（已在 main 提交 `2b5f3be` 并推送：manifest `description`/`author`、插件页与侧边栏、`exclusive_group`、禁自更新、发布自检）；插件仓文档脱敏提交（ok_coco_battle `7a74d87`、ok-team-workshop-GB `de7796c`，本地未推）；`开发者工作流程.md` 整理（状态/计数/§13c/附录 §61/新增 §16）。
- **构建/验证**：compileall / check_version / sync_framework --check / check_runtime_deps / version_rule doctest 过；五套 E2E 全 PASS；`check_release_ready` 干净树 40/40；zip 实测（share 7908 / update 7899 条目、manifest 7844 / root_files 52、cube manifest version 1.2.6 + exclusive_group、task.py/SquareUpTask.py 互斥代码、_enforce_exclusive_triggers 均在包内）；`check_release_ready` 40/40（一次通过）；五套 E2E 全 PASS。
- **构建**：share `OKWW-GB_v4.0.7.00_share.zip` **325,634,734 B** sha256 `453455e5c765d40e38b6682b39ff5f685e3bc70e487c286cd5520b6c564a7230` + sidecar 95 B；update **325,632,005 B** sha256 `bc2653fe94c806df2fd55331048c311710310230924d89ba754d6957d4abe4d0`；index **4,038 B**（notes 1490 字）；提交 `8b0e2db` + 文档提交；`okwwgb-plugin-guide` 文档推送 `2b5f3be`；`ok_coco_battle` 脱敏 `7a74d87`、`ok-team-workshop-GB` 脱敏 `de7796c`（本地未推）；`ok-cube-duel` `ee7539f`（本地）；未打 tag / 未发 Release（待审核）。
2027-01-02 23:40 v4.0.7.00 同号重建 rev6（维护者 23:21 五问：「rev 是啥」；图一夜之城副本地图没怪 + 图二与 NPC 对话截图；图三工坊场景分类是否来源于原版 coco-ww；图四「那就按你说的来，记得在 ok-cube-duel 插件页面注释下官方原生任务和 ok-cube-duel 插件的区别，供他人知晓选择」；图五「WuwaSquareUp-Assistant 相比 ok-cube-duel 是否只有一点需要借鉴」；待审核，未打 tag/未发布）：
- **ok-cube-duel 规则补丁 rev1（按事实独立重写；本地仓提交 `64b4752`，workbuddy 身份；仍记 v1.2.5 + 规则补丁 rev1，MIT，42 文件）**：参考 WuwaSquareUp-Assistant 的核对记录（其 `duel/ok_tasks/wwduel/cube/` 为上游 v1.2.5 改写副本；未复制其 AGPL 源码），按游戏内计分面板（BV12WSxzxEE7 p34/p35）与规则文本修正：
  - `engine/scoring.py`：`PAIR_SCORE_RESONANCE` → {1:350,2:100,3:120,4:150,5:200,6:250}；`DANCE_STRAIGHT_SCORES` 改为按连数（3/4/5/6 连 = 600/750/900/1250，任意起点），6 连顺子在共舞徽记下走共舞表；聚响 L2 双对子改为按各对子基础分 +10%（`sum(PAIR_SCORE_RESONANCE)//10`，不再整单 ×1.10）；新增 `combo_face_groups(labels, pips)`（same/straight_single/no_one_five 三组面掩码），铸铁 `80893011`/`80893013`、瑰盐 `80893016`/`80893018`、深空 `80893004` 只对**该骰所在得分组合**满足条件时加分。
  - `engine/weather_parser.py`：衡平·Ⅹ 的 1/5 点降分由写死 0.55 改为按规则文本 `降低(?:了)?N%` 解析（缺省 20% → 0.80）。
  - `engine/models.py`：`WeatherModifiers.damage_limit=1600`（律令·Ⅶ 单次伤害上限）、`TurnTrackers.group_used/run_used`。
  - `engine/dp_solver.py`：深黄 `80893035` 任意面锁点（每回合首次重投）、橙红 `80893036` 重投必出不同点数（其余五面各 0.2）；伤害封顶用 `w.damage_limit`（不再写死 1650）。
  - `engine/battle_solver.py`：新增 `weather_with_enemy_hp_cap()`（damage_limit = 敌方阶段最大生命 // 4，拿不到时回退 1600）、`reroll_pool_for_decision()`（非首投阶段的深黄按普通骰 `80893001` 计）；1600/1650 全部改 `w.damage_limit`；候选层硬规则（达到单次伤害上限立即结算 / `min_select_count>1` 且仅剩 1 骰无法合法选取提前结算 / 未满足结算或斩杀条件必须重投）；排序加 `finish=(is_lethal and SETTLE and penalty==0 and not select_self_damage)` 首位（可斩杀时直接收手，优先级高于重投估值；Top1/Top2 摘要显示「优先斩杀」）。
  - `data/dp_tables.npz`：按新计分重算（仅 `R/V_resonance_1..3`、`R/V_dance_1..3` 变化；82,396 → 83,231 B）。
  - `CubeDuelBattleTask.py`：追踪 `_enemy_max_hp`（本场观测到的最高敌方血量；初始化/重置/结算清零），律令·Ⅶ 下用 `weather_with_enemy_hp_cap` 动态更新 `damage_limit` 并 `replace(state, weather=…)`；`_log_weather` 显示上限；任务 description 注明与官方任务二选一。未搬：fast/chase 策略风格与 `advise/rejected` 钩子（wwduel 运行器专用）、天气码特判（无对手库数据源）。
  - **插件页区别说明**：`manifest.json` description 与任务 description 写明「官方原生「方块对决·命运博弈」任务负责找对手/配装/选难度到结算全流程；本插件只接管战斗内投掷/选骰/重投/结算，二者只启用一个」；README 顶部增「和官方原生任务怎么选」对照表 + 「OKWW-GB 规则补丁」清单，并清掉残留的「插件内一键更新」旧文案（更新与卸载段改为随整包更新）。
  - **验证**：新增宿主单测 `tools/tests/test_ok_cube_duel_rules.py` **14 项**（聚响对子表、共舞顺子表+命运 6 连 1500、聚响 L2 混合/双对子/L3、铸铁归属正/反例、深空归属、瑰盐归属正/反例、衡平 Ⅹ 三种文本、damage_limit 与 `weather_with_enemy_hp_cap`、深黄/橙红概率、深黄降级、封顶硬规则、斩杀优先（[1,2,2,4,5] 敌 300 分 150：新选 单1+单5 结算 300，旧排序会选单1 重投估值 385）、DP 新表取值 343.376/301.453）；宿主 82→**96**、插件 205、工坊 38，合计 **339 项**全过。
- **图二 F 防护实测**：对维护者给的夜之城 NPC 对话截图（1920×1080）放大到 3840×2160 做模板匹配：`btn_auto_play_dialog` 0.995、`btn_dialog_eye` 0.986（阈值 0.75 命中；`btn_dialog_close` 0.444 未命中，但前两枚已足够触发防护）；原分辨率（缩放 0.5）下 0.960 / 0.922 仍命中。
- **工坊场景分类口径**：矩阵/深塔/海墟/刷4C/通用 五项来自上游 coco-ww v4.0.19 `src/char/TeamDetails.py` `SCENES`（`matrix/tower/wastes/farm4c/general`）；「未标注」来自上游 `CharacterCodeTab.py` 筛选的 `Untagged`（`WORKSHOP_UNTAGGED`，没有场景标记的老包/未填配置）；工坊只照搬，无自有场景分类。定位列（椰果/进阶/轮椅/海墟上半/刷4C）同样来自上游 `STYLES`。
- **构建/文档**：CHANGELOG（rev6 小节）、NOTICE（cube 规则补丁 rev1）、README、PACKAGE、vs-upstream、release-notes（1500 字内改写 cube 句）；内置副本与本地仓 `diff -rq` 零差异。
- **构建**：同号重建 dist 四文件——share `OKWW-GB_v4.0.7.00_share.zip` **325,632,605 B** sha256 `591368f51509064608cf9d7dc994682193613729493d8934ced573d396009a3e` + sidecar 95 B；update **325,629,876 B** sha256 `d0ccf3913aeda494646d88874460030350a9324dff3753633dd0d6ffc84cd557`；index **4,050 B**（notes 1494 字）；zip 实测 share 7908 / update 7899 条目、manifest 7844 / root_files 52；五套 E2E 全 PASS；`check_release_ready` 40/40（首跑 38/40 因发行说明含内部词「补丁」→ 改「含规则修正」重编）。
2027-01-02 23:00 v4.0.7.00 同号重建 rev5（维护者 22:33：群里反馈的人在夜之城副本；「这个可以修复的，要我给你提供什么图片吗？」；原版 coco-ww 更新 v4.0.19；要求完整重讲三个方块对决方案；待审核，未打 tag/未发布）：
- **F 对话防护（修复夜之城副本过剧情按 F 自动攻击）**：`coco_src/combat_tasks.py` 桥接 AutoCombatTask 覆盖 `should_start_combat_by_key`：有新 F（`pressed > _f_consumed`）且检测到对话/剧情界面（宿主模板 `btn_dialog_close` / `btn_auto_play_dialog` / `btn_dialog_eye`，阈值 0.75）→ 作废本次 F（`_f_consumed = pressed`）+ 日志「F 开始战斗: 对话/剧情界面, 忽略」+ 返回 False；否则交给上游。夜之城剧情副本在 `in_realm()` 里算副本，上游未区分对话，故误开战。
- **同步 coco-ww v4.0.19（两插件）**：
  - `ok_coco_battle` **v3.0.7 rev5 → v3.0.8**（176 文件；提交 `054e170`；dist `dist/ok_coco_battle-3.0.8.zip` 176 文件 1,130,007 B sha256 `03a9941288d2dffd2e85186f2e4a831cabd522c7886c648aee49ff3a6f331357` + sidecar 93 B）。上游 v4.0.18→v4.0.19：上游 23 改 + 2 新增（`char/kits.py`、`task/kit_switch.py`）；镜像 20 文件三方合并（3 冲突：BaseCombatTask 导入合并 `CombatCheck` 宏兜底导入 + `MacroKit.send_input_left` + `kit_switch`；CombatCheck 保留 GB `wait_target_visible` 并加 `char_cannot_lock_on`；Anna 导入 Path + `statistics.median`），`gui/CharacterCodeTab.py`/`Labels.py` 不镜像（`CharacterCodeTab` 改动同步进工坊）。预检 上游 200 / 镜像 147 = clean 108 / adapted 25 / 已知不镜像 67 / new 0 / mirror-only 0。
  - **GB 适配（旧宿主 ok-script 3.0.40 兼容）**：`BaseCombatTask` 加 `before_input` 调用（click/send_key/send_key_down/mouse_down）、`send_key` 用 `check_key_interval`（AutoCombatTask 每键独立间隔）、`catch_up_pause` 在无 `executor.paused_seconds` 时用 `pause_start` 变化补算暂停时长（`resume_held_inputs` 同步标记）、`_gb_pause_start`；新特征模板 `lily_heavy_tale` / `youhu_no_antique` 放插件 `assets/templates/`，`Lily.py`/`Youhu.py` 改用 `_plugin_ns()` 前缀常量（同 Anna 方案，不改宿主 Labels/assets）。
  - `ok-team-workshop-GB` **v1.4.1 rev2**（16 文件；提交 `6df687b`；dist 重建 16 文件 346,504 B sha256 `879bf1281a9f22283ec7999a85161863ee5f7febe185f92c7230d407761fa04d` + sidecar 95 B）：`vendor/TeamDetails.py` 三方合并（无冲突）同步 v4.0.19：STYLE_FARM `farm4c`「刷4C」+ `code_scenes`；`WorkshopTab.py` 筛选/列表/搜索/悬停 `_scenes_text` 改 `code_scenes`（老包按工坊索引显示场景）。
  - 测试：`tests/test_upstream_v4_0_19.py` 16 项 + `tests/test_upstream_v4_0_19_pause.py` 5 项（改编上游 `test_auto_combat_pause.py`：旧宿主 TaskExecutor 无 `paused_seconds` 下 5 项暂停恢复全过）→ 插件 13 模块 **205 项**；工坊 `test_workshop_coco_ww418.py` 更新 STYLES 五选一 + `code_scenes` 回退 → **38 项**；宿主 82 项不变。
- **文档**：插件仓 CHANGELOG/README/总账 §2.20/上游同步与宿主适配；OKWW-GB CHANGELOG/NOTICE/PACKAGE/README/release-notes（1500 字）/vs-upstream（增补 5：跟踪 449 / 插件 246 / coco 176）；内置副本与插件仓逐文件一致（176 / 16）。
- **回复（三方案完整版 + 图片诉求）**：完整讲清方块对决玩法与三种方案（官方原生 / ok-cube-duel / WuwaSquareUp-Assistant）、各自分工与推荐（官方主用 + cube 进阶备选 + Wuwa 不进包、规则事实对齐）；修复已用现有对话 UI 模板完成，若夜之城副本里还有别的界面形态（对话按钮不显示）可提供全屏原图。
- **验证**：宿主 82 + 插件 205（+21）+ 工坊 38（+1）= **325 项**全过；compileall / check_version / sync_framework --check / check_runtime_deps / version_rule doctest 过；五套 E2E 全 PASS（isolated_host 新内置插件加载含 kits/kit_switch 链路、switch_persist、updater_local、updater_window、upgrade 归档 v4.0.5.00→v4.0.7.00 ranged+full hard_diffs=0 soft_diffs=5）；`check_release_ready` 干净树 **40/40**；zip 实测：share 7908 / update 7899 条目、manifest 7844 / root_files 52、PluginTab/AboutTab 新表述、工坊/COCO 描述、coco 3.0.8 含 kits.py/kit_switch.py/2 模板/F 对话防护/旧宿主兼容层、工坊 1.4.1 含 code_scenes/STYLE_FARM、21 条补丁 files 哈希一致、sha 三方一致。
- **构建**（同号重建，dist 四文件）：share `OKWW-GB_v4.0.7.00_share.zip` **325,633,925 B** sha256 `098e43d79b28b74d21d401588c9d273c284af8dbb7f3d1cb3e410edfcb6730c7` + sidecar 95 B；update **325,631,196 B** sha256 `a8b86b9400c1515c64879cdc299bd276be30908ca38e8c1308690f721da5cc4d`；index **4,065 B**（notes 1499 字）。插件 dist：`ok_coco_battle-3.0.8.zip` 176 文件 1,130,007 B `03a99412…` + sidecar 93 B；`ok_team_workshop-1.4.1.zip` 16 文件 346,504 B `879bf128…` + sidecar 95 B。
- **提交**：`a505dac`（宿主内置副本同步 + 文档）；插件仓 `ok_coco_battle 054e170`、`ok-team-workshop-GB 6df687b`（本地，未推/未 tag/未发 Release）。
2027-01-02 22:00 v4.0.7.00 同号重建 rev4（维护者 21:56 五问：三方案怎么办；上文三条解释没看懂；群聊「过剧情按 F 自动攻击」截图提取关键信息并分析有没有 bug；插件页「打开独立页面」应给所有插件 + 工坊/COCO 缺插件描述；相关项目括号表述优化；待审核，未打 tag/未发布）：
- **插件页「打开独立页面」全插件可见**（`PluginTab.py` 修订 4，`patched_sha1 c9366720…`）：`hdr_open_btn.setVisible(True)`、`setEnabled(not busy and has_pages)`；点击优先跳插件任务页（`tasks_page_<ns>`），否则第一个自定义页（工坊 `CharacterCodeTab…`）；未加载/停用置灰。
- **工坊 / COCO 补插件描述**：`ok_coco_battle/manifest.json` 与 `ok-team-workshop-GB/ok_team_workshop/manifest.json` 增 `description`（插件页 `hdr_desc` 读取展示）；插件仓同步提交（coco：manifest + CHANGELOG rev5；工坊：manifest + CHANGELOG 1.4.1 补条 + 重建 dist `ok_team_workshop-1.4.1.zip` 16 文件 346,044 B sha256 `27a5eebd…` + sidecar 95 B）；内置副本同步。
- **关于页相关项目括号统一**（`AboutTab.py`，`patched_sha1 10355ddb…`）：ok-ww（官方原版）、ok_coco_battle / ok-team-workshop-GB（本项目插件）、coco-ww（插件上游）、coco-ww-char-code（工坊上游）、okwwgb-plugin-guide（插件开发指南）、ok-cube-duel / ok-cloud-pointer-lock / ok-darts（第三方插件）；`tools/tests/test_about_links.py` 增 `EXPECTED_NAMES` 断言（3 项不变）。
- **「过剧情按 F 自动攻击」分析（未改代码）**：群聊提取——秋の岚「GB 是不是没把 coco 的按 F 自动战斗删除，大世界按 F 总是自动攻击」「过剧情一按 F 就自动攻击」；百川「只限制副本/boss 有效？」；Moore_king 截图把自动战斗设置「按 F 开始战斗」关掉后对方回「ok 了」；随后确认是大世界被忽略、只有过剧情与副本触发。代码证据：`AutoCombatTask.should_start_combat_by_key` 先 `is_open_world_auto_combat()`（=`isinstance(self, AutoCombatTask) and not self.in_realm()`）为真就忽略；`in_realm()` = 有 `illusive_realm_exit` 图标 + 队伍 HUD 在 + 无 `world_earth_icon`。剧情副本（剧情任务秘境）与挑战副本 UI 同样是「有退出图标、无大世界图标」→ 被判为副本 → 按 F（推进剧情/对话）即开战；`按 F 开始战斗` 默认 `True`（coco 上游值）。结论：非 GB 引入的 bug（GB 只补了隐藏壳 `FStartCombatTask` 让旧队伍代码读到该设置，不改变开战逻辑），是 coco 上游场景分类过粗 + 默认开启的设计缺陷；群友关掉该开关即恢复。建议：插件侧加「对话/剧情 UI（`btn_dialog_close`/`btn_auto_play_dialog`/`btn_dialog_eye` 等）时忽略本次 F」的防护（待拍板；不改默认值）。
- **E2E 更新**：`e2e_isolated_host.py` 探针记录 cube/workshop/coco/darts 的 `desc`/`desc_visible`/`open_visible`/`open_enabled`，并逐一实点「打开独立页面」断言目标页（cube → `tasks_page_ok_cube_duel`、COCO → `tasks_page_ok_coco_battle`、darts → `tasks_page_ok_darts`、工坊 → `CharacterCodeTab…`）；实拍截图核对布局（立方 3 按钮、工坊描述 3 行）。
- **验证**：宿主 82 + 插件 184 + 工坊 37 = **303 项**全过；`compileall` / `check_version` / `sync_framework --check` / `check_runtime_deps` / `version_rule` doctest 过；五套 E2E 全 PASS；`check_release_ready` 干净树 40/40；zip 实测（共享/更新条目、manifest 7840/root 52、PluginTab 新全插件打开、AboutTab 新表述、工坊/COCO 描述、mo 872 条、工坊 zip 与仓 HEAD 一致、21 条补丁 files/working/zip 三方一致）。
- **回复口径（给维护者）**：三方案「就这样办」——官方原生 SquareUpTask 当主用（默认关，开一个即可）、ok-cube-duel 留作战斗内进阶备选（下一步把 WuwaSquareUp 的计分/规则纠错按事实重写进插件，待拍板）、WuwaSquareUp 不进包；三条旧解释用大白话重讲（按 F 设置与隐藏壳、插件页更新入口已删、Playwright 私有接口被上游重构删除）；相关项目括号已优化。
- **构建**（同号重建，dist 仍四文件）：share `OKWW-GB_v4.0.7.00_share.zip` **325,558,294 B** sha256 `3f0bd8887eed3308f8fe64e668de4df2c705c90884b5316432610d9a1094f6b9` + sidecar 95 B；update **325,555,565 B** sha256 `af7213a3766c2825f6ce29ea68e1f64bf7c2c7e3f139d6ab8d589df4fd41d654`；index **3,214 B**（notes 1160 字）；zip 条目 share 7904 / update 7895、manifest 7840 / root_files 52；工坊 dist `ok_team_workshop-1.4.1.zip` 16 文件 346,044 B sha256 `27a5eebd751a056a76578e12f14dba56dc2f491c5a5b82584f222a322e1135ca` + sidecar 95 B。
- **提交**：`37f0369`（代码/测试/文档）→ `bb442c3`（同步插件 CHANGELOG）→ 文档提交（本 DEVLOG 哈希/工作流程/历史复盘 §58/索引/记忆）；插件仓 `ok_coco_battle d54b562`、`ok-team-workshop-GB cabf9bb`（本地，未推/未 tag）。
2027-01-02 21:50 v4.0.7.00 同号重建 rev3（维护者 21:28 七问：侧边栏「运行」分原版运行/插件运行；栏目能否自由移动；按 F 开始战斗是不是有问题；「插件是不允许自动更新的啊」（质疑插件页更新入口）；私有鼠标接口为什么被删；插件页只需 列表 + 头部操作条，不需要功能详情页；待审核，未打 tag/未发布）：
- **侧边栏分组（rev3）**：`MainWindow.py` 原「运行」标题改「原版运行」（`self.app.tr('Original Run')`）、新增 `SECTION_PLUGIN_RUN="plugin_run"`（「插件运行」`self.app.tr('Plugin Run')`）；`imported_tabs._add` 把插件任务页/自定义页从 `"run"` 改投 `SECTION_PLUGIN_RUN`；`navigation.py` 的 `refresh_sections()` 空分组自动隐藏（apply_plugin_fold 收纳后也调用）。两文件新登记 host_patches（19→21 条，base 取官方 v4.0.7 zip LF 归一，files/ 副本 + sha）。
- **栏目自由移动（rev3，答「能不能」→ 直接做了）**：`navigation.py` 增 `section_keys/section_title/section_items/item_section/move_item/refresh_sections/reset_layout` 与右键菜单（上移/下移/移动到[分组]/重置侧边栏布局）+ 模块函数 `snapshot_nav_layout/load_nav_layout/save_nav_layout/apply_nav_layout`；`NavItem` 设 `CustomContextMenu`；`MainWindow` 接 `layout_changed` → `_save_nav_layout` 写 `configs/nav_layout.json`（用户数据，不进包），`__init__` 末尾 + `update_imported_tabs` 后 `_apply_saved_nav_layout` 回放；翻译走 `og.app.tr`，ok.po/ok.mo 追加 6 条（原版运行/插件运行/上移/下移/移动到/重置侧边栏布局，mo 872 条含 header）。新增 `tools/tests/test_nav_layout.py` 5 项。
- **插件页最终形态（按 21:28 图 8/9/10 要求）**：`PluginTab.py` 整文件再简写为该页将页面 = 左插件列表（搜索 + 行，底部 stretch）+ 右侧单卡片（标题/版本/来源/描述 + 操作条：停用插件/启用插件、从侧边栏收起/显示在侧边栏、打开独立页面（仅 `custom_tabs` 非空的插件——工坊、COCO；打开 `imported_tabs[ns]` 优先否则首个自定义页）、取消待生效（有 pending 时替代删除）、删除插件）+ 空状态卡；删除 TaskDetail/自定义页内嵌/展开全宽/合并 pill/`detail_stack`/`task_tabs`；`open_btn` 仅自定义页插件显示（与截图 9 云视角锁无此按钮一致）。同步删掉 `hdr_update_btn`/`check_updates`/`update_plugin`/`_schedule_update_checks`/`_automatic_check` 及全部 update 状态（**插件页不再有任何检查更新/更新入口**，回答「插件是不允许自动更新的啊」）。保留 ZIP/GitHub 安装、启用/停用、收纳、删除、pending 取消。
- **按 F 开始战斗核查（非 bug）**：截图 4 的「按 F 开始战斗=开 / F 之后等待=0.00 / 没锁到目标最多撑=10.00」是 coco 原版默认值（`AutoCombatTask.default_config`），与旧版兜底值相同只是巧合；隐藏兼容壳 `FStartCombatTask._auto_combat()` 经 `get_task_by_class(coco_src.task.AutoCombatTask.AutoCombatTask)` 命中子类 `coco_src.combat_tasks.AutoCombatTask`（isinstance 兜底），每次读 `f_start_enabled/f_start_delay` 实时属性。E2E 增探针实测：把自动战斗设置改 (关,0.5) → 壳返回 [False, 0.5]；(开,0.7) → [True, 0.7] 后恢复。未改代码。
- **为什么私有接口被删（答复）**：`Mouse._x/_y/_dispatch` 属 `pyproject` 标记的私有实现（下划线开头不承诺兼容），Playwright 1.65 重构内部鼠标状态/派发后移除；官方公开 API 只有 move/down/up/click/dblclick/wheel（运行时 1.65.2 实查）。ok-darts 已改用 `page.mouse.move()` 驱动自持虚拟光标。
- **测试**：宿主 82（+`test_nav_layout.py` 5）+ 插件 184 + 工坊 37 = **303 项**全过；`e2e_isolated_host.py` 探针/断言重写（sections run/plugin_run 归属与中文标题、无 task_detail/detail_stack/hdr_update_btn/task_tabs、中文按钮/占位、默认无收纳、打开独立页面→`tasks_page_ok_coco_battle`、列表 stretch+Fixed、手动收纳往返、move_item→game 落盘 `nav_layout.json` 后 reset 回默认、fkey_shell 实时读取）；五套 E2E 全 PASS；`check_release_ready` 40/40；zip 实测（share 7904/update 7895、manifest 7840/root 52、PluginTab/navigation/MainWindow/imported_tabs 新内容、mo 872 条、notes 1122 字、21 条补丁 files/working/zip 三方哈希全等）。
- **构建**（同号覆盖）：share `OKWW-GB_v4.0.7.00_share.zip` **325,556,965 B** sha256 `76fe6c9f09172dc67e9499a4121da4fd986280f71d57606a59b293cdfe212960` + sidecar 95 B；update **325,554,236 B** sha256 `1a02a211607fad3a5d00a43477d270f194378a3ceb905f517be502cef53242fd`；index **3,100 B**。
- **提交**：`23062b6`（代码+测试+in-zip 文档）→ 文档/记忆提交并推 master（未打 tag/未发 Release）；工坊仓 `f84ce1f` 本地未推。
2027-01-02 21:15 v4.0.7.00 同号重建 rev2（维护者 20:53 四问：所有插件都不允许自动更新；ok-darts 那句改动解释没懂；插件页改造不满意；ok-cube-duel 动了吗；三方案段依旧没懂；待审核，未打 tag/未发布）：
- **所有插件不允许自动更新 → 工坊 v1.4.1（`ok-team-workshop-GB` 提交 `f84ce1f`，本地仓，未推/未 tag/未发 Release）**：删除残留 `ok_team_workshop/WorkshopExtras.py`（305 行自更新器；v1.2.2 起 `attach()` 已空操作、界面无按钮，但文件与挂载 hook 一直在包内）与 `WorkshopTab.py` 尾部 `# >>> ok-workshop extras` 挂载块（`_install_workshop_extras`）；包 16 文件；`manifest.json` 1.4.0→1.4.1；CHANGELOG/NOTICE/README/`docs/对上游coco-ww的改动总账.md` 同步；新增 `tests/test_no_self_update.py` 4 项（工坊 33→**37 项**）；内置副本同步（`working/ok_import/ok_team_workshop`，git 跟踪 17→16）；dist `ok_team_workshop-1.4.1.zip` 16 文件 345,685 B sha256 `b15ab6a3…` + sidecar 95 B。核查其余 4 个内置插件（coco 3.0.7 / cube-duel 1.2.5 / cloud-pointer-lock 1.0.0 / darts 1.0.3）均无自更新代码；宿主插件页的「检查更新/更新到新版」只对 GitHub 来源手动触发（自动那一步只提示不安装）。
- **插件页修订（`PluginTab.py` patched_sha1 `8b115e08…`→`4bc9c7b0…`；维护者 20:53 截图反馈「不是很满意」）**：① **默认不收纳**——上一版默认把纯任务插件收进插件页等于替全用户改了默认行为，改回所有插件保留侧边栏（截图 3 三个插件页还在侧栏 = 用户点了 4 次固定回来，配置 `configs/plugin_nav.json` 4 条 pinned @20:43）；收纳改为手动「从侧边栏收起 / 显示在侧边栏」；② **修左列插件行被拉高**——`_rebuild_rows` 清空后补回底部 stretch + `PluginRow` 垂直 `Fixed`；③ **中文文案补全**——PluginTab 全部文案改走 `og.app.tr`，`ok.po`/`ok.mo` 新增 55 条 zh_CN 译文（mo 814→**866** 条含 header，gettext 回读 PASS；`host_patches/files/` 同步、`patched_sha1` po `016813ac…` / mo `4ec0fe45…`）；按钮改「停用插件/启用插件」「从侧边栏收起/显示在侧边栏」「打开独立页面」「搜索插件…」；④ **任务+自定义页合并一个 pill 条**（任务在前、自定义页在后）：COCO 3 任务 + 首页/详细面板/结束挑战/跑轴记录 4 页在插件页里直接切换（内嵌显示、展开全宽、独立页面；「打开独立页面」仅选中自定义页时显示）。
- **ok-cube-duel**：本轮一字节未改（本地仓 HEAD `49b8882` 干净，内置副本与仓一致；git 历史最后一次动它在 v4.0.2.02 带入 v1.2.5）。
- **解释项（回复维护者）**：ok-darts 改动的大白话（旧内核私有鼠标接口被新版删掉 → 换成公开的鼠标移动接口，玩法逻辑不变，只做了源码级+假鼠标单测，实机待验）；三方案大白话（官方原生 SquareUpTask = 全流程一条龙主用；ok-cube-duel = 只管战斗内更细的备选、与官方二选一；WuwaSquareUp = 独立桌面程序不进包；三者不能合一，只能把共用的计分/规则事实校对一致）。
- **验证**：宿主 77 + 插件 184 + 工坊 37 = **298 项**全过；`compileall` / `check_version` / `sync_framework --check` / `check_runtime_deps` / version_rule doctest 过；`test_plugin_fold.py` 默认策略改全 pinned；`e2e_isolated_host.py` 断言改「默认无收纳 / 中文文案 / COCO 7 pill 切换 / 列表 stretch+Fixed / 手动收纳往返 / 文件存 pinned」；五套 E2E 全 PASS；`check_release_ready` 干净树 **40/40**；zip 实测：share 7904 / update 7895 条目、manifest 7840 / root_files 52、工坊 zip 内 14 文件无 WorkshopExtras 且与仓 HEAD 逐字节一致、mo 866 条回读、PluginTab/CHANGELOG/NOTICE 新内容在位、notes 1005 字含 1.4.1、sidecar 95 B、sha 三方一致。
- **构建**（同号覆盖，dist 仍四文件）：share `OKWW-GB_v4.0.7.00_share.zip` **325,557,432 B** sha256 `07160170b217f9f95fefb983752df24bdc716e7ac911020ccde6c0ea8d26af26` + sidecar 95 B；update **325,554,703 B** sha256 `4435250f34f2abc05ced8a03da975c21d94d1f4040ab936469e90cefb6fdaaa6`；index **2,774 B**。
- **提交**：`40d10d6`（代码+测试+in-zip 文档）→ `7cbe09c`（文档/记忆）；已推 master（`60a9b57`，CI checks #223 success）；未打 tag/未发 Release；工坊仓 `f84ce1f`（本地，未推）。
2027-01-02 20:30 v4.0.7.00 同号重建（维护者 20:10：上游 Mac 与 OKWW-GB 无关；清理候选可以清理；ok-darts 与 ok-plugin-workshop 借鉴两点「可以行动起来」并解释；另问三种方块对决方案如何抉择/能否合一；待审核，未推送/未打 tag/未发布）：
- **清理（维护者「可以清理」）**：5 个升级备份目录 `OKWW-GB_backup_20270102_{185849,190028,190050,190327,190428}_v4.0.5.00` + `归档/OKWW-GB_v4.0.2.03_本地旧构建` 共 6 项经 `SHFileOperationW` 送回收站（逐项 rc=0 aborted=0 复核不存在）；归档保留 v3.8.31 特殊包 / v3.8.37.03 旧加密包 / v4.0.3.00 / v4.0.5.00。另清掉上轮超时遗留 `%TEMP%/okww_e2e_upd_th5t_x22`。
- **ok-darts 本地仓（`工作区/ok-darts`，无远端）**：基线 `b7baba2` = 上游 v1.0.3 原样；适配 `69a8521`：`input_driver.py` 去掉已移除的 Playwright 私有接口（`mouse._x/_y/_dispatch`），驱动自持 `_cdp_x/_cdp_y` + `page.mouse.move()`，`recenter_cdp_cursor` 只复位驱动字段；补上游 `main` 的 MIT `LICENSE`；新增 `README.md` 适配说明。仅静态+假 Mouse 单测验证（实机待验）。
- **内置进 OKWW-GB**：`ok_import/ok_darts/` 8 文件（与本地仓 HEAD 逐文件一致；打包时 README 被 SKIP_NAMES 规则排除，随包 7 文件）；TriggerTask 默认关（`DartsBattleTask`）；`AboutTab._other_projects` 加 `ok-darts（上游）`（`files/` 同步、`patched_sha1 7e50b748…`）；E2E `imported_plugins` 增 `ok_darts` + 默认关断言；新增 `tools/tests/test_ok_darts_adapter.py` 6 项（manifest/LICENSE、TriggerTask、仓库一致、无私有 API、假 Mouse 走 `_move_cdp_relative` 事件序、geometry 收尾/落点）。
- **plugin-workshop 借鉴（不内置它）**：`PluginTab.py` 重写（`patched_sha1 8b115e08…`）——左右两栏（左搜索+插件行、右头部操作+`TaskDetail`/内嵌自定义页/占位）、多任务页签、启用/停用、检查更新/更新到新版/取消待生效、删除、加载错误提示；自定义页内嵌（宿主 `stack` 临时移除 + 可逆适配/还原、`展开全宽` 隐藏左栏与顶栏、`独立页面` 跳转、点侧栏该页自动归还）；**侧边栏收纳**：只带任务页的插件默认 folded（现为 ok_cube_duel / ok_cloud_pointer_lock / ok_darts），带自定义页默认 pinned（coco / 工坊）；每插件固定/收纳存 `configs/plugin_nav.json`（用户数据不进包）；`apply_plugin_fold` 隐藏/恢复 `NavItem`、当前页被收走时切回插件页、反射 `ImportedTabs.refresh` 重应用。新增 `tools/tests/test_plugin_fold.py` 3 项；E2E isolated_host 增插件页 UI/收纳断言（含可选 `OKWW_E2E_SHOTS` 截图钩子，已实测截图检查布局）。
- **Mac 口径**：CHANGELOG/README/`release-notes/v4.0.7.00.md` 去掉「Mac 实验入口源码」表述；内部文档注明属上游自身内容、与 OKWW-GB 无关（上游文件随 zip 原样保留、Windows 不启用）。
- **三方案抉择（详见 工作流程 §54/§55 与回复）**：推荐官方 SquareUpTask 作全流程主方案（默认关、双语、随官方维护）；ok-cube-duel 作战斗内进阶备选（规则/计分纠错 A 类 + 视觉校验 B 类可按许可口径并入 → 待拍板）；WuwaSquareUp-Assistant 不进包（AGPL、独立桌面、只云鸣潮简中、48MB .NET 推演），只作规则修正来源。三者不能合成一个可运行体（同一场战斗只能一个控制器；改官方任务每版同步冲突且缺双语/体积大），现实上限是「官方主用 + 插件进阶备选 + 共享规则事实」。
- **文档**：CHANGELOG v4.0.7.00 增补；README 当前摘要；`release-notes/v4.0.7.00.md`（975 字，公开措辞零内部词）；NOTICE（加 ok-darts 行/组成/内置列表/PluginTab 说明/日期至 2027-01-02）；PACKAGE；本 DEVLOG；vs-upstream（计数 446/243、行 5/表行/增补条）；工作流程状态块/§2.1/§13c/§14/附录 §55；历史复盘 §55；日记忆。
- **验证**：宿主 77（+9）+ 插件 184 + 工坊 33 = **294 项**全过；compileall / check_version / sync_framework --check / check_runtime_deps / version_rule doctest 过；五套 E2E 全 PASS（isolated_host 含新增插件页/收纳断言、switch_persist、updater_local、updater_window、upgrade `归档 v4.0.5.00→v4.0.7.00` ranged+full `hard_diffs=0 soft_diffs=5`）；`check_release_ready` 干净树 40/40；zip 实测（share 7905 / update 7896 条目、manifest 7841 / root_files 52、ok_darts 7 文件与仓 HEAD 逐字节一致、PluginTab/AboutTab/CHANGELOG/NOTICE 含新内容、索引 notes 974 字无 Mac、sidecar 95 B、sha 三方一致）。
- **构建**：share `OKWW-GB_v4.0.7.00_share.zip` **325,558,113 B** sha256 `36fb84d770af70fb8ca8345d5831207ae8c43b77b54ceb2e39e85074321f876f` + sidecar 95 B；update **325,555,384 B** `bc4629535b12c8060fbf1b5a84d67da9ae333a09b81ac6c9e8279718c48d84ff`；index **2,701 B**；旧 v4.0.7.00 构建被同号覆盖（未留归档）。
- **提交**：`9f4022b`（代码+测试）→ `e6096cd`（用户文档）→ `2ec862f`（外部文档 vs-upstream/DEVLOG）；已推 master（`2ec862f`，CI checks #220 success）；未打 tag/未发 Release。
2027-01-02 03:15 OKWW-GB v4.0.5.00 发布轮（维护者 03:09「okwwgb 攒够了可以发布了，我审核已经通过了」；正式发 GitHub Release + CNB/AtomGit 镜像）：
- **发布**：tag `v4.0.5.00` → `7d13d1e`（构建包与 HEAD 树一致，7d13d1e 仅多 docs/DEVLOG.md 不在包内）；`tools/publish_release.py --tag v4.0.5.00 --zip dist/OKWW-GB_v4.0.5.00_share.zip --yes` 成功 → https://github.com/Moore-king/OKWW-GB/releases/tag/v4.0.5.00
  四资产：share **325,431,121 B** sha256 `48dae9224096f3ff639e9e954af59644f8c94cf390965901e8adbe76c2dec538`；update **325,428,391 B** `37102e8002ed10ee1abe20d7f949b6d23a352a58f4b124dbd447ad882214c10f`；sidecar 95 B `4fb691db…`；index **5,330 B** `843c520ab8deb899eb009a27e119f484e8f1cd732e04f8eb397c7a29adaee243`；正文=release-notes（3001 字符含 tips）无内部词。
- **镜像**：`tools/sync_mirrors.py` 全 `[OK]`——CNB / AtomGit 推 master 与 tag `v4.0.5.00`、两镜像 stable Release 四资产上传（152.7s）。
- **三源独立复核**（不依赖脚本自报，全 PASS）：GitHub latest=`v4.0.5.00`、四资产 size+digest 与本地相等、master/tag=`7d13d1e`；CNB stable 四资产 size+`hash_value` sha256 全对、index/sidecar 下载逐字节等于本地、master/tag refs=`7d13d1e`；AtomGit stable 四资产 size 全对、四文件全量流式 sha256 与本地相等（share 15.9s / update 13.9s）、master/tag refs=`7d13d1e`。
- **docs**：`docs/OKWWGB-vs-upstream.md` 标已发布；本 DEVLOG；工作流程/历史复盘 §51/改动总账索引/记忆同步；文档提交推 master。
- **状态**：v4.0.5.00 已发布（GitHub+CNB+AtomGit）；清理候选未动（等维护者确认）；四仓干净。

2027-01-02 19:18 同步官方 ok-ww v4.0.7（含 v4.0.6）→ v4.0.7.00（维护者 18:42 给出 ok-ww-win32-China-full-v4.0.7.zip 与 Release 截图要求 okwwgb 同步；另要求分析上游新「方块对决·命运博弈」与内置 ok-cube-duel 谁更好；待审核，未推送/未打 tag/未发布）：
- **同步**：`upgrade_from_zip.py --apply`（先补工具保护）：预览 新增 13 / 变更 54 / 删除 469（非源码，均 `__pycache__` 等；`assets/images` 51 张在加保护后保住未删）。新增上游文件：`src/task/SquareUpTask.py`、`src/task/square_up/` 10 文件（含 digits.png）、`src/gui/MacForegroundTab.py`、`src/macos_gui.py`。
- **6 条 host_patches 人工三方合并**（以官方 v4.0.5 正式 zip 为基线，取自 GitHub release 对应文件/`stealth/restore`；`ok` 内文件 base=ok-script v3.0.39 tag 同名文件，sha 校验与 manifest base_sha1 全等）：`config.py`（版本 `v4.0.7.00` + `SquareUpTask` 注册；`cc7472bd…`）、`ok/core/start_controller.py`（`e76c616e…`）、`ok/ui/qt/tasks/tasks_page.py`（`28640467…`）、`src/task/FarmEchoTask.py`（保留特异梦魇按名选 + 并入上游 `_open_portrait_tab`；`a06bb867…`）、`i18n/zh_CN/LC_MESSAGES/ok.po`（并入 SquareUp 等新文案 + 保留 GB 15 条；`2b285ef3…`）/ `ok.mo`（自写 GNU mo 编译器重编 814 条含 header，gettext 回读 PASS；`c1eed6d0…`）。其余 13 条自动重打；manifest 19 条校验一致、files/ 副本同步；GB 自有行存活核对 config 222 / start_controller 23 / tasks_page 14 / FarmEchoTask 135 / po 30，仅版本行换新（0 丢失）。`stealth/restore/data/apps/ok-ww/working/config.py` 按官方 v4.0.7 重建（另 13 文件未变）。
- **工具**：`tools/upgrade_from_zip.py` `PROTECTED_SUBPATHS` 增 `assets/images/`（`bb2f4fb`）——首次 apply 时发现 51 张特性图会被「官方没有就删」清掉（上游 zip 无此目录），加保护后复跑通过；`assets/char_heads/` 121、`assets/images/` 51 完好。
- **文档/版本**：CHANGELOG 新增 v4.0.7.00 小节 + 当前版本；README 基于 v4.0.7/当前版本块/示例目录；NOTICE 基线 v4.0.7；PACKAGE；`docs/OKWWGB-vs-upstream.md` 头部 + v4.0.7.00 条目；新增 `docs/release-notes/v4.0.7.00.md`（655 字）；E2E 默认包名/版本改 v4.0.7.00；旧 v4.0.5.00 三件包移入 `归档/OKWW-GB_v4.0.5.00_本地旧构建/`。
- **分析（上游 SquareUp vs ok-cube-duel v1.2.5，详历史复盘 §53）**：官方原生胜在端到端（走到 NPC 开页→自动配装→难度/押注/困难→对决→曼弗雷德六徽记链、教学引导、简中/英文、官方维护）；ok-cube-duel 胜在战斗内识别/策略深度（0–9 专用字库、29 类 3D 骰子 NN、310KB 图标库、2 帧防抖/剩余池减法/高亮闭环、预计算 Bellman DP 表 + `face_probs` 精确枚举 + 3 风格 + 42 场地/47 收藏品、诊断快照）。结论：整体官方更完善，插件作进阶备选；两者均默认关、**必须二选一**。未改包内容/默认，等维护者决定。
- **验证**：宿主 68 + 插件 184 + 工坊 33 = 285 项全过；compileall / check_version / sync_framework --check / check_runtime_deps / version_rule doctest 过；五套 E2E 全 PASS（isolated_host 报告含 `src.task.SquareUpTask.SquareUpTask`；switch_persist；updater_window；updater_local 首次 191s 超时（runner_rc=0 无 marker/log）判瞬时，`--keep` 重跑 13.5s PASS 并清临时目录；upgrade `归档 v4.0.5.00→v4.0.7.00` ranged+full `hard_diffs=0 soft_diffs=5`）；`check_release_ready` 干净树 40/40；zip 实测（share 7898 / update 7889 条目；SquareUp 11 文件、assets/images 51、config version v4.0.7.00/SquareUpTask、mo 含「方块对决·命运博弈」、CHANGELOG 当前版本、manifest 7834 / root_files 52、四插件在包、索引 notes 655 字、sidecar 95 B）。
- **构建**：share `OKWW-GB_v4.0.7.00_share.zip` **325,528,048 B** sha256 `63f9bf65e5371c5fb39c72673ca1d5076e483b15b7964510cb377c3e0706f175` + sidecar 95 B；update **325,525,319 B** `44f957af164648bd1136f7e5bbf03522314790768f7cfe8e931a21fce7d26a06`；index **1,832 B** `487e29ce12cbdbdea1dcee4cdc4d59b730bb7ae761ad4717fb3fa36d83e67271`；dist 只留 v4.0.7.00 四文件。
- **提交**：`bb2f4fb`（工具保护）+ `600c653`（同步 + 文档）+ 本 DEVLOG/工作流程/历史复盘文档提交（见后续）；未推送/未打 tag/未发布。
- **清理候选（未动）**：5 个升级自动备份目录 `OKWW-GB_backup_20270102_185849_v4.0.5.00`/`_190028_`/`_190050_`/`_190327_`/`_190428_`；`归档/OKWW-GB_v4.0.2.03_本地旧构建/`（归档现 3 个旧构建，`.03` 超期）。

2027-01-02 03:05 审核通过发布轮（维护者 02:54「整理下开发者工作流程，审核通过」；两插件发 GitHub Release；OKWW-GB 按攒版政策只推 master，不 tag / 不发 Release / 不动镜像）：
- **插件发布**：
  - `ok_coco_battle` v3.0.7：发布状态文档 `dbfb122`（CHANGELOG 加发布状态、总账头部标已发布）→ 推 main；轻量 tag `v3.0.7` → `dbfb122`；GitHub Release「ok_coco_battle v3.0.7」（正文累计自 v3.0.5：矩阵算力支援 / 定位 / 实拍卡面 / 配队表整行拖动 / 开打前询问 / 读怪缓存 / 4C 头像图鉴·云重启·名字过滤 / 开跑切前台 / F 键设置）；资产 `ok_coco_battle-3.0.7.zip` 172 文件 1,054,555 B sha256 `4649a3110d61957b3fcd43fa4fee67c7ebd83eb2f3d69a43ba99752bae27cd60` + sidecar 93 B；API latest=v3.0.7，两资产 size+digest 与本地相等。
  - `ok-team-workshop-GB` v1.4.0：发布状态文档 `225c5be` → 推 main；tag `v1.4.0` → `225c5be`；GitHub Release「队伍工坊 v1.4.0」（正文累计自 v1.3.1）；资产 `ok_team_workshop-1.4.0.zip` 17 文件 350,077 B sha256 `1d555c50599c0acd47ddbaaa69f4f51fa8b289d55c690d2e36275e87cceba95d` + sidecar 99 B；API latest=v1.4.0，size+digest 相等；发布后修正正文安装路径笔误。
- **OKWW-GB**：内置副本同步插件发布状态文档（coco CHANGELOG/总账、工坊 CHANGELOG）+ CHANGELOG 加审核通过行 + `docs/OKWWGB-vs-upstream.md` 标已审核并推 master → `5563883`；发布轮重建双包 → 文档提交（本 DEVLOG + 工作流程/历史复盘）并推 master。
- **开发者工作流程整理**：状态块改审核通过/发布结果 + 清理候选（含插件超 3 版旧包）+ 快速定位；§〇/§5/§8/§12/§15 统一为五套 E2E + 285 项口径；§2/§2.1 数字对齐（18 上游改动 / 自有 436 / 清单 7821 / 内置 235 等）；§10 修复被分仓政策文字打断的表格行；§13/§13b 标 v1.4.0 / v3.0.7 已发布 + 发布记录；§14 补 check_runtime_deps / version_rule doctest / 插件发版步骤；附录补 §49.1–§50。
- **验证（最终包）**：宿主 68 + 插件 184 + 工坊 33 = 285 项全过；compileall / check_version / sync_framework --check / check_runtime_deps / version_rule doctest 过；五套 E2E 全 PASS（upgrade ranged+full hard_diffs=0 soft_diffs=5）；check_release_ready 干净树 40/40；zip 实测（AboutTab sha==工作树、CHANGELOG 审核通过行、两插件 CHANGELOG 发布状态、manifest 7821 / root_files 52、notes 1999、sidecar 95 B）。
- **构建（发布轮重建）**：share `OKWW-GB_v4.0.5.00_share.zip` **325,431,121 B** sha256 `48dae9224096f3ff639e9e954af59644f8c94cf390965901e8adbe76c2dec538` + sidecar 95 B；update **325,428,391 B** `37102e8002ed10ee1abe20d7f949b6d23a352a58f4b124dbd447ad882214c10f`；index **5,330 B** `843c520ab8deb899eb009a27e119f484e8f1cd732e04f8eb397c7a29adaee243`；条目 share 7885 / update 7876。
- **状态**：两插件已发 Release；OKWW-GB 源码推 master（未 tag / 未发 Release / 未动镜像）；四仓干净；清理候选未动。

2027-01-02 02:50 关于页「相关项目」新增 coco-ww / coco-ww-char-code 两上游（rev8；维护者 02:35 截图要求；同号重建，待审核，未推送/未打 tag/未发 Release）：
- **维护者要求**：关于页「相关项目」增加 https://github.com/wk321425/coco-ww 与 https://github.com/wk321425/coco-ww-char-code。
- **改动**：`working/ok/ui/qt/about/AboutTab.py` 的 `_other_projects` 在 `ok_coco_battle` 之后新增 `coco-ww（上游）` 与 `coco-ww-char-code（上游）` 两条（顺序：ok-script / 应用模板 / ok-ww（原版）/ ok_coco_battle / coco-ww（上游）/ coco-ww-char-code（上游）/ ok-team-workshop-GB / okwwgb-plugin-guide / ok-cube-duel（上游）/ ok-cloud-pointer-lock（上游），共 10 项）；`tools/host_patches/files/ok/ui/qt/about/AboutTab.py` 副本同步、manifest `patched_sha1` 重算为 LF 口径 `fd3e8a60342688ccd007d0b06549004c00d81141` 并追加 note；`tools/tests/test_about_links.py` 的 `EXPECTED_URLS` 同步（仍 3 项，断言 10 项顺序）。
- **顺带修**：`docs/release-notes/v4.0.5.00.md` 全文由 2153 压缩到 **1999 字符**（≤2000），让更新索引 notes 完整显示到「版本确认」（此前新增条目被截断在半句「与 co」）。
- **验证**：`test_about_links` 3 项过；宿主 68 + 插件 184 + 工坊 33 = **285 项**全过；`compileall` / `check_version` / `sync_framework --check` / `check_runtime_deps` 过；**五套 E2E** 全 PASS（isolated_host / switch_persist / updater_local / updater_window / upgrade 归档 v4.0.3.00→v4.0.5.00 ranged+full `hard_diffs=0 soft_diffs=5`）；zip 实测（share+update：`AboutTab.py` sha==工作树 且含两 URL 与「（上游）」标签、CHANGELOG rev8、index notes 1999 含 char-code URL、sidecar 95 B）；`check_release_ready` 干净树 **40/40**。
- **构建（02:50 同号重建）**：share `OKWW-GB_v4.0.5.00_share.zip` **325,430,738 B** sha256 `1f60229dce8dc2719b2dea3ae709745920e7bca73724a0841b2f21cedba183e8` + sidecar 95 B；update **325,428,008 B** `d892d06bd5329ea90ac933dc61ba95b448185936b0c20cebf2a66231ca88c47c`；index **5,330 B** `352cdd65741cdbb30b9ea86346bc5661abc74ab7ae2795a294cbdfda9c653bb2`；zip 条目 share 7885 / update 7876。
- **提交**：`275d31e`（AboutTab + host_patches 副本/manifest + 测试），`09b9b4c`（CHANGELOG + 发行说明）、`2c2cf22`（本 DEVLOG）。

2027-01-02 02:30 软件内更新交互重做（rev7；维护者 02:05 认可「点更新→退出主程序→独立进度窗口→完成后自动打开」方案并问 `_update.zip` 是否增量；待审核，未推送/未打 tag/未发 Release）：
- **维护者口径**：方案认可（截图回复「方案我认可了」「既然你 E2E 能测自动更新那就行」）；确认 `OKWW-GB_v<版本>_update.zip` 不是增量包（是给更新器的完整包），软件内「增量」= 用 HTTP Range 从该整包只取变化文件，索引 `deltas: []` 才是没有预生成增量包。
- **新增独立更新窗口**：`working/stealthfw/updater_core.py`（无界面核心：快照 `working/pyappify` 到 `.update/lib/pyappify`；规划 ranged→full；带取消/进度的自定义整包下载与 ranged `progress(fetched,total)`；调 `.update/package_apply.py` 并轮询 `.update/apply-progress.json`；成功后 `launch_installed_app` 走官方 `OKWW-GB 启动.cmd` 并带 `PYAPPIFY_RESTART_DIR/APP_VERSION/STARTING/UPDATE_NOTE`，测试可用 `OKWW_GB_UPDATER_LAUNCH_JSON` 替身；急修用 `get_version_list` 选最新；单实例互斥锁；诊断文件 `.update/updater-{status,result}.json`、`updater-events.jsonl`、`updater.log`）。
- **Tk 窗口** `updater_gui.py`：深/浅色跟随系统、DPI 感知、阶段清单（准备/下载/校验/安装/启动）+ 总体进度条+百分比、下载已下/总量/速度/剩余/来源、替换 n/m、失败红条与重试/查看日志目录/启动当前版本、成功自动关窗；下载可取消，应用/校验阶段禁关（窗口关闭拦截）；`--emergency` 供一键更新器用，`--headless` 供 E2E；`.update` 快照与脚本复制隔离（更新替换 `python/` 时不依赖主程序）。
- **补丁**：`adapters.patch_update_flow` 接管 `UpdateCard.update_to_selected_version`（确认框→防重复→`prepare_update`→300ms 后 `communicate.quit`；源码运行仍三处全断）；`package_apply.py`（host_patches）加可选 progress 回调/job `progress_file`（stopping→apply done·total→verify→rollback→done/failed + result/rolled_back）、`no_close_delay`；`package_range.py`（host_patches）`build_incremental` 加 `progress(fetched,total)`（算 pending 定 total）；`shadow._launcher_env` 在 `PYAPPIFY_RESTART_DIR==app 目录`（layout app_dir 是 working，比较其父目录，初版写成 working 已修）时保留四个重启变量；根 `OKWW-GB一键更新.cmd` 改先 `start pythonw -I updater_gui.py --emergency`，缺文件或 `OKWW_GB_UPDATER_CONSOLE=1` 退回旧控制台。
- **过程中修的问题**：E2E 驱动 `json.dump(Path)` 序列化失败（改 str）；E2E 启动器替身落盘在 updater 退出后才完成（加 5s 等待）；启动器环境变量路径误比 working（改 app 目录）；GUI 预览截图发现应用/校验阶段「取消更新」仍显示（在 `_on_event` 里按阶段隐藏）与窗口 660 宽请求 670 裁剪（改 700×500、详情 3 行 600 换行/错误详情截断 260 字）；`package_apply` 被信号/异常打断无 result 时改提示「更新程序异常退出」；成功/失败结果 label 修正。
- **测试**：新增 `tools/tests/e2e_updater_window.py`（解压当前 share→改旧版 v4.0.1.03+改 BossBook/清单/app.json→本地 HTTP 支持 Range→真实 `prepare_update` + `pythonw -I updater_gui.py --headless`→launcher 替身；三场景：正常更新/stages 6 个/overall 单调/文件+用户数据+日志+清理；更新源不可达失败（error detail、文件不动）；急修 `--emergency` 走 get_version_list 成功）；`test_stealthfw.py` 29→32（launcher env 条件、launch_installed_app override 环境传递、prepare_updater_files/build_request/锁）；Tk 窗口离屏截图自检 running/error 两态（700×500 无裁剪）。宿主 65→68 全过。
- **验证**：宿主 68 + 插件 184 + 工坊 33 = 285 全过；`compileall`/`check_version`/`sync_framework --check`/`check_runtime_deps` 过；五套 E2E 全 PASS（updater_window 正常/失败/急修；updater_local；upgrade 归档 v4.0.3.00→v4.0.5.00 ranged+full `hard_diffs=0 soft_diffs=5`；isolated_host；switch_persist）；zip 实测（share/update：updater_core/gui、adapters、shadow、package_apply/range、root cmd、首次使用/NOTICE/CHANGELOG sha==工作树；manifest 7821、root_files 52；index notes 含更新窗口且无内部词；sidecar 95 B）。
- **构建（02:30 同号重建）**：share `OKWW-GB_v4.0.5.00_share.zip` **325,430,521 B** sha256 `f241e793602c9c2e91680c35bf1026b092e98ba600f6fe8cab5336e8d304b046` + sidecar 95 B（`97d89965…`）；update **325,427,791 B** `dddf93167c69bca996e7fcecb9202c30bba928d657b266ea54c9a1f021b79968`；index **5,528 B** `cbd92b120a5269ce7bd3c40bc5a40b9d68d0a0a45172ce6e99e3f7718a66968b`；zip 条目 share 7885 / update 7876。
- **文档**：README/首次使用/CHANGELOG/release-notes/vs-upstream/NOTICE/工作流程 §3 与 §14 同步；历史复盘 §49.7；当日记忆。
- **状态**：待审核；未推送/未打 tag/未发 Release；实机待验（新窗口完整走一遍、失败回滚显示、一键更新器窗口）。

2027-01-02 01:55 文档整理轮：工坊补 coco-ww 改动总账、三账索引、流程/日志整理；包内 NOTICE 同步后同号重建（无代码改动；待审核，未推送/未打 tag/未发 Release）：
- **回应维护者**：① 工坊「角色特性参考图」= 工坊页角色框旁 52px 小图（无参考图退 `_get_char_head_image` 头像），纯界面还原上游 `CharacterCodeTab`，不影响战斗；② 升级一致性：`e2e_upgrade_old_release.py` 本包重测 ranged+full 均 `hard_diffs=0 soft_diffs=5`——除 5 个用户数据/状态/更新器文件（`app.json`、`working/configs/Basic Options.json`、`working/stealth.json`、`.update/package_apply.py`、`.update/update.log`）外，程序文件与全新 share 包逐字节一致。
- **三份改动总账 + 索引**：新建根 `改动总账索引.md`（三账入口 + 当前版本 + 升级一致性口径）；新建 `ok-team-workshop-GB/docs/对上游coco-ww的改动总账.md`（文件映射、插件新增文件、`WorkshopTab` 相对 `CharacterCodeTab` 插件化/多源/预检/对齐项/固定差异、vendor 逐文件差异：TeamDetails 557→591 内联常量、CustomCharLoader 1229→1231 MacroKit 路径、builtin_code_history 126→134 超集、TeamVariants/MacroKit/team_details_i18n 逐字、资源依赖、33 项测试；工坊提交 `1ea582a`）；`ok_coco_battle/docs/适配改动总账.md` 补 §2.18（rev2/rev3 页签 UI 对齐）、§2.19（切前台镜像 + FStartCombatTask 兼容壳）、§1 manifest/tests 清单；`OKWW-GB/docs/OKWWGB-vs-upstream.md` 修正过期计数（261→313、头像 74→121 张、插件 225→235 文件、tools/tests 10→12 py、补 `assets/images` 51 张）。
- **来源说明**：工坊包内 `ok_team_workshop/NOTICE.md` 补 coco-ww v4.0.18 来源与 vendor 改动说明（此前只有旧 ok-oldking 来源）；工坊 README 加总账入口；CHANGELOG rev6 补文档条目；内置副本同步（主仓提交 `f54dc2d`）。
- **工作日志整理**：`开发者工作流程.md` 顶部当前状态块 16 行压缩为结构化摘要（版本/提交、本版内容、验证、产物、清理候选、遗留与不合并口径、指路 §49.6），"改动总账"改为三账+索引一行；§13/§13b 开头加各自总账指引；`OKWW-GB/docs/DEVLOG.md` 顶部加版本索引表；历史复盘增 §49.6。
- **验证**：只动文档 + 包内 NOTICE/CHANGELOG；四套 E2E 重跑全 PASS（isolated_host / switch_persist / updater_local / upgrade 归档 v4.0.3.00→v4.0.5.00 ranged+full `hard_diffs=0 soft_diffs=5`）；zip 内工坊 NOTICE/CHANGELOG sha==工作树；`check_release_ready` 干净树 40/40（文档提交后复跑）。
- **构建（同号重建）**：share `OKWW-GB_v4.0.5.00_share.zip` **325,389,141 B** sha256 `5dce030a3d8ac52d137e0320b56a22647db59b04d59d9f2e933ec0ff20b4b945` + sidecar 95 B；update **325,386,411 B** `adfadbe989ceb90b216917d985243366b85144ad4848776e67a0d616a9898079`；index **5,114 B** `7356139c323b6a55a6af803535225ed7c5417ca0bf961fac5ea2a7a9bb5a8c1e`；zip 条目 share 7881 / update 7872。

2027-01-02 01:36 插件 v3.0.7 rev4 / 工坊 v1.4.0 rev6 / v4.0.5.00 同号重建（维护者 01:16「没看懂」→ 01:20「这三项开动吧，看看还有啥原版 cocoww 没合并进插件里的」；待审核，未推送/未打 tag/未发 Release）：
- **日志导出核对**（回答维护者）：宿主 `ok/ui/qt/shell/diagnostics.py` `export_logs`（日志页与连接弹窗的「导出日志」）打包 `working/logs` 整目录（rglob，最近 24h、≤20MB、大日志留尾）；插件跑在宿主进程、用同一 logger 写同一 `logs/`（`ok-script.log` 等）→ **能导出插件日志**（仅最近 24h 内文件）。抽卡记录、coco 精细版 `log_export.py` 按维护者口径不合并（宿主导出已覆盖）。
- **剩余未合并复查**：预检 198/145 = clean 108 / adapted 23 / 已知不镜像 67 / upstream-new 0 / mirror-only 0；22 个 adapted 逐文件 diff（CombatCheck 锁定键等待 0.8s、FKeyStart 间隔 0.8s、planner 快速路径、Workshop 三源并集、globals 去 keybar/map/shortcut 由宿主接管等）均为有意适配；95 个 `Labels` 引用宿主全覆盖；`process_feature`/`WWScene`/`task_icons` 与宿主兜底一致；`MouseResetTask` 宿主已有注册；剩两项运行期缺口即本轮修的切前台与 `FStartCombatTask`。
- **ok_coco_battle v3.0.7 rev4（提交 `35533b8`）**：① 新增镜像 `src_mirror/src/task/WWOneTimeTask.py`（上游新版 `game_to_front`/`bring_game_to_front`：深塔/矩阵/海墟开跑切前台、已在最前不动、Windows 不让切日志提示、刷 4C 不切；GB 适配：鼠标复位卡按类名 `get_task_by_class_name('MouseResetTask')` 找宿主注册那张，取不到跳过）；`coco_src/__init__.py` 白名单移除 `task/WWOneTimeTask`，`tools/sync_upstream.py` `NOT_MIRRORED` 移除该项（198/145：clean 108 / adapted 23 / 已知不镜像 67）。② `manifest.json` 注册 `["coco_src.combat.FKeyStart", "FStartCombatTask"]`（上游 trigger_tasks 同款隐藏兼容壳，`visible=False`；旧队伍/工坊代码按类名读「按 F 开始战斗」开关/延迟，转自桥接 AutoCombatTask）。③ 新测 `tests/test_upstream_followups.py` 10 项 → 插件 11 模块 **184 项**；插件文件 171→**172**。
- **ok-team-workshop-GB v1.4.0 rev6（提交 `32328fe`）**：`_update_char_image` 先 `_get_char_head_image`（`assets/char_heads/<类名>.png` 52px 头像）再退 `_get_char_feature_image`；宿主 `working/assets/images/` 补入上游 51 张特性参考图（3.6MB）；`test_workshop_coco_ww418.py` 11→12 → 工坊 **33 项**。
- **OKWW-GB v4.0.5.00 rev6（提交 `c383d55`）**：同步插件/工坊内置副本与文档；新增 `working/assets/images/` 51 张（git 跟踪）；`e2e_isolated_host.py` 的 `coco_tasks` 断言加 `FStartCombatTask`；CHANGELOG/NOTICE/vs-upstream 434 跟踪文件（313 + 头像 121）/release-notes 同步。
- **验证**：宿主 65 + 插件 184 + 工坊 33 全过；compileall / check_version / sync_framework --check / check_runtime_deps 过；四套 E2E 全 PASS（isolated_host 报 FStartCombatTask 模块 `coco_src.combat.FKeyStart.FStartCombatTask`、enabled=true；upgrade 归档 `v4.0.3.00→v4.0.5.00` ranged+full `hard_diffs=0 soft_diffs=5`）；`check_release_ready` 干净树 **40/40**；zip 实测（share/update 新文件 sha==工作树、images 51、manifest tasks、白名单移除、工坊 `_get_char_head_image`、index notes、sidecar 95 B）。
- **构建（同号重建）**：share `OKWW-GB_v4.0.5.00_share.zip` **325,388,589 B** sha256 `99e4a1422f62b9e926bfdfa3399e15bcddaac7ee284d3acf9cfdc272d4eee459` + sidecar 95 B；update **325,385,859 B** `27f03a150ac629c1449edd8a543d6a6424425b5dfabe3e58db9c18942ebe9a63`；index **5,114 B** `f61d9ad1e16b6bfe9ca8c1ba4bc71eb96c733e48a6c7cfd86aef0301fef120ce`；zip 条目 share 7881 / update 7872。

2027-01-02 00:50 插件 v3.0.7 rev3 / 工坊 v1.4.0 rev5 / v4.0.5.00 同号重建（维护者 00:33 发原版 coco-ww 队伍工坊/配置详情/导出 3 张截图质问「有参考你还做不明白吗」，并定规：两插件都要随上游原版 coco-ww 更新；待审核，未推送/未打 tag/未发 Release）：
- **照原版截图逐块对齐工坊（ok-team-workshop-GB `c7f70ca`；内置随 OKWW `49be742`）**：
  ① WorkshopDialog 照上游 `CharacterCodeTab`：8 列（队伍[三头像]/场景/定位/描述/作者/版本/修改时间/操作）、宽 1100/最小高 560；筛选行＝搜索 +「只看当前队伍(N)」（有本队代码默认勾选）+ 角色 + 场景（含「未标注」Untagged）+ 数量；场景筛支持「通用」通配；`_details` 按对象缓存；悬停配置卡用 `details_card_text`（带头像）。
  ② 导出队伍弹窗照上游重做（720 宽、整页滚动）：名称/作者/版本一行；三张 `MemberCard`（左上号位下拉、52px 头像、名字、漂泊者形态小按钮、命座/武器+精炼/共效下拉、武器名输入；选号位与对应卡对调、位置不限时号位换 Any order 标签）；场景/定位小按钮组（通用与具体场景互斥、定位四选一）；说明 QPlainTextEdit +「预览」弹窗；`_export_prefill`（上次草稿>本地 team.json>工坊同份配置>旧说明解析；版本 +0.0.1；从 coco 角色库补命座）+ 导出后 `save_export_draft`；`validate/_checked_details/values` 与上游一致。
  ③ 配置详情照上游：字段 队伍/名称/作者/版本/修改时间（去掉多余「定位」字段行）+ 带头像 `details_card_label`；无 details 才显示说明框；导入/队伍信息卡片同样带头像；TeamInfoDialog 加 `details=`，本地无配置时用工坊同份（名称+作者+版本）缓存补卡片（`_manifest_details`）。
  ④ 主页照上游：左栏 6 按钮 3 行 2 列等宽网格（`setSizePolicy(Ignored, Fixed)` + 宽度自适应）；顶部一行＝头像/角色下拉 +「存档」下拉(拉伸) + 删存档 +「拉取同队」+ 队伍说明 + 保留 GB「问 AI」；搜索占位「Search characters, e.g. {name}」；圆点用 `team_dot_state` 区分 导入/内置/自写自定义/内置改过；存档下拉宽度策略/提示/切换消息、`_delete_variants` 文案同上游；新增 `_run_in_background`/`background_done`/`_set_workshop_busy`/`_fetch_team_variants`（后台拉工坊全量→筛本队→`_download_workshop_info`→`add_variant_from_archive`→刷新存档并提示）、工坊打开/导入改后台线程并显示连接中…/下载中…；删除旧的 `_load_workshop_async` 信号连接。
  ⑤ 弹窗高度上限由 78% 放宽到窗口可用高度（≤ 窗口-48），与上游导出/详情窗口原样接近且仍不越界。
  ⑥ 测试：`test_workshop_coco_ww418.py` 同步新界面（导出 MemberCard 填报/场景互斥/定位互斥/头像/整页滚动；工坊弹窗 8 列/场景与定位列/只看当前队伍/场景含未标注/搜索定位词；详情卡不重复）；`test_workshop_dialog_width` 8 列、导出 720；工坊 32 项全过。
- **照上游补齐 ok_coco_battle EndgameTab（`d0688d0`）**：`_tower_effects`（load_effects）+ `_wastes_cache` 四元组（load_features/load_monsters）→ `_plan_options` 传 tower_effects/wastes_features/wastes_monsters；位置列悬停带该层怪/干扰摘要 + `issue_icon` 橙叹号（`CellWidgetDelegate.initStyleOption` 图标置右）；`_token_combo` 用 TOKEN_GOLD/find_token/pick_label 显示本期金色信物全名、全自动分析灰掉；`PickCombo.tag/set_tag/paintEvent` + `axis_tag`（类别/要下载/共几份）挂到轴格，`_open_axis_picker` 用 `current_axis_value` 与 `superseded` 自动默认；`_fit_plan_table` 按内容定高+表内不出竖滚动条；`_manual_blocked` 全自动拦截手选（选人/选轴）；`_update_style_view` 逻辑并入 `_sync_style_captions`（自动模式隐藏加队/自动按钮/两开关）；`showEvent` 调 `_sync_workshop` 后台同步工坊索引并重读、深塔缓存重读；`_check_row` 等补齐。测试 `test_upstream_v4_0_18_ui.py` 6→7 项（缓存选项/定高/轴小字/全自动拦截/后台同步）→ 插件 174 项。
- **新规记录**：`开发者工作流程.md` 长期口径加入「两插件一律随上游原版 `工作区\coco-ww` 更新」；本工作区记忆同步。
- **验证**：宿主 65 + 插件 174 + 工坊 32 全过；check_version / sync_framework --check（25 文件一致）/ check_runtime_deps / compileall 过；四套 E2E 全 PASS（isolated_host / switch_persist / updater_local / upgrade `.03.00→.05.00` ranged+full hard_diffs=0 soft_diffs=5）；`check_release_ready` 干净树 40/40；zip 实测（share/update 的 EndgameTab/WorkshopTab sha==工作树；工坊 8 列/team_only_check/MemberCard/fetch_variants_button/team_dot_state 标记；EndgameTab `_tower_effects`/TOKEN_GOLD/axis_tag/issue_icon/_fit_plan_table/_manual_blocked/_sync_workshop/initStyleOption 标记；index notes 含 8 列/拉取同队/金色信物）；离屏渲染 4 图（工坊弹窗 8 列+筛选、详情带头像卡、导出三卡+场景定位按钮、主页 3×2 按钮+存档/拉取同队）结构对照上游截图一致（离屏环境缺中文字体显示为方块，仅验证布局）。
- **构建（同号重建）**：share `OKWW-GB_v4.0.5.00_share.zip` **322,875,011 B** sha256 `539a6ae16283acafb5fe467a2feab342e1f903c4810be645db74084edb1df97e` + sidecar 95 B；update **322,872,281 B** `0729898ea8cc50f361e043a39cbefbe900cec364bba9a74da09d75527130d27a`；index **4,715 B** `224fa6c792b55ac6678123b090ea2ebfed9b46c0854e3bcf9ed205884a32a026`；清单 7765 文件；dist 只留 .00 四文件。

2027-01-02 00:10 插件 v3.0.7 rev2 / 工坊 v1.4.0 rev4 / v4.0.5.00 同号重建（维护者 00:00 截图点名遗留四项「这些你不弄吗？认真点好吗？有原版 cocoww 给你做参考了」；待审核，未推送/未打 tag/未发 Release）：
- **背景**：此前交付说明里列的「没做的（留下一轮）」——队伍列表头像/搜索/按主C分组、配队表整行拖动、EndgameTab 的定位/算力支援 UI。维护者要求照上游 coco-ww v4.0.18 补齐。
- **ok_coco_battle v3.0.7 rev2（提交 `cc6b7a7`；文档 `cbf6e06`；内置随 OKWW `7ad206e`）**：
  ① 新增插件自有适配版 `coco_src/TableRowDrag.py`（上游 gui/TableRowDrag.py 逐字）、`coco_src/MatrixAidDialog.py`（上游 gui/MatrixAidDialog.py 改 coco_src 导入；FlowLayout/head_pixmap/dimmed/screen_ratio 动态取插件 EndgameTab 模块同款函数）；`tools/sync_upstream.py` NOT_MIRRORED 注释更新。
  ② EndgameTab：CellWidgetDelegate 按上游重写（drag.cards 卡片绘制、把手、悬停、updateEditorGeometry/sizeHint 卡片高度）；`_build_plan_card` 设 CARD_CELL_QSS + 建 TableRowDrag 并接 moved(QueuedConnection)；`_show_plan` 重建前 cancel/set_cards、每行 BUFF/TEAM/AXIS 控件 watch、末尾 refresh、SLOT 单元格悬停「按住这一行拖动换位置」；
     新增 `_drag_rows`/`_on_row_moved`/`_place_rows`/`_pin_team`/`_save_aids`/`_drop_aid`/`_pick_aid`/`_ask_aid`；`_plan_options` 带 matrix_aids；`_on_team_chosen` 清 aid；`_on_team_removed` 移位 aids；`_clear_manual` 清 aids；
     增幅列 `_buff_combo`/`_on_buff_changed` 按上游重写（奇点行末「算力支援…」/已选显示三人头像+提示/再点换人、取消退回 settled、全自动模式显示灰「自动」）；`_choice_tip` + `_details_tip`（带 details 的轴悬停配置卡片）+ 模块级 `details_card_text`（TeamDetails.card_html + team_details_i18n 中文词条）；`PICK_KIND_ORDER/LABELS` 并入定位（椰果/海墟上半），`_pick_choice.kind=style or kind`，`entry/own.char_modes`→`play_modes`，`_slot_text` 自动模式不标手选；`_toggle_matrix` 接 `ask_matrix_aid`。
  ③ HomeTab：`_on_onetime_action` 开始前过 `_ask_before_start`（仅 page.key=='matrix' 时 ask_matrix_aid）。
  ④ 新测 `tests/test_upstream_v4_0_18_ui.py` 6 项（定位标签/详情卡/矩阵卡片+拖动+算力支援+定位 kind/删队移位+全部改回自动/ask 门禁+HomeTab 放行/AidPickDialog 选三人）→ 插件 10 模块 **173 项**；插件文件 169→**171**。
- **工坊 ok-team-workshop-GB v1.4.0 rev4（提交 `8675310`；文档 `781b621`）**：
  ① TeamListDelegate 按上游重写：圆点 + 三头像（主C大一号）+ 主C粗体/队友小灰 + 换主C分隔线（TEAM_ORDER_ROLE/TEAM_NAMES_ROLE/TEAM_GROUP_START_ROLE；TEAM_SEARCH_ROLE 改 +5）；team_head_pixmap/team_head_uri（assets/char_heads，按 DPR 缓存）；ROLE_RANK/OVERRIDES/_char_roles/team_display_order（主C→副C→辅助；Rover 1.5、纯治疗 2.5、同档按代码文件大小再按名）；team_list_rows（按主C拼音/字母分组，cmp_to_key）；team_matches_search（空格/逗号多词全命中，角色中英文名+附加词）。
  ② _refresh_team_list 按 team_list_rows 填 item（主C排序+名字、附加搜索词=定位/场景中英文）；_apply_team_filter 重算分隔线+scheduleDelayedItemsLayout+滚动定位；新增 `_team_row`；`_refresh_team_state_marker` 改 `_team_row`；`_team_selected` member_combo 用 team_display_order；搜索被挡住自动清 (选队换/无可见)；
     工坊列表 `_team_classes`/`_team_strip`/`_team_icon`/`_code_tooltip`：队伍列三头像图标、第 0/2 列悬停配置卡片（heads=True，旧包原文）；`_team_display_text` 有 details 按号位/否则主C→辅助排序。
  ③ 测试 `test_workshop_coco_ww418.py` 9→**11 项**（按主C分组/分隔线/头像绘制/多词与定位场景搜索；工坊表格图标+配置卡）→ 工坊 18+3+11=**32 项**。
- **运行时探针**：① 插件矩阵页（4 支合成队伍）：plan.mode=matrix、6 行 cards=True、rowH 46、稳态行/奇点行 `_drag_rows`=(同子模式首,末)、奇点行 buff 末项 `算力支援… @aid`（稳态无）、选 aid 后 combo=算力支援/plan.aids/options.matrix_aids 正确、`_on_row_moved` 后两队手选换位、PickChoice.kind 用 style、EndgameTab 构造/详情卡(轮椅+图片+场景)/AidPickDialog 选三人/MatrixAidDialog 构造后台算建议/HomeTab._ask_before_start 非自动短路全部 PASS；② 工坊：CharacterCodeTab 4 队渲染列表行高 44/44/53/53 + 分隔线按主C切换 + 抓图非空 + 多词/中英文定位搜索命中；工坊表格图标非空、悬停含 table/Scene/ER/说明。
- **验证**：宿主 65 + 插件 173 + 工坊 32 全过；check_version / sync_framework --check / check_runtime_deps / compileall 过；四套 E2E 全 PASS（isolated_host / switch_persist / updater_local / upgrade 归档 v4.0.3.00→v4.0.5.00 ranged+full hard_diffs=0 soft_diffs=5）；check_release_ready 干净树 40/40；zip 实测（share/update：MatrixAidDialog/TableRowDrag/EndgameTab/HomeTab/WorkshopTab sha==工作树，EndgameTab/WorkshopTab 新标记、HomeTab _ask_before_start、CHANGELOG rev2/rev4、index notes 含整行可拖动/头像、sidecar 95 B）。
- **构建（同号重建）**：share `OKWW-GB_v4.0.5.00_share.zip` **322,864,809 B** sha256 `880d1de1171d1dd0d34c169e28c7184e9fa6b34ee574acbecae950592379534f` + sidecar 95 B；update **322,862,079 B** `cf6fc820b77411c093163363126cdd85273408a23f0454afe81f11bf050f2be6`；index **3,961 B** `d1b906f8618f60e91185fbcda31c5a3648190e35c44be27cca7042e847401844`；清单 7765 文件；dist 只留 .00 四文件。

2027-01-01 23:55 工坊 v1.4.0 rev3 / v4.0.5.00 同号重建（维护者 23:41 反馈「我对你无语了，整个配置详情很长，我根本看不到下面的，你不会弄吗？」；仍待审核，未推送/未打 tag/未发 Release）：
- 根因：rev2 只给导入/队伍信息/导出弹窗做了局部滚动，漏了双击工坊行打开的「配置详情」弹窗——它把 5–6 个字段 + 整张配置卡（几百字说明+三张角色卡）+ 180px 说明框直接摊进 Dialog.body，宿主 `Dialog._fit` 只 adjustSize + 垂直居中（top=max(24,…)），内容超高时面板底部越出窗口，既看不到下半截也没有滚动条。
- 工坊提交 `ed802ea`（内置副本随 OKWW-GB `6263aeb`；文档 `d819652` / `b41539a`）：
  ① `TranslatedDialog(scroll_body=True)`：整个正文（self.body）搬进 `_DialogBodyScroll`（QScrollArea，sizeHint 跟随内容、minimumSizeHint 归零），标题与按钮固定在滚动区外；`_fit` 先把滚动区压到 0 量固定高度，再按窗口可用高度且 ≤78% 窗口高度限高（`scroll.setFixedHeight`）。配置详情/导入/队伍信息/导出/删除存档/建队统一启用（WorkshopDialog 表格弹窗不动）。
  ② 配置详情弹窗抽成 `WorkshopDialog._build_details_dialog(code, parent)`（可不阻塞在 exec 下单测）；有 details 时走 `_add_details_card`，`_add_details_card` 不再建内层小滚动框（`details_scroll=None`）；ExportTeamDialog 去掉自建 scroll/form_host，`form_layout = self.body`。
  ③ 测试：`test_workshop_coco_ww418.py` 7→9 项（新增：配置详情 1100x620 小窗口可滚到底、面板不越界、窗口 620→480 重新限高；导入/队伍信息/导出 1280x720 均不超出窗口），工坊 28→30 项。
- 探针（工作树 + 从 share zip 解出的工坊模块各跑一遍）：932px 长配置 1080p 面板 560x842（78% 上限，可滚）/720p 561/620p 483/480p 374；各尺寸 panel.y≥24、bottom≤H-24、确定/关闭按钮可见；滚到底后描述框底边贴视口底（620p：desc top 1067+180=1247，contentH 1247，barMax 890，max 滚动后底边 357=viewportH）。探针初版把 desc 底边多算了一个 height（`bottomLeft().y + height`），复核已更正，产品代码无问题。
- 验证：宿主 **65** + 插件 **167** + 工坊 **30** 全过；`check_version` / `sync_framework --check`（应同步 25 文件、缺失 0） / `check_runtime_deps` / `compileall` 过；四套 E2E 全 PASS（isolated_host / switch_persist / updater_local / upgrade `归档/OKWW-GB_v4.0.3.00_本地旧构建` → `.05.00` ranged+full `hard_diffs=0 soft_diffs=5`）；`check_release_ready` 干净树 40/40（内置插件与插件仓一致 162 文件）。
- zip 实测（share + update 均查）：`WorkshopTab.py` sha256 == 工作树（`_DialogBodyScroll` / `_build_details_dialog` / `scroll_body=True` ×9、旧 `dialog.details_scroll = scroll` 已无）；内置工坊 CHANGELOG 含 rev3 整页滚动与「30 项」；根 CHANGELOG 含 rev3；index version `v4.0.5.00`、full==update（sha256/size 一致）、notes 含「配置详情/整页滚动」；sidecar 95 B CRLF 且 sha 对应新 share；testzip 两个包均 None。
- 构建（同号重建）：share `OKWW-GB_v4.0.5.00_share.zip` **322,841,220 B** sha256 `56c7b44432d1e415521058f93305fd3e087bbedf2988204d296dd5be72554c92` + sidecar 95 B；update **322,838,490 B** `51b4db495656808e786619e1eaae4db858cd8c646a6b8067df6ad2a733b572dc`；index **3,234 B** `db598f97c0c868e1ef398313eef5ae68fc6880a6de23b147c4f1d4ac28eb127b`；清单 7765 文件；dist 只留 `.00` 四文件。

2027-01-01 23:40 工坊 v1.4.0 rev2 / v4.0.5.00 同号重建（维护者 23:22 反馈：导入弹窗文字太长划不下去；「目前没看出什么改变，继续更新」；仍待审核，未推送/未打 tag/未发 Release）：
- 工坊提交 `321cb3f`（内置副本随 OKWW-GB 本次提交）：
  ① 弹窗高度修复：_add_details_card 的配置卡片放进固定高度滚动区（140–230px）；导入/队伍信息弹窗有配置卡时不再重复显示说明文本框（旧包无 details 才显示，220/260px 内部滚动）；导出对话框全部表单放进 QScrollArea（上限 620px、最小 280/380px），按钮始终在屏幕内。实测面板高度：导入 574 / 队伍信息 567 / 导出 510（原长说明约 900+ 超出 800 高窗口）。注意修复时把 self.body.addWidget(self.scroll) 误批量替换成 form_layout.addWidget(self.scroll) 造成 Qt 循环卡死，已发现并改回。
  ② 可见更新：工坊弹窗第二行加「定位」「场景」筛选下拉（全部/椰果/进阶/轮椅/海墟上半；矩阵/深塔/海墟/刷4C/通用），可与角色/搜索组合；队伍工坊左侧队伍列表加搜索框（队名/角色/定位/场景），本队 team.json 带定位时队名后显示「· 轮椅」等。
  ③ 新增 2 条测试断言（筛选 + 弹窗高度上限/不重复说明），`test_workshop_coco_ww418.py` 6→7 项，工坊 27→28 项。
- 验证：工坊 28 项全过；重建包四套 E2E 全 PASS（isolated_host / switch_persist / updater_local / upgrade `.00→.05.00` ranged+full hard_diffs=0 soft_diffs=5）；zip 实测 rev2 标记（style_filter_combo/scene_filter_combo/team_search_edit/details_scroll/form_layout）与 CHANGELOG 文案；manifest 7765。
- 构建（同号重建）：share 322,839,460 B sha256 `4992948a…` + sidecar 95 B；update 322,836,730 B `22e2245f…`；index 3,184 B `cd6256cd…`。

2027-01-01 23:15 工坊 ok-team-workshop-GB v1.4.0（折入 v4.0.5.00 / ok_coco_battle v3.0.7 同号重建；待维护者审核，未推送/未打 tag/未发 Release/未动镜像）：
- 维护者 22:42 指明工坊主源连接乐山的 coco-ww / coco-ww-char-code，要求把 coco-ww 的更新并入工坊以适配 ok_coco_battle，并做好 OKWW-GB 与两个插件的交互。
- 分析结论（22:58 汇报）：数据源已是 coco-ww-char-code，但工坊代码/界面停在旧 CharacterCodeTab，与 ok_coco_battle v3.0.7（coco-ww v4.0.18 数据层）错位：① 工坊 vendor 加载器为早期版本（不认 team.json details/存档库 custom_team_variants/MacroKit 内联折叠/builtin_code_history 新语义）；② 导入直接覆盖旧代码、删队不清存档状态；③ 导出不带 details（自动矩阵定位选轴认不到工坊导出的轴）；④ 数据源自 v4.0.16 起已带 style（定位）/scenes/details 但工坊界面未用。决策：A 数据与状态对齐 + B 界面用上新字段（头像列表/搜索/主组分组留下一轮）。
- 工坊 v1.4.0（提交 `cd72154`；内置副本随 OKWW-GB `a08b5d4`）：
  vendor 升级/新增 CustomCharLoader（coco-ww v4.0.18，SHARED_TEAM_MODULES 指向 vendor/MacroKit.py）、TeamDetails（内联宿主缺的角色常量/中文名）、TeamVariants、MacroKit（上游原件）、builtin_code_history.json（mirror 超集，含宿主内置摘要）、team_details_i18n.py（五语言词条）；
  TeamCodeCompat 依次装 src.char.TeamDetails / CustomCharLoader / TeamVariants（宿主没有时用内置副本）并校验 v4.0.18 API；
  WorkshopTab：导入改 import_archive_as_active（旧代码进存档）、删队 forget_active、编辑区上方新增「存档」下拉（activated 即切换，当前代码自动收进存档）+ VariantDeleteDialog 批量删非生效存档；导出对话框新增队伍配置（场景/定位/三张角色卡/位置不限，本队已有 details 预填）→ clean_details + compose_description 写 details/description；详情/导入/队伍信息显示配置卡；工坊列表加「定位」列（7 列）、搜索支持定位/场景、双击详情显示配置；translate_ui 并入 TeamDetails 五语言词条。
  测试新增 tests/test_workshop_coco_ww418.py 6 项（模块 API / 带 details 导出与切模式保留 / MacroKit 内联折叠往返 / 导入存档+切存档+删存档+forget_active / 导出对话框收集与校验 / 工坊定位列与筛选）；test_workshop_dialog_width 列数 6→7；工坊 21→27 项。
- OKWW-GB（`a08b5d4` + 本 DEVLOG）：内置 ok_team_workshop 同步 v1.4.0（12→17 文件，5 个新 vendor 文件 git add -f）；README/NOTICE/PACKAGE/CHANGELOG/release-notes/vs-upstream/E2E 文档同步；自有跟踪 382（261 + 头像 121）、内置插件 232（coco 169 + 工坊 17 + cube 42 + cpl 4）。
- 验证：工坊 27 + 宿主 65 + 插件 167 全过；compileall/sync_framework --check/check_runtime_deps/check_version 过；19 条补丁副本/哈希一致；四套 E2E（重建包）全 PASS：isolated_host / switch_persist / updater_local / upgrade `.00→.05.00` ranged+full（hard_diffs=0 soft_diffs=5）；zip 实测工坊 1.4.0（15 文件：无 .cache/docs 图）、WorkshopTab/TeamCodeCompat/vendor 标记、manifest 7765；check_release_ready 40/40（干净树）。
- 构建（同号重建）：share `OKWW-GB_v4.0.5.00_share.zip` 322,837,693 B sha256 `bb73bdaab8082cc6…` + sidecar 95 B；update 322,834,963 B `77b18a0e…`；index 2,936 B `b5d8b4e4…`；清单 7765 文件。
- 未实机验证：工坊定位列/详情卡、导出带配置、导入存档/切换在实机界面走查；自动矩阵认工坊导出轴的定位需实机。遗留：工坊未跟头像列表/搜索/按主C分组 UI；插件 EndgameTab 新 UI 未跟。

2027-01-01 21:55 v4.0.5.00 / ok_coco_battle v3.0.7 实施轮（待维护者审核；未推送/未打 tag/未发 Release/未动镜像）：
- 维护者 21:20 指令：两个上游都更新了（coco-ww v4.0.18、ok-ww v4.0.5），「你自己深思熟虑根据 okwwgb 整体做决定怎么弄」——一般人不会停用 ok_coco_battle 插件。
- 插件 v3.0.7（提交 `4e606d7` + `4fa026f` EndgameTab 兼容；内置副本 `b325042`/`1caec01`）：同步 coco-ww v4.0.18（198/144：clean 109 / adapted 21 / 已知不镜像 68 / new 0 / mirror-only 0）：
  新增镜像 `endgame/matrix_aid.py`、`endgame/workshop_sync.py`；`gui/MatrixAidDialog.py`/`TableRowDrag.py` 上游 GUI 不镜像；9 个 clean 文件整文件采纳（formation 实拍卡面 CARD_BACK/1080p 疲劳放大/金箭头掩码、matrix_cards AID、matrix_model/matrix_run、settings matrix_aids、MatrixTask、TeamDetails、TeamVariants、team_details_i18n）；
  7 个 adapted 三方合并（TowerTask/WastesTask/team_code/axis_catalog/planner/CustomCharLoader/Workshop 保留 GB 适配）；
  宿主头像 +46 张实拍卡面 `assets/char_heads/cards/`（75→121）；
  **刷 4C 对齐宿主**（桥接层 `coco_src/combat_tasks.py`）：头像图鉴选 Boss（复用宿主 `src.task.boss_picker`，`_weekly_portrait`/`_field_portrait`、旧名字配置 post_init 自动迁移、特异梦魇仍按名字）、云游戏出错重启 `Cloud Error Restarts`（复用宿主 `src.cloud_restart`，默认 0 关）、名字学习过滤修复（`BossBook.forget_name` + 跨滚动位置才学 + 2 字名 3 屏，宿主 `BookSelect`/`BossBook` 同改）；
  插件 `EndgameTab.py` 兼容 v4.0.18 删掉的 `MatrixTask.CONFIG_RETRY/LUCK/COCO`（旧控件保留，本地回退键名）；`tests/test_upstream_v4_0_18.py` 13 项；插件 9 模块 167 项（keybar LayerTest 2 项本会话环境限制）；宿主新测 `test_boss_book_learning.py` 6 项（宿主 59→65）。
- OKWW-GB v4.0.5.00（`9b6ed5d` upgrade + `b325042` 内容 + `1caec01` rev2 + 本 DEVLOG 提交）：`upgrade_from_zip --apply` 同步 ok-ww v4.0.5（新增 25 / 变更 70 / 删除 443=仅未跟踪 __pycache__）；
  7 条 host_patches 三方合并（config.py、start_controller.py、connection.py、tasks_page.py、DailyTask.py、ok.po/ok.mo 743 条 gettext PASS），其余 12 条自动重打，manifest 19 条重算（config patched_sha1 `e59e3cf5…`）；
  `stealth/restore/` 14 文件按官方 v4.0.5 重建；v4.0.3.00 未发布即被取代（构建移入 `归档/OKWW-GB_v4.0.3.00_本地旧构建/`）。
- 验证：宿主 65（29+6+5+5+6+3+5+6）+ 工坊 21 + 插件 167；compileall/sync_framework --check/check_runtime_deps/check_version 过；19 补丁副本/哈希一致；
  四套 E2E（重建后 pack）全 PASS：isolated_host / switch_persist / updater_local / upgrade `.00→.05.00` ranged+full hard_diffs=0 soft_diffs=5；zip 内实测 v4.0.5.00 / 插件 3.0.7 / EndgameTab 修复 / 桥接标记 / cards / restore 官方原版 / 根文档；check_release_ready 40/40。
- 构建（重建后）：share `OKWW-GB_v4.0.5.00_share.zip` 322,773,664 B sha256 `cdfd6d23…` + sidecar 95 B；update 322,770,934 B `8aa872e2…`；index 2,264 B `f0170e09…`；清单 7760 文件。
- 清理候选（未动）：`归档/OKWW-GB_v4.0.2.01_本地旧构建/`（归档现 .01/.02/.03/.00 四个旧构建）、`OKWW-GB_backup_20261230_232500_v4.0.2.03/`、`OKWW-GB_backup_20261230_232726_v4.0.2.03/`（12-30 轮 backup，未动）。

2026-12-30 23:45 v4.0.3.00 / ok_coco_battle v3.0.6 实施轮（待维护者审核；未推送/未打 tag/未发 Release/未动镜像）：
- 维护者 23:09 指令：coco-ww 更新到 v4.0.15、ok_coco_battle 同步上游并适配 OKWW-GB（悬浮大地图不合并进插件——有更成熟的项目）；ok-ww 更新到 v4.0.3、OKWW-GB 同步上游，与自有改动冲突处权衡并明确汇报。
- ok_coco_battle v3.0.6（插件仓提交 `7860c43`；内置副本 `96c95e2`）：同步 coco-ww v4.0.11→v4.0.15（上游 194 / 镜像 142：clean 107 / adapted 21 / 已知不镜像 66 / upstream-new 0 / mirror-only 0）。
  NOT_MIRRORED 24→66：悬浮大地图 42 文件（mapoverlay/ 35 + gui/Map* 6 + gui/Background.py）不镜像；globals.py 上游仅加 create_map_overlay() 跳过不收。
  采纳 7 个镜像文件：formation/matrix_affixes/matrix_model/MatrixTask（自动矩阵 S3：rank_circle 圆头像认法、buff_tab 页签、card_boosted/card_boost、read_card_boosts）、
  TowerTask/WastesTask（16:9 check_screen + in_arena/esc_world_confirm，保留 GB macro_enemy_idle 兜底）、FarmEchoTask（WORLD_RESTART_BOSSES 世界流程首领副本内重开，保留 click_solo_challenge）；
  新增 tests/test_upstream_v4_0_15.py 6 项 → 插件 8 模块 154 项（152 过；keybar LayerTest 2 项本会话 SetWindowPos(HWND_TOPMOST) 不生效的环境限制，探针实测 topmost False，keybar 代码未动）；
  宿主头像 + circles/Baizhi.png（74→75，git add -f）；文档 CHANGELOG/README/总账 §2.16/上游同步与宿主适配。
- OKWW-GB v4.0.3.00（提交 `46ca965` upgrade + `96c95e2` 内置插件 + `df728c6` 文档/测试 + 本 DEVLOG 提交）：
  `upgrade_from_zip --apply`（新增 71 / 变更 55 / 删除 411=仅未跟踪 __pycache__）；6 条 host_patches 人工三方合并：config.py（Mouse Lock Mode + MainQuestTask + 保留 GB）、
  start_controller.py（上游 AGENT_TIMEOUT_SECONDS 修复 + GB 门禁）、ok.po/ok.mo（上游 100+ 新条目 + 5 修订 + GB 15 条；mo 742 条 gettext 回读 PASS）、
  DailyTask.py（上游 post_init/game_lang + GB 兜底）、FarmEchoTask.py（冲突权衡：战歌/讨伐采纳上游头像图鉴为主 + GB 旧名字配置 post_init 自动迁移为图鉴编号；
  特异梦魇保留 GB 按名字选；保留 GB 重新挑战点击复核重试；GB 旧限时提前开放逻辑由上游 _early_travel_confirm/_wait_book_destination 取代）；13 条自动重打、manifest 19 条 base/patched sha 重算；
  restore 14 文件按官方 v4.0.3 LF 重建；新增宿主测试 test_farm_echo_selection_migration.py 5 项（宿主 54→59）。
- 验证：宿主单测 59（29+6+5+5+6+3+5）、工坊 21、插件 154（152 过 + 2 环境）全跑；compileall/sync_framework --check/check_runtime_deps/check_version 通过；
  四套 E2E（新包）全 PASS：isolated_host / switch_persist / updater_local / upgrade .03→.00 ranged+full（hard_diffs=0 soft_diffs=5）；
  zip 内实测 v4.0.3.00 / 合并标记 / mo 探针 / 插件 3.0.6 镜像标记 / boss_picker 模板 / circles 头像 / restore 官方原版 / 根文档；check_release_ready 40/40。
- 构建：share `OKWW-GB_v4.0.3.00_share.zip` 320,959,372 B sha256 `4403ed22…` + sidecar 95 B；update 320,956,642 B `7e48ac62…`；index 2,312 B `5b385347…`；
  清单 7687 文件；`.03` 移入 `归档/OKWW-GB_v4.0.2.03_本地旧构建/`；dist 只留 `.00` 四文件；**清理候选（未动）**：`归档/OKWW-GB_v4.0.2.01_本地旧构建/`（归档现 .01/.02/.03 → .01 超期）、
  `OKWW-GB_backup_20261230_232500_v4.0.2.03/`、`OKWW-GB_backup_20261230_232726_v4.0.2.03/`（upgrade --no-git 自动备份，220M/183M）。

2026-12-28 18:35 v4.0.2.03 / ok_coco_battle v3.0.5 发版轮（维护者 18:15「审核通过，该删的可以删，不准删错，整理下开发者工作流程」）：
- 插件：打包 `ok_coco_battle-3.0.5.zip` 167 文件 981,555 B sha256 `d1f5d88d…` + sidecar 90 B；推 main `d34c177` + tag `v3.0.5`→`d34c177`；
  GitHub Release `v3.0.5` 两资产上传并 API 复核；总账标已发布提交 `ddad1e4` 推 main。
- OKWW：推 master `35a2e51`、tag `v4.0.2.03`→`8a39669`；`publish_release.py --tag v4.0.2.03 --yes` 成功
  （https://github.com/Moore-king/OKWW-GB/releases/tag/v4.0.2.03 ）；四资产 share 319,135,102 B `1128f961…` / update 319,132,372 B `e39010cc…` /
  sidecar 95 B / index 1,078 B；API latest size+digest 与本地逐个相等。`sync_mirrors.py` 推 CNB/AtomGit master+tag 并发 stable 四资产全 `[OK]`。
- 三源独立复核 PASS：GitHub latest 四资产 size+digest 本地相等；CNB/AtomGit stable 四资产 size 相等；两镜像 index/sidecar 下载逐字节一致；
  两镜像 share/update 全量流式 sha256 相等；三源 master `35a2e51` / tag `8a39669` 一致；插件 Release v3.0.5 资产 digest 相等。
- 清理（维护者 18:15 确认）：`归档/OKWW-GB_v4.0.2.00_本地旧构建/`（3 文件）+ `ok_coco_battle/dist/ok_coco_battle-3.0.1.zip(+sha)` 经 SHFileOperationW 送回收站
  （rc=0 aborted=0，复核不存在）；保留 `归档/.01`/`.02` + 两份特殊发行包、插件 dist 3.0.2/3.0.4/3.0.5 逐项复核在。
- 文档/工作流程整理：插件总账标 v3.0.5 已发布并同步内置；`开发者工作流程.md` 状态块/最后更新/§13b v3.0.5/项目表/§2.1/§5.8/§14 计数（单测 223、插件 148、combat_tasks 37）；
  本文件发版记录；`OKWWGB-vs-upstream.md` 发布状态与哈希；历史复盘 §46；`check_release_ready` 40/40。

2026-12-28 18:20 v4.0.2.03 rev2 / ok_coco_battle v3.0.5 rev2（刷4C 声骸：战斗中顺手拾取 + 短等待；撤回先向前；同号重建待审核）：
- 维护者 17:07–18:04 讨论后采纳：A 方案（回退原版先退后进）+ 桥接层「战斗中顺手拾取」（0.5s 节流，只认「吸收」F 文字提示才按 F）+ 保留按 F 后短等待；参考 WWA `auto_respawn` 梦魇 BOSS 的 `AsyncPickup`「边打边捡」。
- 插件提交 `d34c177`：coco_src/combat_tasks.py FarmEchoTask — 覆写 on_combat_check → _try_pick_echo_during_combat（COMBAT_ECHO_PICK_INTERVAL=0.5；find_f_with_text 命中才 _press_echo_f(True)；incr_drop(True)+日志 `farm echo picked during combat`；保留 in_realm_check(20)）；撤回 walk_find_echo 覆写（保持镜像先退 1s→再进 3s）；`_press_echo_f`/pick_f/pick_echo 保留 0.2s+0.4s；EchoPickupSpeedTest 13 项 → test_combat_tasks 37 / 插件 148；插件文档 CHANGELOG 3.0.5/README/总账 §2.15·§3/宿主同步计数（148）。
- OKWW `8a39669`：内置副本同步（167 文件 diff 零差异）；CHANGELOG v4.0.2.03、README、vs-upstream v4.0.2.03 条、release-notes/v4.0.2.03.md 按新方案改写；`host_patches config.py` patched_sha1 仍 `60d8f1d1…`（config 未动）。
- 验证：单测 223（宿主 54 + 插件 148 + 工坊 21）全过；compileall/sync_framework --check/check_runtime_deps/check_version 通过；19 补丁校验全过；四套 E2E（.03 包）全 PASS（upgrade .02→.03 ranged+full hard_diffs=0 soft_diffs=5）；zip 内实测 coco 3.0.5/桥接 7 标记/无 walk_find_echo 覆写/NOTICE·CHANGELOG 3.0.5；相对 .02 8 文件变、零增删；check_release_ready 40/40。
- 同号重建：share `OKWW-GB_v4.0.2.03_share.zip` 319,135,102 B sha256 `1128f961…` + sidecar 95 B；update 319,132,372 B `e39010cc…`；index 1,078 B；dist 只留 .03 四文件；未推送/未发版；清理候选 归档/.00 未动。

2026-12-28 16:55 v4.0.2.03 / ok_coco_battle v3.0.5（刷4C声骸拾取提速；待维护者审核）：
- 维护者 16:41 给群友日志 `Flash Cards-log-20261228-163120.zip`（app v4.0.2.02）：刷副本 4C 声骸 BOSS 死后声骸掉远、跑一半 BOSS 刷新开打漏捡；
  日志分析：梦魇声骸击败后 ~3.5–7s 自动刷新 BOSS（3.8 连续挑战直接刷怪不读条）；原流程 `walk_find_echo` 先向后试探 1s（7 条 can't find f 全在此）、
  `pick_f` 按 F 后 after_sleep=1 + has_claim 轮询 1.5s 必满 → 空耗 ~3.5s；6 轮里 3 轮 walk_find_echo None。其余 19 条 ERROR 均为阵亡退出路径正常日志
  （combat/sleep check not in combat 10、target_enemy failed 4、hiyuki lib2 animation too long 3、clicked liberation but no effect 2）+ 1 条用户停任务；
  WARNING 56 find_one too many / 7 can't find f / 4 WGC 不可用(BitBlt 回退) / 4 AboutTab version_list / 1 启动未连接，无 Traceback。
- 修复（插件桥接层 `coco_src/combat_tasks.py` FarmEchoTask，不动 src_mirror）：`walk_find_echo` 先向前找「吸收」F（失败且未进战斗才回退向后）；
  `pick_f`/`pick_echo` 按 F 后 `after_sleep=0.2` + 领奖弹窗确认 `0.4s`（有弹窗仍 ESC）；新增 `EchoPickupSpeedTest` 8 项 → test_combat_tasks 32 /
  插件 143；插件 manifest 3.0.5、CHANGELOG/README/总账 §2.15/宿主同步计数，插件提交 `1b16a2e`。
- OKWW-GB `a5ef2ef`：内置副本同步 coco v3.0.5（167 文件 diff 零差异）；版本 `v4.0.2.02`→`v4.0.2.03`（config/app.json/host_patches config/
  manifest patched_sha1 `1c755d68…`→`60d8f1d1…`/E2E 默认包名）；CHANGELOG v4.0.2.03、README、NOTICE/PACKAGE（coco 3.0.5）、vs-upstream（头/27/90 行/八）、
  release-notes/v4.0.2.03.md；DEVLOG/工作流程状态块/历史复盘 §45/记忆。
- 验证：单测 218（宿主 54 + 插件 143 + 工坊 21）全过；compileall/sync_framework --check/check_runtime_deps/check_version 通过；19 补丁校验全过；
  四套 E2E（.03 包）PASS（upgrade --old-zip 归档/.02 ranged+full hard_diffs=0 soft_diffs=5）；check_release_ready 40/40；zip 内实测 coco 3.0.5/
  4 标记/CHANGELOG·NOTICE 3.0.5，相对 .02 8 文件内容变、文件集合零增删。
- 构建：share `OKWW-GB_v4.0.2.03_share.zip` 319,134,651 B sha256 `de07b9e4…` + sidecar 95 B；update 319,131,921 B `95863c04…`；index 983 B。
- 归档：`.02` 移入 `归档/OKWW-GB_v4.0.2.02_本地旧构建/`；dist 只留 `.03`；**新清理候选（未动）**：`归档/OKWW-GB_v4.0.2.00_本地旧构建/`
  （归档现 `.00`/`.01`/`.02`，只留最近 2 个 → `.00` 超期）；未推送/未打 tag/未发 Release/未动镜像；未实机验证。

2026-12-28 00:45 v4.0.2.02 发版轮（维护者 00:39「审核通过，该删的也删了，不准删错」）：
- 推送：OKWW-GB master `b11c63d`（构建提交 `2558950`，tag `v4.0.2.02`→`2558950`）；环境代理变为 127.0.0.1:2066（9443 拒连），
  用 `-c http.version=HTTP/1.1 -c http.proxy=` 直连推送成功。
- `publish_release.py --tag v4.0.2.02 --yes` 成功：https://github.com/Moore-king/OKWW-GB/releases/tag/v4.0.2.02 四资产
  share 319,132,048 B `17f3e167…` / update 319,129,318 B `d4b14351…` / sidecar 95 B / index 1,807 B；API latest 四资产 size+digest 本地逐个相等；
  refs API master `b11c63d` / tag `2558950`。
- 镜像 `sync_mirrors.py`：master+tag 推 CNB/AtomGit、四资产传两镜像 stable 全 `[OK]`；三源独立复核 PASS（不复用 sync 输出）：
  GitHub API latest 四资产 size+digest 本地相等；CNB/AtomGit stable `.02` 四资产 size 相等；两镜像 index(1,807 B)/sidecar(95 B) 下载逐字节等于本地；
  两镜像 share/update 全量流式 sha256 相等（319,132,048 / 319,129,318 B）；CNB/AtomGit ls-remote + GitHub API 三源 master `b11c63d` / tag `2558950` 一致。
- 清理：`归档/OKWW-GB_v4.0.1.16_本地旧构建/`（3 文件）经 `SHFileOperationW` 送回收站（rc=0 aborted=0，复核不存在）；`.00`/`.01` 与两份特殊发行包
  未动（逐项复核存在）；归档现 `.00`/`.01` + 特殊发行包；dist 只留 `.02` 四文件。
- 文档：DEVLOG 发版记录、工作流程状态块/索引 §44、历史复盘 §44、vs-upstream v4.0.2.02 标已发布 + 发布哈希；`check_release_ready` 干净树 40/40。

2026-12-28 00:35 v4.0.2.02（内置 ok_cube_duel 升 v1.2.5，含 v1.2.4 速度/识别增强；待维护者审核）：
- 维护者 00:21 发来 ok-cube-duel-1.2.5.zip + 官方 Release 截图（v1.2.5 tag v1.2.5 / commit 2d07ba2；v1.2.4 tag v1.2.4 / commit dd27f98）。
- 本地仓 ok-cube-duel：基线 `8fa6b27`（上游 v1.2.5 原样，42 文件，重新带入 plugin_updater.py）→ 适配 `49b8882`（删 plugin_updater.py +
  install_updater_ui、保留 MIT LICENSE、README 适配说明 v1.2.5）；内置副本 42 文件 `diff -rq` 零差异；默认关不变。
- 上游 1.2.4/1.2.5 变化：v1.2.5 选骰高亮识别与策略修复（`_badge_red_ratio` 菱形掩码过滤木纹桌面红框误报；绿色选中光圈采样窗 [0.504, 0.516]；
  星痕 80893014 红框回退按普通 1 点重算 + `_is_iridescent_die` 排除星痕 ID）；v1.2.4 速度优化（`is_post_message` 区分云·鸣潮 20ms/0.14s 与
  PC PostMessage 45ms/65ms；多骰连点合并刷新；`include_dice_id=False` 轻量闭环 + 命中后跳过第二遍 + 结算倍率角标缓存）与识别/诊断
  （`[场上识别]` 日志 + 信息面板两栏；变彩方块 `_is_iridescent_die`；weather_parser 前缀 OCR 杂字清洗；连续 3 次拦截 / animation_wait>25s
  自动 log_error + 存图 `logs/ok_cube_duel/diag_*.png`）。
- 版本 `v4.0.2.01`→`v4.0.2.02`（working/config.py、app.json、host_patches/files/config.py、E2E 默认包名）；manifest config.py
  `patched_sha1` `e8baa43a…`→`1c755d68…`；19 条补丁副本/哈希校验全过。
- 文档：CHANGELOG v4.0.2.02、README 当前行、NOTICE/PACKAGE（cube 1.2.5）、vs-upstream（标题/头/line27+91 陈旧 v1.2.1→v1.2.5 /
  §八 v4.0.2.02 条、.01 标已发布）、release-notes/v4.0.2.02.md；提交 `2558950`（代码/文档）+ 本轮文档提交。
- 验证：`compileall` / `sync_framework --check` / `check_runtime_deps` / `check_version` 通过；单测 210（宿主 54 + 插件 135 + 工坊 21）全过；
  四套 E2E（`.02` 包）：isolated_host PASS、switch PASS、updater PASS；upgrade `--old-zip 归档/.01` ranged-incremental PASS +
  full-fallback 首跑出现 `hard_diffs=9` 异常、连续两次复跑均 `hard_diffs=0 soft_diffs=5` PASS（疑似首次时序抖动，已复跑确认稳定）；
  `check_release_ready` 干净树 **40/40**。
- 构建：share `OKWW-GB_v4.0.2.02_share.zip` 319,132,048 B sha256 `17f3e167…` + sidecar 95 B；update `OKWW-GB_v4.0.2.02_update.zip`
  319,129,318 B sha256 `d4b14351…`；index 1,807 B；zip 内实测 config/app.json `.02`、cube manifest 1.2.5 无 updater、10 项新逻辑标记全在、
  CHANGELOG/NOTICE 1.2.5、相对 `.01` 仅 10 文件内容变、文件集合零增删。
- 归档：`.01` 三文件移入 `归档/OKWW-GB_v4.0.2.01_本地旧构建/`；dist 只留 `.02` 四文件；**新清理候选（未动）**：
  `归档/OKWW-GB_v4.0.1.16_本地旧构建/`（归档现 `.16`/`.00`/`.01`，只留最近 2 个 → `.16` 超期）。
- 未推送/未打 tag/未发 Release/未动镜像（待审核）；未实机验证。

2026-12-27 21:25 v4.0.2.01 发版轮（维护者 21:22「审核通过」）：
- 推送：OKWW-GB master `ec7b8e9`（构建提交 `3f8ec17`，tag `v4.0.2.01`→`3f8ec17`）；插件仓无改动（ok_cube_duel 本地仓无远端，不推）。
- `publish_release.py --tag v4.0.2.01 --yes` 成功：四资产 share 319,128,362 B `6e1d1798…` / update 319,125,632 B `741e4e74…` /
  sidecar 95 B / index 1,629 B；https://github.com/Moore-king/OKWW-GB/releases/tag/v4.0.2.01
  API latest 四资产 size+sha256 digest 与本地逐个相等；refs API master `ec7b8e9`、tag `3f8ec17`。
- 镜像 `sync_mirrors.py`：master+tag 推 CNB/AtomGit、四资产传两镜像 stable 全 `[OK]`；三源独立复核 PASS（不复用 sync 输出）：
  GitHub API latest 四资产 size+digest 本地相等；CNB/AtomGit stable `.01` 四资产 size 相等；两镜像 index(1,629 B)/sidecar(95 B)
  下载逐字节等于本地；两镜像 share/update 全量流式 sha256 与本地相等（319,128,362 / 319,125,632 B）；
  CNB/AtomGit ls-remote 与 GitHub API 三源 master `ec7b8e9`、tag `3f8ec17` 一致。
- 故障与处理：git push 首次 Empty reply / CONNECT tunnel 502（本地代理 9443 抖动）；`-c http.version=HTTP/1.1 -c http.proxy=http://127.0.0.1:9443`
  后 master 重试成功、tag 推送成功；API 复核正常。
- 状态：dist 只留 `.01` 四文件；归档 `.00` 在 `归档/OKWW-GB_v4.0.2.00_本地旧构建/`；**待确认清理候选（未动）**：
  `归档/OKWW-GB_v4.0.1.15_本地旧构建/`（归档现 `.15`/`.16`/`.00`，按只留最近 2 个 `.15` 超期）；`check_release_ready` 干净树 40/40；未实机验证。

2026-12-27 21:15 v4.0.2.01 补丁（按官方 Release 说明对齐 v1.2.3 口径；待审核）：
- 维护者贴上游 GitHub Release：tag `v1.2.3` / commit `609c2b8`「PC 端 WGC + PostMessage 兼容性与选骰稳定性修复」4 点。逐条对代码核对全已落码：
  ① 校准 3D 骰子点击中心与按压时长（DICE_ROW_Y 0.45→0.462，选骰按压 20ms→50ms/补点 65ms，两次补点微调纵坐标 0.470→0.452）；
  ② 残局（<6 颗）回合得分不误清零（仅整盘 >=6 颗首掷触发去重，_joined_mid_turn 含 ANIMATION_WAIT）；
  ③ 顶部淡出旧「当前未选中任何得分组合」提示不误杀正常选骰（score_rose_cleanly）；
  ④ 空选（0 颗）也拦截盲目结算 + `[选骰安全拦截]` 日志输出实测分/目标分。
- 文档按官方 4 点重写：CHANGELOG v4.0.2.01 cube 条（补 tag v1.2.3 / commit 609c2b8）、README 当前行、release-notes/v4.0.2.01.md、
  OKWWGB-vs-upstream v4.0.2.01 条；提交 `3f8ec17`。
- 因包内 CHANGELOG.md 改动再次同号重建 `.01`：share 319,128,362 B sha256 `6e1d1798…` + sidecar 95 B；update 319,125,632 B sha256 `741e4e74…`；
  index 1,629 B；zip 实测 CHANGELOG 含 `609c2b8` / `0.470→0.452` / `20ms 提升至 **50ms**`，cube 1.2.3 无 updater。
- 验证：四套 E2E（重建 .01 包）全 PASS（upgrade `.00→.01` ranged+full `hard_diffs=0 soft_diffs=5`）；单测 210 不变（上一轮全过）；
  `check_release_ready` 40/40；仍未推送/未打 tag/未发 Release/未动镜像。

2026-12-27 21:10 v4.0.2.01 补丁（同版本重建待审核）：内置 ok_cube_duel 升 v1.2.3（作者 20:5x 更新）+ 云游戏文案/NOTICE
- 维护者 21:04 发来 ok-cube-duel-1.2.3.zip；对比本地适配版 v1.2.2：上游 1.2.3 zip 42 文件（重新带入 plugin_updater.py、缺 LICENSE），
  变更 CubeDuelBattleTask.py / manifest.json / vision/actuator.py / vision/regions.py / README；`.01` 从未推送/发布（远端 master 仍 835143a），
  故同号重建 `.01` 不另升 `.02`。
- 本地仓 `ok-cube-duel`：基线 `a764ac3`（上游 1.2.3 原样）+ 适配 `0fe8f9b`（删 plugin_updater.py + 两处 install_updater_ui、保留 MIT LICENSE、README 适配说明 v1.2.3）；
  内置副本同步 42 文件 `diff -rq` 零差异（OKWW 提交 `7073683`）；默认关不变。
- 上游 1.2.3 变化：CubeDuelBattleTask — 中途接管 `_joined_mid_turn` 含 ANIMATION_WAIT；首投清零加 `len(active_dice) >= 6`；
  补点重试按 3D 骰子命中区改 Y=0.470/0.452 + `down_time=0.065/0.05`；0 骰 SETTLE / REROLL 未验证时安全拦截；
  去掉「未选中」hint 拒绝（`score_rose_cleanly` 分数干净上涨时不信过期 toast）；vision/actuator click_norm/select_dice 加 `down_time`（旧 click_relative 抛 TypeError 时退回旧签名）；
  vision/regions DICE_ROW_Y 0.45→0.462；manifest 1.2.3。
- 文档：CHANGELOG v4.0.2.01 / README 当前行 / NOTICE（cube 1.2.3）/ PACKAGE / vs-upstream v4.0.2.01 条 / release-notes v4.0.2.01（加 cube 1.2.3 条）；
  DEVLOG / 工作流程状态块 / 历史复盘 §41 / 记忆。
- 验证（全量重跑）：单测 210 全过（54+135+21）；compileall / sync_framework --check / check_runtime_deps / check_version 通过；四套 E2E（重建 .01 包）全 PASS
  （upgrade --old-zip 归档/.00 ranged+full hard_diffs=0 soft_diffs=5）；zip 内实测：cube manifest 1.2.3、包内 41 cube 文件、无 plugin_updater、
  新逻辑标记全在、NOTICE/CHANGELOG 1.2.3、相对 .00 9 文件内容变、文件集合零增删；share/update 与 .00 同文件集合。
- 重建（覆盖旧 .01 未发布产物）：share 319,128,112 B sha256 `fe77c854…` + sidecar 95 B；update 319,125,382 B sha256 `a7d3e99c…`；index 1,308 B。
- 未推送/未打 tag/未发 Release/未动镜像；清理候选（归档/.15 超期）未动。

2026-12-27 18:05 v4.0.2.01 修订位（云游戏入口文案去掉「需要 Win11」+ 包内 NOTICE 修正版入包；待维护者审核）：
- 维护者 17:55 指出设备下拉「浏览器 · 云游戏(需要Win11并安装Chrome或Edge)」表述有误（Win10/11 都可用）。
  核实：文案来自上游官方 v4.0.2 config.py `browser.nick` 原文；默认 `capture='webrtc'`，`update_browser_device` /
  `start_browser` 的 WGC 门禁仅对非 webrtc 生效（`WGC_NO_BORDER_MIN_BUILD=20348` 只卡 wgc 模式），Win10/Win11 均可用。
- 改动：`config.py` `browser.nick` →「云游戏(Win10/11 可用，需安装Chrome或Edge)」；版本行 `v4.0.2.00`→`v4.0.2.01`
  （working/config.py、app.json、tools/host_patches/files/config.py、E2E 三脚本默认包名）；host_patches manifest config.py
  `patched_sha1` `e080fc01…`→`e8baa43a…`（note 补记）；19 条补丁副本/哈希校验全过。
- 文档：CHANGELOG v4.0.2.01、README 当前行、docs/release-notes/v4.0.2.01.md、OKWWGB-vs-upstream 头+v4.0.2.01 条、PACKAGE 示例；
  上轮修正的 NOTICE.md（基线 v4.0.2 / coco 3.0.4 / cube 1.2.2）随 `.01` 正式入包（`.00` 包内旧文本问题就此收口）。
- 验证：单测 210（宿主 54 + 插件 135 + 工坊 21）全过；`compileall`/`sync_framework --check`/`check_runtime_deps`/`check_version` 通过；
  E2E isolated_host 增 `browser_device` 快照 + 断言（`capture=webrtc`、nick 无 Win11、含 Chrome/Edge）PASS；
  switch_persist PASS；updater_local PASS；upgrade `.00`→`.01` ranged+full `hard_diffs=0 soft_diffs=5` PASS；
  zip 内实测 config `v4.0.2.01` / 新 nick（旧文案不在）/ app.json `.01` / NOTICE 新文本（旧 `3.0.2`/`1.2.1` 不在）/ cube 1.2.2 无 updater / coco 3.0.4；
  share 与 `.00` 文件集合零增删。
- 构建：share `OKWW-GB_v4.0.2.01_share.zip` 319,127,413 B sha256 `2489408b…` + sidecar 95 B；update `OKWW-GB_v4.0.2.01_update.zip`
  319,124,683 B sha256 `c9922c86…`；index 745 B（deltas []，full 指向 `.01` update）。
- 归档：`.00` 三文件移入 `归档/OKWW-GB_v4.0.2.00_本地旧构建/`；dist 只留 `.01` 四文件；**新清理候选（未动）**：`归档/OKWW-GB_v4.0.1.15_本地旧构建/`
  （归档现 `.15`/`.16`/`.00`，按只留最近 2 个 `.15` 超期）。
- 本地提交：`a7ad323`（.01 文案+版本+文档）+ `c0c7107`（E2E 断言）；未推送/未打 tag/未发 Release/未动镜像。

2026-12-27 15:45 v4.0.2.00 发版轮（维护者 15:43「审核通过」）：
- 推送：OKWW-GB master `984c0b9`；tag `v4.0.2.00` → `7cad525`（构建提交）；插件仓文档 `4a4b9cd`（总账注明随 v4.0.2.00 内置）。
- `publish_release.py --tag v4.0.2.00 --yes` 成功：https://github.com/Moore-king/OKWW-GB/releases/tag/v4.0.2.00 四资产
  share 319,127,008 B `86e77a7e…` / update 319,124,278 B `a88ed7fd…` / sidecar 95 B / index 1,988 B；API latest 四资产 size+sha256 digest 与本地逐个相等。
- 镜像 `sync_mirrors.py`：master+tag 推 CNB/AtomGit、四资产传两镜像 stable 全 `[OK]`；三源独立复核 PASS（不复用 sync 输出）：
  GitHub API latest 四资产 size+digest 本地相等；CNB/AtomGit stable `.00` 四资产 size 相等；两镜像 index(1,988 B)/sidecar(95 B) 下载逐字节等于本地；
  两镜像 share/update 全量流式 sha256 与本地相等（319,127,008 / 319,124,278 B）；ls-remote 三源 master `984c0b9`、tag `7cad525` 一致。
- 文档整理：`开发者工作流程.md` 状态块改已发布、§2.1 一页改动记录更新到 v4.0.2.00（基线 v4.0.2、18 上游改动/328 自有跟踪、restore、cube v1.2.2、
  ok_coco_battle v3.0.4 + 指向插件 `适配改动总账.md`）、索引增 §38；本文件发版记录；`OKWWGB-vs-upstream.md` 补发布状态/哈希；
  历史复盘 §38；插件总账 `4a4b9cd` 注明随 v4.0.2.00 内置并同步内置副本。`check_release_ready` 干净树 40/40、四仓干净。

2026-12-27 15:05 v4.0.2.00（同步官方 ok-ww v4.0.2）+ 内置 ok_cube_duel v1.2.2（待维护者审核）：
- 维护者 14:51：ok-ww 官方更新 v4.0.2 开始同步；ok-cube-duel 作者更新 v1.2.2 记得更新；coco-ww v4.0.11 更新内容再检查 ok_coco_battle；另「可以」确认清理候选。
- 清理执行（SHFileOperationW 回收站 rc=0 aborted=0）：`归档/OKWW-GB_v4.0.1.13_本地旧构建/`（3 文件）与 `ok_coco_battle/dist/ok_coco_battle-3.0.0.zip(+sha)` 已回收，复核不存在；归档剩 .14/.15，插件 dist 剩 3.0.1/3.0.2/3.0.4。
- ok_cube_duel v1.2.2：工作区本地仓 `ok-cube-duel` 基线 `3014367`（上游 zip 原样）+ 适配 `1362cbe`（删 `plugin_updater.py`/`install_updater_ui`、补 MIT LICENSE、README 适配说明 v1.2.2）→ 同步 OKWW-GB 内置 42 文件 `diff -rq` 零差异，提交 `1208132`。
- ok_coco_battle v3.0.4 复核：无新改动（coco-ww src 自 02:10 未变；sync_upstream 152/142：clean 107 / adapted 21 / skipped 24 / new 0 / mirror-only 0），镜像/内置与插件仓一致，无需升版。
- 官方 v4.0.2 同步：`upgrade_from_zip.py --apply`（新增 0 / 变更 36 / 删除 365=未跟踪 __pycache__；提交 `7d3c64f`）；3 个补丁冲突人工三方合并（git merge-file 零冲突）：
  `config.py`（官方仅版本行；GB 段全保留，发行态 `v4.0.2.00`，patched_sha1 `e080fc01…`，base `7bbd1f84…`）；
  `src/task/BaseCombatTask.py`（官方协奏环低分辨率缩放 `CON_REFERENCE_HEIGHT=63` + GB 按类名兜底，`a4e77c25…`）；
  `src/task/DailyTask.py`（官方七日签到/电台/月卡 + GB COCO 接管兜底，`2e521ea2…`）；其余 16 条自动重打；19 条 patch 副本与 working 零差异、`patched_sha1` 全过。
  上游改动 22 文件（AutoLoginTask/BaseWWTask/CultivationTask/DomainTask/EchoBoxMixin/MultiAccount*/ok/__init__/child_session/ok pyd/window 等），对照上一发布版无删除/无计划外新增。
- `stealth/restore/` 14 文件按官方 v4.0.2 zip 原版 LF 归一重建（旧档停在 v3.8.37；重建后逐文件与 zip 归一零差异）。
- 版本 .00：working/config.py、app.json、host_patches files/config.py、E2E 默认 zip/last_version 改 `v4.0.2.00/.00`；CHANGELOG/README/NOTICE（基线 v4.0.2、cube v1.2.2）/PACKAGE/vs-upstream/release-notes/v4.0.2.00.md。
- 验证（全量）：`compileall` / `check_runtime_deps` / `sync_framework --check` / `check_version` 通过；宿主 54 + 插件 135 + 工坊 21 = **210** 全过；
  四套 E2E（用 `.00` 新包）全 PASS：isolated_host（四内置插件 + 默认关 + keybar 新层级代码）、plugin_switch_persist、updater_local、
  upgrade_old_release `--old-zip dist/OKWW-GB_v4.0.1.16_share.zip` ranged+full 双路径 `hard_diffs=0 soft_diffs=5`；
  `check_release_ready` 干净树 **40/40**（临时 --allow-dirty 39/39）；zip 内实测：config/app.json `v4.0.2.00`、cube manifest 1.2.2 且无 `plugin_updater`、
  BaseCombatTask/DailyTask 合并标记（`CON_REFERENCE_HEIGHT` + `get_task_by_class_name`；`_check_in_days` + `farm_echo_task`）、restore config 为官方 v4.0.2、NOTICE 基线 v4.0.2。
- 构建：share `OKWW-GB_v4.0.2.00_share.zip` 319,127,008 B sha256 `86e77a7e…` + sidecar 95 B；update `OKWW-GB_v4.0.2.00_update.zip`
  319,124,278 B sha256 `a88ed7fd…`；index 1,988 B；share 7671 文件 / 更新清单 7615 条（与 .16 零增删文件）。
- 归档：`.16` 三文件移入 `归档/OKWW-GB_v4.0.1.16_本地旧构建/`；`dist/` 只留 `.00` 四文件。待确认清理候选（未动）：`归档/OKWW-GB_v4.0.1.14_本地旧构建/`（归档现 .14/.15/.16，按只留最近 2 个 `.14` 超期）。
- 提交：本地 `1208132`（cube v1.2.2）→ `7d3c64f`（upgrade v4.0.1.16→v4.0.2.00）→ `7cad525`（v4.0.2.00 文档/restore/E2E 版本）→ 本轮文档提交；未推送/未打 tag/未发布。

2026-12-27 02:40 v4.0.1.16 / ok_coco_battle v3.0.4 发版轮（维护者 02:34「破例审核通过」）：
- 推送：ok_coco_battle main f898832（发版后文档 `4122063` 总账标已发布）；OKWW-GB master `a948649`（构建提交 `e76352d`）。
- 插件 Release：tag `v3.0.4`→`f898832`；REST 建 Release「ok_coco_battle v3.0.4」https://github.com/Moore-king/ok_coco_battle/releases/tag/v3.0.4
  资产 `ok_coco_battle-3.0.4.zip` 977,414 B sha256 `ed7805dc…` + sidecar 90 B；API latest 复核 tag/size/digest 全等本地。
- OKWW-GB Release：tag `v4.0.1.16`→`e76352d`；`publish_release.py --tag v4.0.1.16 --yes` 成功
  https://github.com/Moore-king/OKWW-GB/releases/tag/v4.0.1.16 四资产 share 319,115,186 B `82172295…` / update 319,112,455 B `aebde4e7…` /
  sidecar 95 B / index 1,884 B；API latest 四资产 size+sha256 digest 与本地逐个相等。
- 镜像 `sync_mirrors.py`：master+tag 推 CNB/AtomGit、四资产传两镜像 stable 全 `[OK]`；三源独立复核 PASS（不复用 sync 输出）：
  GitHub API latest 两仓 tag/资产 size+digest 本地相等；CNB/AtomGit stable `.16` 四资产 size 相等；两镜像下载 index/sidecar 逐字节等于本地；
  两镜像 share/update 全量流式 sha256 与本地相等（319,115,186 / 319,112,455 B）；ls-remote 三源 master `a948649`、tag `e76352d` 一致。
- 归档：`.15` 三文件移入 `归档/OKWW-GB_v4.0.1.15_本地旧构建/`；`dist/` 只留 `.16` 四文件。待确认清理候选（未动）：
  `归档/OKWW-GB_v4.0.1.13_本地旧构建/`（归档现 `.13`/`.14`/`.15`）、`ok_coco_battle/dist/ok_coco_battle-3.0.0.zip(+sha)`（dist 现 3.0.0/3.0.1/3.0.2/3.0.4）。
- 文档：`OKWWGB-vs-upstream.md` 补 v4.0.1.16 发布状态/哈希；`开发者工作流程.md` 状态块改已发布、§13b 补「随上游 coco-ww 更新（每轮照做）」流程、
  索引增 §35.1/§36；历史复盘 §36；插件总账标 v3.0.4 已发布并同步内置副本；`check_release_ready` 40/40、四仓干净。

2026-12-27 02:26 v4.0.1.16 / ok_coco_battle v3.0.4 上游同步补丁（待维护者审核，包已重建）：
- 维护者 02:19 告知工作区 `工作区/coco-ww` 已自动更新：`logs/update.log` `v2.0.10 -> v4.0.11: replace 26`，`config.py` v4.0.11。
- 插件仓 `f898832`：`src/` 143→152 py：新增 9 文件（`gacha/*` 5 + `gui/GachaForecast/GachaManual/GachaPanel/OtherTab` 4，上游「其他 → 抽卡记录」页）
  不镜像 → `tools/sync_upstream.py` `NOT_MIRRORED` 15→24；上游改动 3 文件采纳：`keybar/bar.py`（后台显示/层级 `on_screen`/`layer`/`_place` 用 `hwnd`）、
  `keybar/watch.py`（移除 `_start` 提前读 `_in_team`，保留「重启」文案适配）、`recorder/RecorderTab.py`（`addSpacing(12)`）；
  `tests/test_keybar.py` 跟进上游 +`LayerTest` 3 项 → keybar 61→64；插件单测 132→**135**；
  文档 CHANGELOG 3.0.4 / README / 总账 §2.5·§2.14·§3 / 上游同步与宿主适配 / manifest 3.0.4；上游复测 152/142：clean 107 / adapted 21 / skipped 24 / new 0 / mirror-only 0。
  查上游 issues：#16（open/Backlog，Gemini 审计）仍列 `MacroKit.release_attack()` 漏抬键、`Rebecca`/`Lucy` 裸 except 吞脱战、`click_liberation` 缺 break 等；
  上游无「工坊整圈 skip_combat_check 无收手检测」兜底，v3.0.3 框架兜底保留。
- OKWW-GB `e76352d`：内置副本同步 3 源文件 + 插件文档/manifest（`diff -rq` 零差异）；CHANGELOG/README/NOTICE/PACKAGE/vs-upstream/v3.0.16 release-notes 更新为 v3.0.4 与上游同步说明。
- 验证：宿主 54 + 插件 135 + 工坊 21 = **210 全过**；四套 E2E 用重建包全 PASS（isolated_host keybar 创建/配置/停用 + AxisRecorder 默认关；switch；updater；
  upgrade .15→.16 ranged+full `hard_diffs=0 soft_diffs=5`）；`compileall` / `check_version` / `sync_framework --check` 通过。
- 重建：share `OKWW-GB_v4.0.1.16_share.zip` 319,115,186 B sha256 `82172295…` + sidecar 95 B；update 319,112,455 B sha256 `aebde4e7…`；index 1,884 B；dist .15+.16。

2026-12-27 01:56 v4.0.1.16 / ok_coco_battle v3.0.3（发行包默认关「跑轴记录」+ 工坊宏无怪兜底，待维护者审核）：
- 维护者 12-26 指示：① 截图三开关（跑轴记录 / 命运博弈自动对局 / 云鸣潮视角锁）「发行包里都要是关的」；
  ② 群友反馈工坊轴打完还在攻击 / 打一半停手再打（怀疑 okcocobattle）。
- 插件仓 v3.0.3 本地提交 `a123e85` + 上游同步复测文档 `3235e4b`（未推送）：`AxisRecorderTask.default_config['_enabled']=False`；
  `CombatCheck` enemy_visible / _tick_macro_enemy_guard / _mark_macro_no_enemy_idle / abort_macro_no_enemy；
  `BaseCombatTask` idle 等下一波/结算(fight_over, HUD 8s) + stop_after_fight 按键前兜底；
  `BaseChar.perform` idle 跳过；`TowerTask/WastesTask combat_loop` 等下一波；新测 `tests/test_macro_enemy_guard.py` 24 项
  → 插件单测 132 项；文档 CHANGELOG/README/总账 §2.13+§3/上游同步与宿主适配/manifest 3.0.3。
- OKWW-GB 本地提交 `c53db97`：内置副本 6 源文件 + 插件文档/manifest 同步（diff -rq 零差异）；`e2e_isolated_host.py`
  增 `coco_task_info` 快照与 AxisRecorderTask 默认关断言；版本 .15→.16（working/config.py、app.json、
  host_patches files/config.py + manifest patched_sha1 `98666660…`）；E2E 脚本默认包名/last_version 改 .16；
  CHANGELOG/README/NOTICE/PACKAGE/vs-upstream/release-notes/v4.0.1.16.md 同步；`tools/sync_upstream.py` 复测：
  上游 143/镜像 142：clean 107 / adapted 21（新增 TowerTask、WastesTask 进入 adapted；upstream-new 0 / mirror-only 0），
  总账 §3 与上游同步文档基线同步。
- 验证：宿主单测 54 + 插件 132 + 工坊 21 = **207 全过**；`compileall` / `check_version` / `sync_framework --check` 通过；
  四套 E2E 全 PASS（isolated_host 新断言 AxisRecorderTask enabled=false/cfg_enabled=false；plugin_switch_persist；
  updater_local；upgrade_old_release .15→.16 ranged+full 双路径 hard_diffs=0 soft_diffs=5）。
- 构建：share 7671 文件 / update 清单 7615 条（与 .15 文件集合零增删）；share `OKWW-GB_v4.0.1.16_share.zip` 319,113,098 B
  sha256 `83f7bc49…` + sidecar 95 B；update `OKWW-GB_v4.0.1.16_update.zip` 319,110,367 B sha256 `7412822e…`；
  index 1,597 B。dist 现有 .15（share/sha/update）与 .16（share/sha/update）+ index；未推送、未发 Release、未动镜像。

2026-12-26 19:50 v4.0.1.15 发版轮（维护者 19:40「审核通过」）：
- 维护者确认：归档 `.14` + 归档 `.12` 送回收站 + `.workbuddy/tmp/rplugins/` 打包回收；`编辑` 按钮语义为上游原生
  任务源码编辑入口（按 `task.is_custom` 显示，插件任务均为 True），维护者「不管了」不改。
- tag `v4.0.1.15` → `e18e518`（已推 origin）；`publish_release.py --tag v4.0.1.15 --yes` 成功：
  https://github.com/Moore-king/OKWW-GB/releases/tag/v4.0.1.15 四资产 share 319,107,894 B `00b6cd30…` /
  update 319,105,163 B `5fdcfe3a…` / sidecar 95 B / index 1,629 B；GitHub API latest 四资产 size+sha256 digest 与本地相等。
- 镜像 `sync_mirrors.py`：master+tag 推 CNB/AtomGit、四资产传两镜像 stable 全 [OK]；三源独立复核 PASS：CNB/AtomGit
  四资产 API size 相等、index/sidecar 下载逐字节一致、share/update zip 全量流式 sha256 与本地相等、ls-remote master/tag 一致。
- 归档/清理：`.14`（share/sha/update）移入 `归档/OKWW-GB_v4.0.1.14_本地旧构建/`；`归档/OKWW-GB_v4.0.1.12_本地旧构建/`
  与 `.workbuddy/tmp/okww_temp_residue_2026-12-26.zip`（rplugins 121 文件 2.7 MB 集合包）经 `SHFileOperationW`
  送回收站（rc=0 aborted=False），原件 rplugins 已删；`dist/` 只留 `.15`（share/sha/update）+ index。
- 文档：`docs/OKWWGB-vs-upstream.md` 补发布状态、更新清单 7615 条、§三 254 计数、§七核对清单口径；工作流程手册整理
  （状态块/§2 表/§5 旧口径）；历史复盘 §34。`check_release_ready` 40/40、四仓干净。

2026-12-26 19:21 v4.0.1.15 接手复核补记（待维护者审核，包已重建）：
- 独立复跑：单测 183（宿主 54 + 插件 108 + 工坊 21）、四套 E2E、`check_release_ready` 40/40 全过；share 包 7668 文件与工作树逐字节一致（仅 app.json/stealth.json/Basic Options 属用户态净化、pyappify-package.json 构建时生成）；14→15 zip 对比仅新增两插件目录；上游基线 18 改 / 0 缺 / 328 自有跟踪复核一致。
- 补漏（仅文档，不改代码）：NOTICE 第二节内置插件清单补记两个第三方插件（MIT/默认关）；总账 release-notes 计数 34→35；manifest 两条 note 补 v15 记录；重建 .15 双包 + sidecar + index（旧 .15 zip 作废）；文档提交后重新跑四套 E2E。
2026-12-26 18:40 v4.0.1.15（新增两个内置第三方插件，待维护者审核）：
- 工作区新建本地仓 `ok-cube-duel`（上游 v1.2.1 基线提交 0e25981 + 适配提交 cbae699）、`ok-cloud-pointer-lock`（基线 67dd4ec + 适配 8299a05）；均无远端、不推 GitHub。
- 适配：删 `plugin_updater.py` 与 `install_updater_ui()` 接线；云插件默认关（`_enabled=False` + 桥接初始 `fake`）；按上游仓库补 MIT `LICENSE`；README 顶部加「OKWW-GB 适配版说明」。
- 同步内置副本 `working/ok_import/ok_cube_duel`（42 文件）/`ok_cloud_pointer_lock`（4 文件）并 `git add -f`；与本地仓逐文件零差异。
- 关于页「相关项目」加两条上游地址；host_patches files 副本同步 + patched_sha1 重算（config.py `673411f7…`、AboutTab `dda405ca…`）；`e2e_isolated_host.py` 四插件断言 + 新插件默认关闭/无自更新检查；`test_about_links.py` 加两条 URL。
- 版本行 .14→.15：config.py / app.json / CHANGELOG / README / NOTICE / PACKAGE / 总账 / release-notes。
2026-12-26 17:30 v4.0.1.14 / ok_coco_battle v3.0.2 / ok-team-workshop-GB v1.3.1 发版轮（维护者 17:20「审核通过」）：
- 三仓 tag + GitHub Release：OKWW-GB tag v4.0.1.14→d44533d（文档/master 1f14e8f）四资产 share 318,495,569 B
  `1dee2642…` / update 318,492,839 B `7af3a596…` / sidecar 95 B / index 3,777 B；ok_coco_battle v3.0.2→ec5e89c
  zip 966,933 B `ce57eaa3…`+sha；ok-team-workshop-GB v1.3.1→21a37a3 zip 270,671 B `4783900d…`+sha。
- OKWW 镜像 CNB/AtomGit stable 四资产上传成功；三源独立复核 PASS：GitHub latest 三仓版本/资产 size+digest/refs 全对；
  CNB/AtomGit stable 四资产 size、index/sidecar 与本地逐字节一致、ls-remote master=1f14e8f / tag=d44533d。
- dist/归档：`.13` 旧构建（share/sha/update）移入 `归档/OKWW-GB_v4.0.1.13_本地旧构建/`，`dist/` 只留 `.14`+index+sha；
  待确认清理候选（未动）：`归档/.11`、coco dist 2.8.0、工坊 dist 1.2.8。
- 文档：插件总账改「已发布」；check_release_ready 干净树 40/40。

2026-12-26 v4.0.1.14（刷 4C「重新挑战」点击被吞后复核重试；内置 ok_coco_battle v3.0.2）：
- 16:40 增补（同属 v4.0.1.14 待审核，维护者 16:48 指示）：
  ① 跑轴复盘「删除本局…」：跑轴记录原本无删除 UI（只有 ⋯→清空导出原图 清 export/）；插件根 `AxisRecorderTab.py`
  继承镜像页、在 more_menu 的 clear_action 前插 `QAction('删除本局…')`（load 后按有无当前局启用；确认框写明时间/队伍；
  run.end is None 且 _recording() 时拒删；删后 refresh）；`coco_src/run_cleanup.py` 的 `run_related_files` 收 `.jsonl`+
  `.media`+`.media.idx`+`.game.json`(+`.video.json`)，`delete_run` 校验记录目录/文件名后调 `recycle_paths`
  （Win32 `SHFileOperationW` FOF_ALLOWUNDO|NOCONFIRMATION|SILENT|NOERRORUI → 回收站可还原）；导入包最后一局连包回收；
  新测 `tests/test_run_cleanup.py` 8 项；维护者机 logs/axis_runs 现有 3 局（155913/160034/160552，12 文件）已按指示
  移入回收站（`_tab_prefs.json` 保留）。
  ② 宿主 `src/task/DailyTask.py`：coco 提供者接管后 `get_task_by_class(宿主 FarmEchoTask)` 返回 None →
  附加任务「Teleport and Farm 4C Echo」的 validate/run 会 AttributeError；加 `farm_echo_task()` 类名兜底 +
  `run_farm_echo_task()`（info 共享/还原同 run_task_by_class），validate 容忍 None；host_patches 第 18 条（manifest 19 条 =
  18 上游文件 + GalGameTask 保留）；新测 `tools/tests/test_daily_farm_echo_lookup.py` 6 项。
  ③ 审计确认：上游 coco-ww 最新 release v2.0.10（2026-12-23）== 工作区副本；sync_upstream 143/142：
  109 clean + 19 adapted + 15 skipped + 0 upstream-new/mirror-only；角色 66 个镜像文件齐全（宿主 61 全是子集）；
  自动战斗触发器 / 刷4C / 深塔 / 矩阵 / 海墟 走 coco 引擎；宿主 TacetTask(无音区)/NightmareNestTask/CultivationTask/
  DomainTask/FarmMapTask 仍走宿主 ok-ww BaseCombatTask.combat_once + 宿主角色 perform()（非 coco），向维护者如实说明；
  工坊 `ok-team-workshop-GB` 本地 main 补上 `origin/main` upstream 跟踪。
- 17:05 增补（同属 v4.0.1.14 待审核，维护者 17:06 实机反馈）：首页关悬浮按键框 → 游戏内关了、设置页「游戏」仍开着，
  重启后才关。定位：两处同读 Basic Options（HomeTab._keybar_basic_options），写盘正常；宿主设置页 SwitchEditor/
  DropDownEditor 仅建页时 update_value() 读一次 config、Config.__setitem__ 无监听回调 → 已建控件显示旧值。
  修（插件桥接层，不改宿主/镜像）：新增 coco_src/keybar_settings.py —— find_setting_widgets 遍历 SettingsPage.sections
  的 config_widget_by_key；sync_setting_widgets 取 og.main_window.setting_tab（LazyPage.is_built()=False 直接返回，不强制建页），
  对控件 update_value() 后 value_changed.emit(当前值) 触发 ConfigForm.__apply_sub_config_visibility 刷新「按键框位置」子项；
  异常全吞记 debug。HomeTab._on_keybar_toggle / _on_keybar_place 末尾调 _sync_keybar_setting(key)。新测
  tests/test_keybar_settings_sync.py 5 项（含静态核对两处调用）；内置插件 166→167 文件。
- 16:05 增补（维护者反馈，同属 v4.0.1.14 待审核）：
  ① 自动拾取开启后自动关掉（日志包 Time Tracker-log-20261226-155749，v4.0.1.14 实测）：任务页连弹
  `'NoneType' object has no attribute 'check_abyss_start'`，`AutoPickTask.run` 里
  `get_task_by_class(宿主 AutoCombatTask)` 因战斗提供者替换（换成 coco_src.combat_tasks.AutoCombatTask）返回 None，
  触发器抛异常被 TaskExecutor disable（AutoPickTask.json `_enabled` 变 false）。修：`AutoPickTask.combat_task()`
  加 `executor.get_task_by_class_name('AutoCombatTask')` 兜底 + `_check_abyss_start(combat, has_f)` 容忍 None；
  `BaseCombatTask.switch_healer_enabled` 同处加按类名兜底；两文件登记 host_patches（manifest 16→18 条）；
  新测 `tools/tests/test_autopick_combat_lookup.py` 5 项。
  ② 悬浮按键框开关两处不一致/重启失效：探针实测首页卡片与设置页共用同一 Basic Options 对象、改值 1~2s 内同步、
  点卡片能写盘；真因是重启时宿主 OK 初始化先建 Basic Options Config（default 无插件键）→ verify_config 丢掉
  「悬浮按键框/按键框位置」并覆盖文件 → 插件加载后按默认（关/上方）注册回去。修：`ok/util/GlobalConfig.py`
  `register_basic_options` 建 Config 前 `_keep_saved_plugin_basic_options()` 把已保存但不在宿主默认里的键按保存值
  并进默认（先 hidden 占位，插件 add_settings 覆盖为正式元数据）；新测 `tools/tests/test_basic_options_persist.py` 5 项。
  补记：GlobalConfig.__init__（config.py global_configs 路径，Basic Options Config 实际在这里建）同样先调保留逻辑，
  否则真实启动仍丢（首版只放 register_basic_options 未覆盖真实路径，隔离探针抓到 raw_disk=False）；
  ③`build_share_zip.py`：share 包 `configs/Basic Options.json` 改写为 `{}`（开发机个人设置不随包带出——本次开发机测试后
  `按键框位置=下方` 被带进包，e2e_isolated_host 默认值断言失败抓到）。

- 群友反馈（12-26 13:27 日志包，app v4.0.1.10）：刷 4C 挂机 4 小时 12 分 / 477 场 / 258 声骸后任务面板
  报「重新挑战加载超时，已停止。」，画面停在「提示 / 确认离开（重新挑战｜确认）」弹窗。日志：440 次
  `left_click 重新挑战` 里 439 次 (1288/1289,1356)，03:51:40 那一次 OCR 框 (1289,1372)（截图实测左按钮
  bbox 941–1636 × 1304–1408 中心 1288,1356，点在按钮内但没生效——弹窗进场动画帧/丢点击）→ 120s
  `wait_in_team_and_world` 盲等超时 → `RealmRestartError` 按设计停任务；此后 6 小时日志里
  `find_one ['confirm_btn…'] too many 2` 刷屏是 Skip Dialog 触发器（AutoDialogTask，默认启用 0.5s）在
  确认弹窗上无限重试 click_skip_dialog_confirm，无害噪音（平时被 onetime 任务饿死）。
- 宿主 `src/task/FarmEchoTask.py` `restart_in_realm`：ESC 后 `settle_time=0.5` 等弹窗按钮框稳定再点；
  点后新 `rechallenge_click_result(clicked_at)` 宽限 3s 复核（loaded/dialog/加载中），dialog 则重新 OCR
  取框再点，最多 3 次、总 120s 封顶；弹窗始终在报「未能确认『重新挑战』按钮」（Could not verify…），
  加载超时才报「重新挑战加载超时」；host_patches manifest sha 重算（`c05a7274…`）。
- 插件 v3.0.2 `coco_src/combat_tasks.py`：`FarmEchoTask.wait_click_feature` 拦截
  `claim_cancel_button_hcenter_vcenter`+`relative_x=2`，点后 `rechallenge_click_verify()` 宽限 3s 复核，
  弹窗仍在则重取按钮框 `click_box(relative_x=2)` 再点（共 ≤3 次），弹窗消失/回队伍即交回镜像；不改
  src_mirror；manifest 3.0.2 / CHANGELOG / README / 总账 §2.10。
- 新单测：宿主 `tools/tests/test_farm_echo_restart.py` 6 项（stub 时钟+假任务，驱动真实
  `restart_in_realm`）；插件 `tests/test_combat_tasks.py` +5 → 24 项（假时钟+假任务驱动
  `rechallenge_click_verify` / `wait_click_feature` 分派）。
- 版本 bump：config.py/app.json/host_patches config 副本+sha/README/NOTICE/PACKAGE/总账/DEVLOG/
  release-notes/v4.0.1.14.md/E2E 默认包名与版本断言。
- 15:40 增补（同属 v4.0.1.14 待审核）：
  - About 页：`config.py` links github→Moore-king/OKWW-GB、去 discord、加 `qq_group` qm.qq.com/q/k7bwyq5zpe；
    `ok/ui/qt/about/AboutTab.py` `_other_projects` 精简为 ok-script / ok-script 应用模板 / ok-ww（原版）/
    ok_coco_battle / ok-team-workshop-GB / okwwgb-plugin-guide（新增 host_patches 第 15 条，manifest 16 条；
    config sha `b3626c23…`、AboutTab sha `88141590…`）；
  - 工坊 v1.3.1：「队伍创意工坊」弹窗被宿主 `Dialog._fit()` 按 `self._width` 重置回 440 宽（只剩三列+横向滚动条）
    → `TranslatedDialog(parent, width=...)` 宽度交给 `Dialog.__init__`（工坊 1100 六列；导出 520/导入 560/信息 560/
    详情 560/三按钮框 `box._width`）；新增 `tests/test_workshop_dialog_width.py` 3 项；
  - coco 插件 README 补上游链接 wk321425/coco-ww；内置副本同步；
  - 群友「悬浮按键框没显示」：截图显示首页「悬浮按键框·已关闭」开关未开（功能 v2.8.0 已整合，开关打开且游戏前台开打
    才显示；v4.0.1.13+ 自动战斗/刷4C 走 coco 引擎后也在覆盖范围）——无需改代码，回复口径见手册状态块。

2026-12-26 v4.0.1.13（自动战斗/刷4C 统一改用 COCO 战斗引擎；内置 ok_coco_battle v3.0.1、ok-team-workshop-GB v1.3.0）：
- 群友反馈整理（同日）：①插件任务页排版冗余——`ImportedTaskTab` 列 `group_name` 分组页签而导入任务
  `group_name == 插件 script_name`，在「全部/手动/触发任务」后重复出现「COCO 战斗与打本 3」；修在宿主
  `tasks_page.py` `_build_filters`（`imported_file_name` 页面 `groups={}`，host_patches 第 15 条）；
  ②刷4C 设置页仍有三个旧序号项「传送到第几个周常Boss/Boss挑战/特异梦魇」——coco-ww 已按 Boss 名字选，
  桥接层 `hide_legacy_serial_settings` 标 `config_type[key]={'hidden': True}` 隐藏，键保留给旧配置换算/外文兜底；
  ③任务页分区拉伸留大片空白「空那么多给谁呢」——`_layout_sections` 对 `imported_file_name` 页面按内容高度
  收紧各分区（`content_height+header+2`）且不设 stretch，空白由列尾 stretch 吸收；主任务页原布局不变；
- 上游同步/适配制度化（插件 v3.0.1）：`tools/sync_upstream.py`（clean/upstream-new/adapted/mirror-only，
  `--apply` 只写新增、adapted 人工三方合并）、`tests/test_host_contract.py` 5 项（宿主 API 契约冒烟，
  宿主升级 ok-ww 后先跑）、`tests/test_sync_upstream.py` 5 项、`docs/上游同步与宿主适配.md`；
  `tests/test_combat_tasks.py` 19 项（+2）；E2E 增任务页筛选/旧序号隐藏断言。
- 背景：群友用队伍工坊的 coco 队伍宏跑宿主「自动战斗/刷4C」报 `AttributeError: 'Anna' object has no attribute
  'ember_ready'`——宿主 ok-ww 的 Anna（pyre_ready/eclipse_ready/in_phantom）与 coco-ww 的 Anna
  （ember_ready/in_form/moon_ready）是两套角色实现；且宿主任务没有 coco 的 `fight_over`/`stop_at_result`
  结算页停手协议，宏会在结算页继续按键乱轴。逐方法补别名语义不等价，改为战斗统一由 coco 引擎执行。
- 宿主改动（均登记 host_patches，manifest sha 重算）：`ok/core/plugins.py` 新增战斗提供者注册表
  `register_combat_provider`/`unregister_combat_provider`/`get_combat_providers`（通用契约，不 import 插件）；
  `ok/core/task_manager.py` 新增 `_sync_combat_provider()`/`_active_combat_provider()`/
  `_restore_combat_provider_swaps()`/`_swap_combat_provider_tasks()`——provider 激活时把宿主原生
  `src.task.AutoCombatTask`(trigger)/`src.task.FarmEchoTask`(onetime) 在执行器列表里原地换成插件 coco 任务
  （类名同名，`-t 任务名` 与任务页序号不变），插件停用/卸载自动还原；每次先还原再应用，幂等。
- 插件 v3.0.0：`coco_src/combat_tasks.py`（包装类 + 独立配置 `CocoAutoCombatTask.json`/`CocoFarmEchoTask.json`
  + 首次从宿主旧配置迁移类型兼容键，旧文件不动）；`coco_src/__init__.py` 战斗层缺模块明确报错不再静默回退
  宿主 `src`（仅 Labels/scene/WWOneTimeTask/task_icons 白名单兜底）、新增本地桥接目录；
  `HomeTab._task()` 严格解析 coco 任务不再按类名回退宿主；`manifest.json` 注册两个 coco 战斗任务。
- 工坊 v1.2.8：`TeamCodeCompat.install(hooks=False)` 默认不再向宿主 `BaseCombatTask.load_chars` 注入导入
  队伍代码（工坊保留浏览/导入/编辑/校验/状态切换，队伍代码只由 coco 引擎加载）。
- 工坊 v1.2.9（主动防御，维护者 2026-12-26「非要出问题再改吗」）：新增 `TeamCodePrecheck.py`，导入队伍
  （工坊下载/本地 zip）确认前，用 coco 引擎真实加载路径 `_load_class_from_file` 干跑 3 个角色代码
  （`src`→`coco_src` 改写 + 类名 + `BaseChar` 继承校验，写临时目录用完即删，不碰 `custom_teams`/引擎缓存）；
  语法/缺模块/缺角色/类名/继承/空代码问题列出 `角色.py: 错误` 并弹「仍然导入/取消」确认；
  `coco_src` 未加载（插件停用）跳过不拦。从工坊 `_preview_and_import_archive` 进。
- 工坊 v1.3.0（静态属性预检）：`TeamCodePrecheck.static_self_attribute_issues` 用 AST 检查宏里读取的
  `self.<属性/方法>` 是否在类内或基类（BaseChar/原生角色/MacroKit）存在——类体成员、`self.x =` 赋值、
  基类源码实例属性与类成员算已定义；`setattr`/`__dict__`/`__getattr__` 动态属性按已定义（宁可漏报不误报）；
  每角色最多列 8 条 `静态检查：第 N 行读取了未定义的 self.x`，只让用户确认「仍然导入/取消」不阻断；静态检查
  自身异常记 `static_error` 不拦导入；用 `coco-ww-GB` 31 支真实队伍（186 py）实测零误报；单测 10→18 项。
- **本轮修复（群友实测）**：点讨伐强敌「海维夏」的「直接挑战」后界面一直停在素材获取首领列表页，
  `team_start_challenge` 10 秒超时报「传送到首领失败」。根因：「限时提前开放」首领点「直接挑战」会先弹
  「提前到达目标位置可能影响剧情体验，是否确认前往？」，宿主 v4.0.1.11 已在 `src/task/FarmEchoTask.py`
  修过，但 coco 镜像 v2.0.10 没有该逻辑——本轮把刷4C 换成 coco 引擎会回归。已在插件桥接层
  `coco_src/combat_tasks.py` 补回（不改 `src_mirror`）：剧情确认提示四项全中才点确认、讨伐强敌确认后
  直达副本不再点等级页/开启挑战、素材获取列表还开着时不误判地图/队伍特征；其它传送模式走上游原逻辑。
  群友补充「刚开始有，后面就没了」与机制一致：该分组在解锁传送点/卡池结束后消失，首领回到原地区。
- 测试：插件 `tests/test_combat_tasks.py` 17 项（新增 11 项提前开放处理）+ `test_keybar.py` 61 项 +
  `test_stealthfw.py` 29 项全过；隔离宿主 E2E 新增 provider 接管/旧配置迁移/名称别名/停用还原/启用再替换断言。

2026-12-25 v4.0.1.12（悬浮按键框设置补进设置页「游戏」；内置 ok_coco_battle v2.8.0）：
- 维护者反馈：ok_coco_battle 插件漏了原版 coco-ww 的设置页项（「悬浮按键框」开关 + 说明「战斗时在游戏画面上
  显示当前角色这一段按哪些键」+「按键框位置」下拉 上方/下方，位于设置页「游戏」分组）。核查：上游 coco-ww
  在 config.py 里 `from src.keybar import add_settings; add_key_bar_settings(basic_config_option)` 静态注册；
  我们的插件 v2.6.0 移植时把开关/位置放到首页卡片 + 插件自己的 `configs/HomeTab.json`（`Keybar Show`/
  `Keybar Place`），未注册进宿主 Basic Options，所以设置页里没有。
- 修复（插件 v2.8.0，不改宿主 config.py 文件）：`coco_src/__init__.py` 新增
  `register_keybar_basic_settings()`，插件加载时（TaskManager 初始化、主窗口/设置页构建前）在宿主已创建的
  `Basic Options` ConfigOption/Config 上调用上游 `add_settings`（分组 Game、`sub_configs {True:[PLACE]}`、
  PLACE drop_down 上方/下方）+ 补默认值（不覆盖用户值）；幂等（`_keybar_settings_added`），无宿主配置时
  安全返回 `no-global-config`/`no-basic-options`。插件停用/未加载时不注册。
- HomeTab：`_PluginKeyBarConfig` 改为直接读宿主 Basic Options（缺键兜底 默认 False/上方）；首页卡片 toggle /
  位置按钮读写 Basic Options 两键（与设置页同源）；`_read_legacy_keybar_config()` + `_migrate_legacy_keybar()`
  首次加载把旧 `HomeTab.json` 的 Keybar Show/Place 一次性迁移（Config.verify_config 按新默认自动丢弃旧键）。
- 测试：`tests/test_keybar.py` 新增 KeybarBasicSettingsTest 3 项（注册元数据/幂等保留用户值/无宿主安全）
  → 61 项全过；`tools/tests/e2e_isolated_host.py` keybar 断言迁移到 Basic Options（含真实
  `setting_tab.page()` 构建后 `悬浮按键框`/`按键框位置` 出现在控件表 + 元数据 group/desc/sub_configs/dropdown）。
- 版本 v4.0.1.12：config.py 版本行 + tools/host_patches/files 副本 + manifest config patched_sha1（1a362af6…）+
  app.json + E2E 默认包名；插件 manifest 2.8.0、CHANGELOG/README/docs（keybar适配说明/适配改动总账）；
  宿主 README/NOTICE/PACKAGE/总账/release-notes/v4.0.1.12.md 同步；内置 coco 163 文件 diff 零差异。

2026-12-25 v4.0.1.11（刷4C：限时提前开放首领弹窗/直达副本修复 + 设置页旧序号项兼容说明）：
- 维护者 16:18 反馈：选「限时提前开放」里的首领（战歌重奏 沙多里斯（划定时代之锚）/ 讨伐强敌 刻托）点
  「直接挑战」弹「提前到达目标位置可能影响剧情体验，是否确认前往？」后任务愣住/以为进了副本。
- 根因（用维护者 4 张 1920x1080 截图做模板匹配核对）：弹窗遮住列表页时 default_threshold=0.8 下
  fast_travel_custom 0.874 / remove_custom 0.875 / gray_teleport 0.836 / team_start_challenge 0.843
  全部误匹配（干净列表页 team_close 0.989、fast_travel 0.819、remove_custom 0.841 也会误匹配），
  BookSelect._click_hit 把弹窗页当成地图/队伍界面；进错分支后空等 wait_in_team_and_world 120s，
  异常后 handle_claim_button 又把弹窗左「取消」当领奖弹窗按 ESC 重试。
- 修复（对齐上游 PR #1962 思路，适配本仓按名字选 Boss）：
  FarmEchoTask._early_travel_confirm（claim_cancel 模板 + OCR 文案归一化 + 左取消右确认唯一 + 点前
  next_frame 重读）；_book_page_open（boss_proceed 0.9 挡住列表页误匹配）；wait_book_destination
  （story 先判→确认→继续等；讨伐强敌 in_team+in_realm 返回 DIRECT_REALM 等 120s；目标特征阈值 0.88）；
  BookSelect._click_hit 优先调用 task.wait_book_destination；teleport_to_configured_boss 识别
  DIRECT_REALM 直接返回 True；ok.po 加译文重编 mo 713 条；manifest FarmEcho/po/mo 3 条 sha 重算。
- 模拟探针 9 项通过（story→team、story→direct realm、无 story 直达、go→map、二次读不到不点、无关弹窗不点、
  取消/确认不唯一不点、其他模式回退、确认后无目标超时）；真实截图核对 OCR 框覆盖（文案 x0.314-0.672
  y0.469-0.494；按钮 x0.245-0.424 / 0.567-0.745 y0.604-0.667 均在 PR 框内）。
- 设置页文案：中文用户现在要么选指定 Boss、要么「否」手动进本，「传送到第几个…」用不上，加个注释。
- `FarmEchoTask.py` 三个旧序号配置说明（config_description，三处同一英文串）改为
  "Legacy fallback only: used when Boss name is empty (old configs / non-Chinese clients); Chinese clients pick the Boss by name above."
  → zh_CN "旧版兼容项：仅在未选 Boss 名时生效（旧配置迁移 / 外文客户端用）；中文客户端按上方 Boss 名选择即可，无需修改"；
  working + host_patches/files 同步；ok.po 改 msgid/msgstr；ok.mo 自写 CPython msgfmt 算法重编
  （先以旧 po 710 条子集验证与原 mo 字节一致；现 po 713 条，含此前 po 已加但未编入 mo 的
  Ascension Materials 等 2 条 + 本轮新日志译文 1 条）；manifest 三条 patched_sha1 重算；选 Boss 逻辑零改动。
- 版本行/文档/E2E 默认包名 .10→.11；构建与测试结果见当日 memory。
- 复查发现并修补同步工具缺口（2026-12-25 晚）：`upgrade_from_zip.py` 的 `PROTECTED_SUBPATHS` 只在
  「官方没有就删」的清理循环里生效，重铺阶段 `shutil.copytree/copy2` 仍会用官方同名文件覆盖我们的
  自带文件——`src/task/BookSelect.py`、`src/task/BossBook.py` 属自带（上游 zip 无此文件），一旦上游
  出同名文件就会静默丢失刷 4C 选 Boss 的修复。新增 `OURS_ONLY_SUBPATHS`：预览打印「自带文件警告」，
  apply 用 copytree `ignore` 回调 + 单文件分支跳过覆盖并打印「已保留自带文件」清单。
  验证：py_compile 通过；临时目录 copytree 模拟（自带文件保留、其它文件正常重铺、ignore 记录正确）；
  假根目录跑真实脚本 `--apply --no-backup --no-git` 全链路 7 项断言 PASS（BookSelect/BossBook 保留、
  其它文件更新、新文件落地、stealthfw 保留、告警与保留清单均打印）；仓库工作树未参与，临时目录已删。
  遗留观察（未改）：脚本末尾写 `working/configs/ui_config.json` 时不建父目录，configs 缺失的新树会
  在收尾阶段抛 FileNotFoundError（真实仓库 configs 恒存在，暂不影响）。
- 2026-12-25 晚（维护者指出"相关文档表述都是过时的"）全面校正并重建 .11：
  - README/首次使用：基线 v3.8.31→v4.0.1、删除"一行未改"（改为三层差异说明）、预检 12→19 项、
    运行时 724→712 MB、压缩包 300→318 MB、更新源下拉框实际选项（GitHub / Download server）、
    Defender 不再自动加排除/需自行加白、影子路径/宿主名按安装路径固定 + seed 只轮换标题/互斥体/
    临时前缀（12-24 P0-2 后文档还停留在"每次换新影子目录/删 seed 重建影子"）、父目录位置池
    5→12 组合（LOCALAPPDATA 7 + APPDATA 5）、更新/覆盖后影子说明；
  - NOTICE 重写为 v4.0.1 基线与真实修改记录（13 上游登记补丁 / 3 自带文件 / 工坊 1.2.7 /
    ok_coco_battle 2.7.0 / 713 条 i18n）；CONTRIBUTING 改官方文件边界（登记 host_patches）；
    PACKAGE 体积/预检项/组件版本；MAINTENANCE 预检 19 项；GIT-LOG 加历史存档范围说明；
    DEVLOG "现 po 712 条"→713 条；
  - 自检过时断言修复：`stealth_selfcheck.py naming.rotation` 仍按旧语义要求 4 项全变（现应
    shadow_dir/exe_name/log_basename 稳定、gui_title/mutex/temp_prefix 全变）→ 改断言后 --skip-host
    23 项全 PASS（此前 FAIL 1）；
  - `check_release_ready.py` 新增「文档口径一致（预检项数/基线版本）」检查（39→40 项），
    解析 selfcheck.py 的 add() 唯一名得 19 项，核对 README/首次使用/PACKAGE/MAINTENANCE 无"12 项"
    且含 19 项、NOTICE 基线为当前主基线 v4.0.1；防止文档再次长期漂移。

2026-12-25 v4.0.1.10（侧栏宽度 64 / 自动打本切页提速 / 工坊三源联动；插件 v2.7.0）：
- 维护者截图反馈 4 项：
  1) 侧栏折叠偏宽：COMPACT_WIDTH 78->64->48（12-25 维护者复反馈 64 仍宽且左侧留白大）：折叠档
     NavItem 左右对称边距 ICON_LEFT=5、间距 0，图标 18px 左右各 15px 居中（中心 24/24）；折叠档隐藏
     滚动条（滚轮仍可滚，实测 0->60）避免占宽挤偏/裁切；角标改叠加图标右上角；条目设最小宽 0/Ignored
     使内容宽=视口 28，不再横向溢出；host_patches 第 6 条 + files/ 副本 + 总账同步；
     说明：首页自动战斗开关与刷 4C 页签/开始按钮走宿主 tasks_page API 操作宿主 AutoCombatTask/FarmEchoTask，
     交互语义同原版 okww（卡片 UI 为插件自绘）；
  2) 自动打本深塔/矩阵/海墟切换卡顿：planner（member_profile lru_cache、_fits/_spend/bound/search 三成员内联）、
     tower_buffs.floor_gain/wastes_tokens.token_gain/preference 缓存、characters.team_modes 快路径；
     EndgameTab _plan_cache LRU16、_cached_suggested、_show_plan 去重、setUpdatesEnabled、PickCombo 直承
     QComboBox、LazyCombo（_buff_combo/_token_combo 延迟弹层）；离屏切页 0.72~0.83s->0.05~0.27s（缓存
     0.05~0.09s），矩阵/海墟方案 0.73~0.83/0.77s -> 0.26/0.19s（bench_plan3/bench_ui4）；
  3) 工坊交互：插件 char/Workshop.py 重写为三源并发并集（主源+derek+yamada；97 条 vs 原 80）、镜像前缀/
     仓库变体/jsDelivr 并发、旧域名重写、12h 缓存；team_code.download_workshop_entries(workers=2)；
     axis_catalog.local_catalog_stamp + EndgameTab.showEvent 自动重读目录；实测 yamada 独有
     Aemeath_Cartethyia_Denia_なななのです_1.1.1.zip 与 derek 独有 Aemeath_Lynae_Mornye_楽山_1.0.0.zip 可下载入库；
  4) 三源更新核对：GitHub latest v4.0.1.09 四资产 digest、CNB/AtomGit stable 资产与本地一致（以本轮实测为准）。
- 插件：manifest v2.7.0；CHANGELOG/README/docs/适配改动总账（§2.7 工坊联动/§2.8 性能）/上游合并说明同步；
- 宿主：内置插件 163 文件全量同步（diff -rq 零差异）；config.py 版本行 + files/ 副本 + manifest
  config patched_sha1 重算 + app.json current_version；E2E 默认包名/版本常量 4.0.1.10；README/CHANGELOG/
  OKWWGB-vs-upstream（v4.0.1.10 + §八记录）+ release-notes/v4.0.1.10.md（公开措辞）；
- 构建自查发现：build_share_zip 更新索引 notes 直接截 CHANGELOG（含 host_patches/stealthfw 等内部词）随公开
  index 下发；修复 changelog_notes 优先 docs/release-notes/<ver>.md + check_release_ready 增「更新索引说明
  无内部词」（38→39 项）；重建后 39/39，索引 notes 为公开说明；
- 交互复查（12-25 01:xx）：软件+两插件互读实测——两加载器对现有 5 支队伍状态/代码/漂移判定一致；
  工坊导出/导入/改码后 coco 识别一致；工坊全部切内置/切回导入 coco 判定正确；下载入库的存档两插件都能读；
  `local_catalog_stamp` 对文件编辑/下载均变化；发现并修工坊插件 `_import_workshop_code` 旧服务器地址
  只换域名缺仓库前缀（会 404）→ 升 v1.2.7 映射到主源 raw 完整路径 + 三候选兜底，内置副本同步；
- 测试与构建结果见当日 memory。

2026-12-24 v4.0.1.09（插件 v2.6.1：宿主任务查找/重复启动按钮/keybar 开关可见/安娜头像/总账）：
- 问题（维护者截图反馈）：
  1) 首页右上角两个「启动」：OKWW-GB 全局运行栏始终显示，插件 HomeTab 又画了自己的 run_button
     +status_chip，两者都调 og.main_window.run_bar.toggle_executor（逻辑不冲突，纯重复）。
     修复：HomeTab._sync_host_run_bar() 检测到宿主 run_bar 时 hide status_chip/run_button（showEvent 调）。
  2) keybar 开关找不到：HomeTab._auto_task() 用 get_task_by_class(coco_src.task.AutoCombatTask) 匹配，
     宿主任务类是 src.task.AutoCombatTask（模块名不同）→ None → _refresh_combat 把 combat_card 整张
     setVisible(False)，开关跟着消失；_farm_task 同理（刷4C页签空）。修复 _task()：类对象取不到时
     get_task_by_class_name(name) 回退 + 任务列表按类名。
  3) 安娜头像灰块：宿主 working/assets/char_heads 缺 Anna.png（上游 coco-ww 有）；从 coco-ww 同源拷贝
     （检查仅缺这 1 张，现根目录 59 png + cards/variants 15 = 74）。
- 文档：插件新增 docs/适配改动总账.md（表格化列出相对原版 coco-ww v2.0.10 的全部适配：
  自有文件/命名空间/角色 18 文件+CustomCharLoader/战斗 Onnx+CombatCheck+FKeyStart+globals+任务/
  录制 recorder+AxisRecorder/keybar 5 文件/HomeTab+EndgameTab UI 适配/资源/测试/维护规则）；
  README 链接；docs/keybar适配说明.md 与 docs/上游v2.0.10合并说明.md 修正过时口径；
  插件 manifest v2.6.1，提交 d375c5c 已推。
- 宿主：内置插件 163 文件全量同步（复制 7：CHANGELOG/HomeTab/manifest/README/docs×3）；
  OKWWGB-vs-upstream 更新 v4.0.1.09/插件 v2.6.1/头像 74 张 + 新增「八、v4.0.1.04→.09 后续版本记录」；
  char_heads 74 张 gitignore 不入库（强加？本轮先按历史不强制入库，见后续）。
- 验证：keybar 58 项、stealthfw 29 项、隔离宿主 E2E（增 auto_task_found/farm_task_found/
  combat_card_hidden=false/keybar_toggle_hidden=false/run_button_hidden=true/status_chip_hidden=true）
  待跑；其余 E2E 同轮复跑。

2026-12-24 v4.0.1.08（插件 v2.6.0：keybar 悬浮按键框）：
- 插件镜像 src_mirror/src/keybar/{__init__,bar,flow,row,watch}.py（上游 coco-ww v2.0.10 5 文件，
  import 改写 coco_src：bar.gamelog / row.endgame.characters / watch.recorder+CombatCheck+BaseWWTask；
  报错文案“重启 coco-ww”改“重启”）；上游 __init__.add_settings 保留未调用。
- HomeTab：KEYBAR_SHOW_KEY='Keybar Show' / KEYBAR_PLACE_KEY='Keybar Place' 存插件 Config
  (configs/HomeTab.json)；_PluginKeyBarConfig 适配 keybar .get(SHOW/PLACE)；自动战斗卡片底部
  ToggleRow(40,label='悬浮按键框')（ToggleRow 增可选 label，默认行为不变）+ 位置切换按钮（开关开才显示）；
  showEvent→_ensure_key_bar() 建 KeyBar 并连接 aboutToQuit→dispose；dispose 幂等卸载；
  _refresh_keybar 挂入 refresh()。
- 插件仓 v2.6.0：manifest、CHANGELOG、README、docs/keybar适配说明.md、tests/test_keybar.py
  （58 项，在宿主 working+内置插件+offscreen 下全过；1 处 foreground_input import 改 coco_src）。
- 内置副本全量同步（copy 5 文件：CHANGELOG/docs/群友改动记录/README/manifest + 之前手拷的
  keybar 5 文件/HomeTab；repo 162 vs builtin 160 差 tests/.gitignore）。
- 构建 v4.0.1.08：share/update/sha/index；归档 .07（保留 .06/.07）；check_release_ready 38/38；
  四套 E2E + keybar 58 项全过；隔离宿主 E2E 增 keybar 生命周期断言。

2026-12-24 v4.0.1.07（行为层低风险第一批）：
- 新增 stealthfw/rhythm.py：adjust_wait(timeout, rng, cfg=None) → (adjusted, meta)。
  tier 判定沿用旧四档；long(>=5s): early 默认 0.06/late 0.35；medium(2~5s): early 0.03/late 0.30；
  short(0.5~2s)/micro(0.05~0.5s): early=0（只加不减）；方向 50/50；提前下限 timeout*0.5；
  long/medium 才计 flow 计数器，偶发 pause_prob=0.06 pause_ms[100,700] 与每 rest_every=25 次
  rest_ms[400,1200]；0 配置用 is None 严格生效；配置读取 behavior.task_wait_* 原键保留兼容。
- adapters.patch_task_wait_jitter 改为调用 rhythm.adjust_wait + behavior_stats.record_sleep；
  debug_mode 精确不抖；task_name 取 current_task.name 记录任务顺序。
- 新增 stealthfw/behavior_stats.py：会话统计（duration/tasks/sleeps/by_tier/early/late/pauses/
  rest/sleep_interval_s/inputs.interval_ms），flush 写 <working>/logs/behavior_stats.jsonl，
  同 session_id 覆盖去重、保留最近 stats_max_sessions=200 行、每 900s 自动 flush、atexit flush。
  install() 中新增步骤 rhythm-stats（adapters.apply 之后）。
- input_guard.human_delay：新增 input.min_gap_ms（默认 1.0ms，0=关）保证相邻输入消息不落同一毫秒；
  调用后 behavior_stats.record_input()。
- 新配置默认值写入 __init__.DEFAULTS.behavior/input（旧用户 stealth.json 自动补齐合并）。
- 测试：test_stealthfw.py +8 项（TestRhythm 5、TestTaskWaitAdapter 1、TestBehaviorStats 1、
  TestInputGap 1）共 29 项全过；sync_framework 同步 24 文件一致。
- 版本 v4.0.1.07；文档/总账计数 21→23 个 stealthfw py；构建 share/update + sha；check 38/38；
  归档 v4.0.1.07 时按规则移除更早的 .04 归档。

2026-12-24 v4.0.1.06（全量回归 + 口径修正，无功能改动）：
- 注释/文档口径：BossBook/BookSelect/FarmEchoTask（working + host_patches 副本 + 插件镜像）与
  CHANGELOG/DEVLOG/OKWWGB-vs-upstream 的「限时提前开放」改为真实机制（从原地区置顶到最前，同一时刻
  只出现一处；解锁传送点或卡池结束后移回原地区；不再写"重复行/两处出现/主线没推也能打"）。
- 插件 ok_coco_battle v2.5.1（仅 BossBook 注释修正），OKWW 内置副本同步，manifest 版本 2.5.1。
- 总账计数修正：po/mo 710 条、stealthfw 21 个 py（列 maintenance/launch_prep）、更新清单 7559 条、
  check_release_ready 38/38（干净工作区）、config 版本行 v4.0.1.06；删除重复的 ok_coco_battle v2.4.0 条目。
- 新 E2E tools/tests/e2e_upgrade_old_release.py：从严归档 v3.8.37.03 旧包（其自带旧 applier）走本地
  HTTP（Range/无 Range 两模式）→ 真实 update_to_version 增量/全量更新到最新 → 与最新 share 解压树
  逐文件比对：hard_diffs=0（595 写入/4 删除、root_files、stealth 全部一致）；允许差异仅 app.json 状态
  （current_version 推进）、configs/Basic Options.json、stealth.json 用户标记、.update 日志。
- E2E 探针退出崩溃修正：offscreen Qt 在 os._exit→ExitProcess(DLL detach) 触发 0xC0000005；探针改
  TerminateProcess 保留退出码（隔离宿主/停用持久化两脚本），不再误报。
- 构建 v4.0.1.06：share/update 双包 + sha + 更新索引；归档 v4.0.1.05；check_release_ready 38/38（干净工作区）；
  四套 E2E 全 PASS（isolated host / switch persist / updater local / old-release 双路径）。

2026-12-24 v4.0.1.05（P1 6-9 + 插件停用重启 bug 修复）：
- Bug：plugin_switches.json 停用 ok_coco_battle 后重启仍加载 tabs/tasks/AxisRecorder 钩子（E2E 发现）。
  TaskManager.load_imported_tasks 加 plugin_enabled 过滤；ok/core/task_manager.py 入 host_patches
  （base=官方 v4.0.1 14704f93，patched b7c41690，manifest 14 条，files 副本 LF）。
- P1-6：新增 stealthfw/launch_prep.py，run.ps1 一次 python 准备调用完成 seed 轮换+影子 repair+清扫+
  日志清理（原 启动.cmd 单独 python seed_rotator + run.ps1 python repair 两进程）；启动.cmd 删除
  python 调用，改环境变量 OKWW_GB_ENTRY/OKWW_GB_ROTATE + 系统脚本入口 scriptblock（child cmdline
  不含安装路径/stealth）；Run-OkWW.cmd 同；run.ps1 的 prep/selfcheck 用 base64 -c + 环境变量传参，
  selfcheck 影子宿主命令行不再带 -m stealthfw / 临时 --out 路径；Invoke-FramePython 失败重试只
  force 不重复轮换；env 用完清理。
- P1-7：selfcheck 增加 shadow_mode（Lib/app=link 才 ok）、shadow_count（<=2）、logs（<=40 文件/
  <=64MB）、defender_exclusions（注册表读，非管理员 unverified 不算失败）、process_chain（父链
  残留路径/stealthfw/seed_rotator 检测）、window_class（自身窗口标题/类名）；data.scope.verified/
  not_verified；format 末尾 scope 声明；run.ps1 打印检查范围。本机非管理员 run：新增项 shadow_mode
  link/link、shadow_count 1、logs 5/1.2MB、defender unverified、window_class 0、process_chain 因
  测试命令串含 run.ps1 路径误报（真实 cmd 启动链无）；elevated 如旧非管理员失败。
- P1-8：win_guard 加 register_overlay/unregister_overlay/is_overlay_whitelisted；harden_own_windows
  跳过白名单与 WS_EX_TRANSPARENT 浮窗（不套样式/截屏排除/改名）。
- P1-9：adapters 去掉顶层 moonlight_stream/browser_stream import，改 _stream_patch 惰性包装；
  uninstall 仅在 sys.modules 已加载时撤销。
- 测试：test_stealthfw 21 项全过（+logs_stats/win_guard 白名单/stream 懒加载）。

2026-12-24 v4.0.1.04（stealthfw P0 1-5：可靠性与痕迹收敛）：
- P0-1 Defender：run.ps1 删除每次启动 Get/Add-MpPreference 影子排除项；管理员首次启动一次性清理历史
  影子路径排除项（12 个位置池父目录 + 8hex/.stale 名匹配）写 cache/defender_exclusions_cleaned.flag
  后不再查询；非管理员跳过不写标记；失败提示改为手动把安装目录加排除或换 NTFS 路径。
- P0-2 轮换收敛：naming.install 稳定字段（shadow_dir/shadow_parent/exe/loader/log_basename/overlay/
  thread_prefix/clipboard/tray）改由安装路径派生，仅 gui_title/mutex/temp_prefix 随 seed 轮换；
  seed_rotator 清扫改为保留当前稳定影子目录（原传 INSTALL_ROOT 导致每次把当前影子也删掉重建）；
  maintenance.py 启动清理历史随机名日志（含 .YYYY-MM-DD.log 备份）并保留当前基名最近 12 份；
  shadow 增 count_our_shadows/MAX_OUR_SHADOWS=2，repair 输出 shadow_count 与 logs_cleanup。
- P0-3 禁大复制：shadow._junction 增 allow_copy（默认 False）与 COPY_FALLBACK_LIMIT=64MB；Lib/app
  建不出 junction/symlink 直接抛 OSError（含体量/修复提示），仅 DLLs/Scripts/tcl 允许限内复制；
  run.ps1 每次输出落盘安装根 stealth_build.log（及 .last 失败摘要），错误提示去掉 700MB 兜底说法。
- P0-4 痕迹清理：artifact_guard._matches 改为只匹配工作目录/影子目录/安装根已知启动器精确路径
  （带路径边界，不再匹配裸词 ok-ww/ok-script）；Recent/UserAssist 仅命中这些目标才删；
  artifacts.scrub_userassist 新开关默认 false（注册表默认不碰）。
- P0-5 测试：tools/tests/test_stealthfw.py 18 项（host py3.12 unittest discover）全过：naming 稳定性/
  轮换、影子僵尸清理/保留他项目、junction 拒绝大复制/限额、_matches 误伤与 Recent 实删、日志清理
  旧名/备份、selfcheck 输出/退出码、identity 路径列表清洗、adapters 宿主目标存在性。
- 实测：修复前 run.ps1 -NoLaunch 4.63s，seed_rotator 0.82~0.88 + repair 0.47~0.52；修复后 run.ps1
  3.64s，rotate 0.58~0.63 + repair 0.23~0.29；本项目影子 5→1（coco 的 1 个未动）；logs 95/7.8MB
  →5/1.3MB；Defender 非管理员不能读（基线 1 条非影子，代码零 Add-MpPreference）；selfcheck 12 项
  通过项不变，仅 stealth_installed 明细多 logs:removed/kept 及成功文案修正；真实管理员 Defender
  清理路径未在本会话实测（需提权）。

2026-12-24 v4.0.1.03（ok_coco_battle v2.5.0 + 工坊 v1.2.6 适配与交互）：
- 关键修复（实测发现）：插件镜像缺 16 个角色文件走宿主兜底，导致 coco_src.char.CharFactory
  混入宿主 BaseChar 子类、CustomCharLoader 队伍代码导入 `from src.` 继承宿主 BaseChar
  过不了继承校验 → 5 个现有导入型队伍全部回退内置。修复：补齐 18 个 v2.0.10 角色文件
  （全部继承 coco BaseChar）；CustomCharLoader 执行前把 src. 导入改写 coco_src.；
  _normalize_code/code_digest/read_builtin_char_code 统一回退 src 写法；builtin_code_history
  追加宿主内置代码摘要（8 条）；工坊 vendor set_team_code_mode 清旧 builtin_copies。
  验证：5 队伍逐成员加载 OK；工坊新建/导入/切内置/切导入往返 OK；59 角色全部 coco BaseChar。
- AxisRecorderTask 注册进 manifest tasks（触发任务，默认开启同上游）；生产布局宿主 python
  实跑 after_init 安装 recorder / on_destroy 卸载（patch 6/6 命中、holder 挂摘正常）。
  范围只 patch coco_src 引擎（coco 打本+手打）；宿主自动战斗/刷4C 不记录（按批准方案 A）。
- EndgameTab 矩阵 UI 补 4 项（target/retry/luck/coco）并只在全自动分析显示；Anna 164 行 +
  YangYangSp 入镜像；Anna 模板放插件 assets/templates 走 ok_coco_battle/ 命名空间，FeatureSet
  实测解析出的 box 正确；HomeTab 队伍代码按钮路由实测：工坊页存在→切换，缺失→提示。
- 内置同步：ok_coco 155 文件 / workshop 11 文件逐文件一致；版本 bumps；重建双包 38/38。

2026-12-24 v4.0.1.02（工坊新角色中文名 + 内置工坊 v1.2.5）：
- 原因定位：原版 coco-ww 显示中文是它自己的 i18n zh_CN po 末尾有 Lily/Anna/Qingxiao/Suoming
  四条（莉莉/安娜/清宵/锁暝）；OKWW-GB 宿主 po（官方 ok-ww v4.0.1 + 合并补丁）缺这 4 条，
  工坊 translate_ui 先走 og.app.tr 回落英文。官方公告核对译名：莉莉/锁暝/清宵/安娜。
- 修复：插件 WorkshopTab translate_ui 的 zh_CN/zh_TW 回退表补 4 个角色官方译名；
  ok-team-workshop-GB v1.2.5 + 同步内置副本；宿主 ok.po/ok.mo 补 4 条（710 条 gettext 回读）；
  manifest po/mo/config sha 重算；数据源核对：主源仍是 coco-ww-char-code 实时拉取（12h 缓存），
  实测 56 队/80 码（README/WorkshopNet docstring 旧数字更新）；插件仓并入内置版 TeamCodeCompat
  字节码检测与 CustomCharLoader 兼容回退，两边逐文件一致（11 文件）。
- 重新构建 v4.0.1.02 双包 + sha，check_release_ready 38/38；v4.0.1.01 本地包移归档。

2026-12-24 v4.0.1.01（旧影子半残僵尸清理修复，群友反馈 C 盘越来越满）：
- 实机取证（开发机残留）：LOCALAPPDATA\AppData\8311f52f（12-17，半残：无 owner/加载器/
  app.json，仅 python312.dll+exe+app 联接）与两个 .stale-*（12-21，owner 已丢）均 7.2MB，
  当前 cleanup_others dry-run 只认出 1 个正常影子 → 3 个僵尸永远漏扫（旧版删除中途失败
  留下的）。代码审查另确认 _remove_shadow 第三轮把 owner.txt 和其余文件同批删，中途失败
  可能丢 owner 造新僵尸；copy 模式（junction 失败）单影子 ~800MB（Lib 690M+app 125M）。
- 修复 stealthfw/shadow.py：_SHADOW_NAME_RE（8hex + .stale- 套娃）为强指纹，shaped +
  python312.dll 即候选（不再要求 owner/app.json/.py/app 联接）；_is_our_stale 丢 owner
  的改名目录也进候选由 _belongs_to_us 裁定；_remove_shadow 明确 owner.txt 最后删；
  _belongs_to_us 对 target 缺失孤儿按结构指纹；cleanup_* 父目录 scan 异常跳过不中断。
- 验证：本机真实残留 dry-run 3 僵尸全命中；合成用例实删（正常/半残/无主stale 删除，
  coco 影子与无关目录保留）通过。sync_framework 同步部署源；版本 v4.0.1.01；
  manifest config patched_sha1 重算；重打包 share/update + sha + check_release_ready。

2026-12-24 v4.0.1.00（上游同步 v3.8.37.03→v4.0.1 + 取消加密发行 + 刷4C选Boss修复 + 插件v2.4.0）：
upgrade_from_zip --apply 成功；补丁冲突 4 文件三方合并（config.py/package_range.py/ok.po/ok.mo；
ok.mo 用脚本按 GNU mo 重编 698 条 gettext 回读 PASS）；上游 3.8.39 删除 GalGameTask/RahaiBlocksTask/
rahai_blocks.py：按维护者要求 PROTECTED_SUBPATHS 加 src/task/GalGameTask.py 保留（config 补回注册、
沿用旧排程兜底补丁），拉海洛方块随官方删除；移除加密专用补丁 3 条（OnnxYolo8Detect/
OpenVinoYolo8Detect/EditTaskTab）并还原官方版，task_manager 去容器 digest 回退，host_patches 现 14 条
（新增 FarmEchoTask 选 Boss 修复）。取消加密：build_share_zip 输出即正式包、更新清单纳入
ok_import（排除 settings.json）、check_release_ready 改明文口径+反向禁容器/引导残留、
release_pipeline 改明文构建+冒烟。群友反馈（v3.8.37.03）刷4C Boss 序号错位/第5-6报滚动后找不到
前往挑战按钮：根因=旧 click_on_book_target 依赖写死 total_number=20 与固定4行间距，4.0列表
加限时提前开放/地区分组后错位；修复=新增 src/task/BossBook.py + BookSelect.py 按 OCR 行+按钮
归属扫描（滚动条翻页/回顶重扫/梦魇聚落不计特异梦魇序号），FarmEchoTask 改调
click_book_target_by_serial 且信息栏序号不再-1；已登记 host_patches。内置插件同步 v2.4.0
（coco-ww v2.0.10：29 镜像文件+builtin_code_history.json；globals.py 保留群友 onnx 回退；
CustomCharLoader 去宿主加密回退恢复上游；FarmEchoTask 保留 click_solo_challenge；宿主
v4.0.1 生产布局导入冒烟 15 模块+4 页签全过；同名自动战斗/刷4C 由宿主提供、插件只注册
深塔/矩阵/海墟不冲突）。
2026-12-24 补记（维护者纠正「限时提前开放」机制 + 群友初版改动复核）：
- 机制：新/复刻角色材料首领在「限时提前开放」置顶且地区里重复出现，玩家解锁该副本传送点后
  分组消失、首领回默认顺序。刷4C 选 Boss 改为按名字：Add click_book_target_by_name（模糊匹配、
  重复行取可点/最像/靠上、滚动条翻页/回顶/学习新名），FarmEchoTask 改 Name 下拉配置、旧序号
  按默认顺序排除 ADDED_AFTER_INDEX 自动迁移（隐藏旧键，外文按行数）；po/mo 增 8 条（706 条，
  gettext 回读）；host_patches 13 条（po/mo/FarmEchoTask sha 更新）；mock 测试（重复行/错字/
  序号计数/迁移）全过。
- ok_coco_battle 群友改动复核（docs/群友改动记录.md 重写）：xiancil v1.1.0 基于 coco-ww v2.0.2，
  其中 88 文件一致、8 个源码改动、14 个搬回文件；OnnxYolo8Detect 预处理改回上游 v2.0.10
  （float32 上游已修），仅留 DirectML 2 行（上游仍未修）；CombatCheck/FKeyStart 锁定等待上游
  仍未修 → 保留；globals 保留插件裁剪+onnx 缺失回退；BaseCombatTask/BaseWWTask/WastesTask
  已被上游 v2.0.10 重写 → 跟随上游；14 个搬回文件未被引用保留。
2026-12-24 自动更新链路补强（v3.8.37.03 旧加密用户→最新版核对）：
- 实测模拟（旧包解压→package_apply）：ranged 增量（543 加/26 改/4 删 + 22 根级）升级后代码/根级
  与最新 share 包逐文件一致；但发现两处偏差/隐患并修复：① 旧清单收了已废弃的
  ok_import/ok_team_workshop/settings.json，新清单不收→更新会删掉而新装有→目录不一致；改为
  build_share_zip 不把插件 settings.json 装进任何包；② share 包内含清单外 app 文件（configs、
  working/stealth.json、app.json 等），pyappify 全量 apply 必报 Archive includes undeclared app
  files（旧版全量兜底/repair 都走不通）；新增干净更新整包 dist/*_update.zip，索引 full 指向它，
  publish_release/sync_mirrors 一并上传；重新模拟全量+增量两种升级：与新装树逐文件一致（仅
  app.json 用户状态字段不同，run_job 会把 current_version 推进到新版）。tools 改动见
  build_share_zip.py/check_release_ready.py/publish_release.py/sync_mirrors.py。

2026-12-22 v3.8.37.03（发布轮）：累计发布截至 .31.07 之后全部更新（含官方同步至 v3.8.37、.31.50~.37.03 的自有修复）。发布前检查脚本对齐现行口径（12-21 维护者已指示串流诊断入口不进包：ROOT_TOPS/ROOT_FILES/根级 cmd 白名单同步移除 串流诊断.cmd 与 streaming_diag.py；加密发行形态 §18：工作目录只允许 _enc_boot.pyc 这一个引导 .pyc 通过泄漏检查，并新增 okww.enc 容器/引导存在性检查）；补公开措辞发行说明 docs/release-notes/v3.8.37.03.md；清掉根目录误生成的 configs/_con_full_size.json（cwd 写配置残留，旧包因此多出 configs 目录）。改动提交后重建加密包并重跑 verify，通过后发 Release。
2026-12-20 v3.8.36.00（上游同步 v3.8.31→v3.8.36 + 浏览器串流停用）：维护者提供官方
v3.8.36 包。预览：新增 0/变更 40/删除 721(绝大多数 __pycache__)，宿主补丁冲突 4 条
(config.py/start_controller/ok.po/ok.mo)，其余 8 条自动重打。人工移植全部走"base 重建
反向剥离+sha1 硬验证"路线(4 条 base blob 均不在 git 历史)：config.py=上游版+Moonlight段
+浏览器段+global_configs+windows三元分支(重建 sha1 精确吻合，顺带证明上游只改了 version
+Enable Cloud Game 两行)；start_controller=门禁两段移植到上游重启宽限(_windows_target
_present/_game_running)重构版(+25/-0)；ok.po 保留门禁提示语条目、Auto Start msgstr 采用
上游口径(+3/-0)；ok.mo 自写编译器(CPython msgfmt 算法)重编，编译器以 .59 产物字节级
回归 PASS+gettext 回读 696 条 PASS。上游 .36 新变更：Enable Cloud Game 开关两行、
重启宽限启动系统、src 任务脚本 8 文件、DeviceManager/browser.py/logger.py、native pyd。
升级中修工具两处：PROTECTED_SUBPATHS 补 assets/home_background.jpg(官方不带，预览实证
会被删)；copytree 缺 dirs_exist_ok 在受保护残壳目录上崩(.31 轮埋的潜伏 bug 首触发)。
事故：升级工具自动提交把 _base_config.py/_ours_ok_po.git 两个调试中间件扫进提交(tmp_bsfix
同款)，未推送→reset --soft 重提；patch_config write_text Windows 文本模式把 config.py
写回 CRLF(.58 轮 json.dump 同款教训的 Python 版)，已归一 LF。维护者决定：浏览器串流
(云玩加)适配层停用，代码保留待未来维护(同 moonlight 模式)——adapters.apply 注释停用、
config.py 配置组标注【已停用】+字段【当前无效】、README/首次使用/browser-streaming.md/
moonlight-streaming.md 加停用注、诊断脚本形态判定加参考注；上游云游戏 v3.8.28 起已原生
走 CDP，停用后原生入口回归。版本三方 v3.8.36.00(修订位归零)。
包内实测揪出存量缺口：stealth/restore/ 原版备份(apply.ps1 -RestoreOnly 用)自 v3.8.25 baseline 提交后从未随同步更新(历轮只更新 working/)，包内 restore config.py 还是 v3.8.20 且无 Moonlight/浏览器段——还原会把旧文件铺回去与 v3.8.36 运行版失配。修复：restore/ 14 文件全部用官方 v3.8.36 zip 原版重建(LF 归一、逐文件与 zip 归一比对一致、确认无自有补丁)；apply.ps1 用通用 Copy-Tree 兼容无需改。教训：同步核查范围不能只有 working/，stealth/ 子树(files/restore/)也是包内容，历轮漏检。
2026-12-19 v3.8.31.59（串流诊断双形态升级）：维护者批准升级提议。streaming_diag.py
顶部形态判定（浏览器串流/Moonlight/都没配），浏览器串流形态新增 B1-B5 段：
B1 链接脱敏(urlsplit 只留 scheme://host/path)+来源+按配置 mtime 推链接年龄(>1h 提示
过期, 云玩加链接最长 1 小时)；B2 主机 TCP:443 只连不通内容(不消耗链接)；B3 带
cache+playwright 标记的浏览器进程(exe/VS_FIXEDFILEINFO 版本/CWD/启动时间)；B4 两处
cache/playwright 目录状态；B5 串流浏览器窗口边界 vs SystemParametersInfoW 工作区
(超屏提示需 .57+)+_bs_clamp_resolution 预判。Moonlight 五段原样保留(回退形态用)，
结果文件收尾按形态提示。真机两形态全路径验证正常（假链接临时配置验完即删）。
期间修掉自己写的两处笔误：B3 版本解析残句、B4 锁文件 Path/bool 类型错；psutil/
win32gui 在 B 段先于 [2]/[3] 段导入(静默 no-op 复用)。版本 bump .59 + manifest 重算
(56f455aa) + sync_framework + 文档全套。
2026-12-19 v3.8.31.58（旧影子清理三层兜底，.57 后续）：维护者 VM 实测 .57 后仍报'shadow cleanup could not remove'（Binaries\1ad16be2）。缺口分析：.57 的 _kill_stale_browser只杀 msedge/chrome/chromium 三个进程名、只覆盖 CWD 占用一类，且 _log_holders 只在找到占用者时才输出——本机无法判定 VM 是否已装 .57 与真实占用者。修复三层兜底：①_kill_cwd_holders 通用清杀（CWD 在影子内 + exe 在 current_root 安根下或浏览器内核名才杀，身份不明/explorer/杀软不碰，跳过自身 pid）；②_move_aside_stale 改名腾位（Windows 句柄占用拦删除不拦改名）+ MoveFileExWDELAY_UNTIL_REBOOT 登记重启删除（非提权失败无妨，下次清扫认得改名目录结构继续重删）；③_log_holders 无 CWD 占用者也输出'句柄占用'诊断行；cleanup_orphans/cleanup_others 链路改为remove→浏览器杀→通用杀→改名腾位→failed 五级，新增 moved 出参；seed_rotator 打印'删不掉，已改名腾位（重启后自动删除）'并修正 failed 与'没有旧影子'并存的迷惑输出。维护者另问'串流诊断.cmd 对 moonlight 还有用不'——streaming_diag.py 五段全是 moonlight 专用，对当前浏览器串流方案基本不适用，已如实回答并提议升级双形态诊断（待批准）。版本 bump .58；manifest config.py patched_sha1 重算(d4833798)；shadow.py 工作树 CRLF 归一 LF（.57 轮遗留）；sync_framework 同步部署副本；CHANGELOG .56 重复标题顺手去重。
2026-12-19 v3.8.31.57（串流窗口自适应+影子清理自愈）：维护者实测两项反馈。①窗口超屏：上游按 config resolution 1920x1080 开窗, 1080p 屏+标题栏+任务栏必超, 四边截断; 修复 _bs_clamp_resolution——启动 wrapper webrtc 分支查询屏幕工作区(SPI_GETWORKAREA, DPI aware), 超出按工作区等比缩小(保 16:9, 下限 640x360), config['resolution'] 与 _size(已在 __init__ 定格)两处都改; webrtc 抓帧来自主机视频流不受本机窗口影响; 显式注入 workarea 参数供测试。回归: W1 数学(等比/不超不缩/小屏/兜底)+W2 启动链路写入 config+size+启动成功+W3 真屏幕(开发机实测 1920x1080→1848x1040)。②旧影子删除失败(维护者截图'shadow cleanup could not remove'): _is_in_use 只探测影子里 exe 映像占用, 探不到 playwright 拉起的 msedge 继承运行时 CWD 占目录; 修复 shadow.py _kill_stale_browser——只杀命令行带 cache+playwright 标记的浏览器实例(用户自己的浏览器无此标记不受影响)后重删一次; _log_holders 删不掉时列出占用进程(name+pid)写日志; cleanup_orphans/cleanup_others 两处接线。回归: S1~S3 stub psutil 模拟(只杀标记实例/无匹配 False/诊断不炸)。真实遗留进程占用场景未在本机模拟(需真跑影子+浏览器), 如实标注。版本 bump .57; manifest config.py 重算; sync shadow.py+browser_stream.py 部署副本。另: 用户日志证实 .55 的'窗口找不到→自毁'实锤(Browser window not found→_close_async), .56 已修, 用户需升 .57。\n2026-12-19 v3.8.31.56（修复：串流页弹出约10秒后自动消失+下拉被上游nick顶掉）：维护者实测 F9 启动→串流页弹出→自动消失→报'无法启动游戏'→下拉显示上游'云游戏(需要Win11...)'。全链路复核两个根因: ①上游 _launch_browser_async 尾部要求 10 秒内 find_hwnd(页面标题+exe+子窗口尺寸匹配)找到浏览器原生窗口, 找不到 raise CaptureException→_start_browser_async except→_close_async 关页面关浏览器自毁; 而 webrtc 抓帧(_webrtc_or_screenshot_frame)与 CDP 键鼠(BrowserInteraction 0 处 hwnd)都不需要窗口——上游 WGC 时代要求误伤 webrtc。修复: 包装 _launch_browser_async(launch-tolerant)——browser/page 都在位时吞掉窗口类异常 hwnd=0 继续; 浏览器没起来照旧 raise; 且 start wrapper 在 run_in_loop(吞异常)后检查 browser/page, 失败 raise RuntimeError 带排查指引(原上游静默失败用户只见'无法启动游戏')。②下拉 nick 取 cfg.get('nick')=上游 config['browser'] 自带'云游戏(需要Win11并安装Chrome或Edge)', 配置态顶掉'浏览器串流(云玩加)'→用户以为设备被换成云鸣潮; 修复: 配置态 nick 固定 default_nick(stealth.json 显式 nick 仍优先)。③URL 匹配分工: connected()(框架周期调用)用同域判定(_bs_same_site, 忽略 query/fragment)——云玩加加入会话后地址跳变不再误判残留页反复重导航/闪断; start wrapper(显式启动)用精确比对——换新 token 链接点启动必切新页。回归测试 7 场景(H1 窗口未找到豁免页面保留/H2 launch 失败可见指引/I nick 常驻/J1 同域跳变不误判/J2 异域残留仍纠偏/E 正常不打扰/G 换链接精确切换)全过。教训: 上游每处 raise 都要问'这条路径对本方案是否必要'——find_hwnd 对 webrtc 非必要却致命; run_in_loop 吞异常让失败不可见, 吞掉的地方必须有兜底可见性。版本 bump .56; manifest config.py ffc4e05b; sync 部署副本。\n2026-12-19 v3.8.31.55（修复：残留旧页导致串流永不纠正）：维护者质问'按整体运行逻辑走一遍'→ 全链路核对 do_start→start_browser→_start_browser_async 揪出第二窟窿: 上游 connected() 只看 page 存在与否(L509), Edge 残留旧页(如失败尝试的云鸣潮页)→do_start 误判已连接跳过 start_browser→.54 启动前重定向根本没机会执行; 且原版 start_browser 对已开页面直接 return 不导航(L347-353)。修复双管: ①connected 包装补丁——页面 URL≠目标串流链接时报告未连接(未配置链接时不介入, 上游云鸣潮形态原样); ②start wrapper webrtc 分支条件扩展——页面缺失/已关/URL 不符都强制走 _start_browser_async(复用匹配页/goto 残留页/关多余页)。副产能力: 换链接(1h 过期重新生成)自动切新页。回归测试六场景(A 未配置/B 填链接不重启/D 残留页纠正/E 正常串流不打扰/G 换链接/F 上游形态不介入)全过。教训: 用户骂'表面功夫'骂得对——单点补丁不追调用链就是打地鼠; do_start 的 not connected() 才是真正的启动守门人, 补丁必须覆盖'门禁不放行'的路径而不只是'门禁放行后'的路径。版本 bump .55; manifest config.py 4a636933→重算; sync 部署副本。
2026-12-19 v3.8.31.54（修复：填链接后启动打开云鸣潮）：维护者实测严重问题——重定向只在进程启动(apply)时执行一次, 启动时链接为空则 config['browser'].url 保持上游云鸣潮地址; 之后 GUI 填的链接只被 start_browser 门禁看到(放行), 导航仍走旧 URL。修复: start_browser wrapper 在放行后先重跑 configure_browser_config(启动前重定向)再发起启动; config['browser'] 与 BrowserCaptureMethod.config 是同一 dict 引用(上游 L86/L889 实证), 原地改写即生效 → GUI 链接保存即用, 无需重启。回归测试三场景全过(A: 启动时空链接→RuntimeError 指引; B: 填链接不重启直接启动→导航云玩加+引用同 dict; C: 重启→apply 重定向正常); 测试目录用完即清(上次 tmp_bsfix54 险些again落包内, 已先清再构建)。文案/文档同步: 启动指引去掉'重启软件'、browser-streaming.md §三2 改'保存即生效(改 stealth.json 才要重启)'。版本 bump .54; manifest config.py patched_sha1 4a636933; sync browser_stream.py 部署副本。
2026-12-19 v3.8.31.53（修正云玩加链接说明）：维护者指正——云玩加控制权限三档=仅观看/协作控制/直接控制，链接有效期最长只有 1 小时（没有无限制选项），分享持续时间才可选无限制；此前文案把'链接有效期'与'分享持续时间'混为一谈。修正位置：config.py 设置页描述+字段帮助、browser_stream.py 启动指引、docs/browser-streaming.md(§三1+§六已知边界)、README、发行说明 .52/.53、CHANGELOG(.51 条目同步纠正)。版本 bump .53；manifest patched_sha1 刷新(e24b851c)；sync_framework 同步 browser_stream.py 部署副本。包内验证：.53 文案+注册修复+部署副本全在，杂物零。新包 sha256 f58720d4...3eb91。
2026-12-19 v3.8.31.52（修复：GUI 配置页漏注册）：维护者截图"请问在哪配置链接？"——.51 补4 的 ConfigOption 组'浏览器串流(云玩加)'定义了却漏加进 config.py 第 397 行 global_configs 注册列表，框架(MainWindow.py L219 get_all_visible_configs)只注册该列表里的配置项生成设置页 → 配置页从未出现在界面，下拉能看到"未配置链接"却没有地方填。修复：browser_stream_config_option 补进 global_configs；版本 bump .52(config.py/app.json)；补丁层 files/config.py 副本同步+manifest patched_sha1 重算(05de12c3，LF 归一，版本号变更后终算)。回归验证脚本(AST 解析 global_configs 断言 browser 项在列+所有注册项均有定义+两份 config.py 一致+版本三处一致+manifest 吻合+working 588 py 全编译)全过后清理。教训：ConfigOption 定义≠注册，show_at_tab 只是显示开关，不进 global_configs 等于不存在——与手册 §10'功能入口不可见=不存在'同源。
2026-12-19 v3.8.31.51 补5（源码全览审计+总账口径修正）：维护者要求源码全览。审计结果：588 py 全编译 PASS、check_version PASS、stealthfw 无残留路径/调试代码、char×7 行尾假差异二次实测、adapters 零活跃 moonlight 条目、ok_templates 定性=上游仓库级模板标注工作区(185条目, 发行形态只有空目录占位, 历次发行包一致)。揪出两处真问题并修正：①manifest 哈希口径错配——新补 4 条用了原始字节 sha1 且 config.py base 误取 GitHub 仓库根 config.py(≠官方 zip 内 working/config.py, 内容不同)，而 upgrade_from_zip.norm_sha 是 LF 归一口径、base 必须取官方 zip 同名文件——全部按官方 zip 归一重算(旧 10 条全表复核吻合, 反证口径)；②.gitignore/requirements.txt 修正后 base==patched——官方发行 zip 里就是打包态, 与我们一致, 从未构成改动, 删除条目+files 副本(仓库 blob 审计显示的差异属'仓库形态 vs 发行形态', 已在权威文档专节说明)。权威总账 docs/OKWWGB-vs-upstream.md 全面刷新(v3.8.31.51 态: 12 条宿主补丁/stealthfw 19py/moonlight 停用/browser_stream 方案/ok_templates 定性)；主手册 §17.2+头部同步。connection.py 血缘闭环: 官方 zip 基线归一 == git 改动前内容, 框架文件 v3.8.25→v3.8.31 未变。
2026-12-19 v3.8.31.51 补4（GUI 配置页+方式面板中文标签）：维护者两张截图点破两个体验问题——①配置步骤写在文档里让用户手改 stealth.json 不行, 软件是给好多人用的 → config.py 新增 ConfigOption 组'浏览器串流(云玩加)'(show_at_tab, 字段: 云玩加共享链接/页面加载超时(秒), 框架自动持久化 configs/浏览器串流(云玩加).json, 照 moonlight 的 _moonlight_config 读法), browser_stream_url() 改 GUI 优先+stealth.json 兜底, navigation_timeout 接 GUI 值, RuntimeError 指引改指设置页; ②上报里说的 WebRTC/CDP 在弹窗'截图方式/交互方式'里根本看不见 → connection.py browser 分支标签从生硬的 Browser Capture/BrowserInteraction 改为'浏览器串流抓帧(WebRTC) - 直抽串流页面视频帧...'+浏览器串流键鼠(CDP)...(split_label ' - ' 两段式, 与 windows 分支同构)。两个都是宿主/框架文件: config.py 条目 patched_sha1 刷新, connection.py 首次登记(base=9b9ed9ce 未改动原版, files 副本含 ok/ui/qt/shell 子目录)。测试 26/26(新增 gui-url-priority/gui-timeout-wired/stealth-fallback-empty/gui-over-stealth)。
2026-12-19 v3.8.31.51 补3（浏览器串流常驻下拉+moonlight 失败复盘+源码改动总账核对）：维护者再次找不到浏览器串流入口 → browser 设备改为常驻下拉(update_browser_device 包装不再依赖 WGC/链接, 无链接显示'浏览器串流(云玩加)（未配置链接）', 启动时报清晰配置指引 RuntimeError; 原上游'云游戏'入口由本功能接管, 发行说明/README/CHANGELOG 已口径同步); 测试 22/22。moonlight 页面 description 写入失败主因(前台死结+VM 抓帧链路), docs/moonlight-streaming.md 末尾新增完整复盘+复活指引(留给后来者)。改动总账核对: GitHub trees API 拿 v3.8.31 全部 885 blob sha 对比 git ls-files -s → 真差异 5 个: config.py/.gitignore/requirements.txt 补登记 host_patches(base=raw.sha1), ok.po/ok.mo 已登记; src/char×7 是行尾假差异; ok_templates 的 0.png+coco_annotations.json 是 VM 合并孤儿产物(无人引用)且覆盖形态异常 → 删除恢复发行形态(上游发行包本就不带 ok_templates, 182 个'缺失'是仓库级资产形态差, 非回归); 其余 400 缺失全是 tests/.agents/.github/docs 仓库基建。
2026-12-19 v3.8.31.51 补2（moonlight 页面停用标注+config.py 补登记）：维护者要求 moonlight 配置页在 UI 上标注停用——config.py 的 moonlight_config_option description 改为【未完善·默认停用】并说明各开关当前无效、推荐浏览器串流, 5 个字段帮助文本全部加【当前无效】(AST 验证+py_compile)。补存量缺口: config.py 此前改了大量内容(moonlight 组/browser 组/版本跟踪)却从未登记 host_patches——从 GitHub raw v3.8.31 取官方 config.py(根目录, 14221B, sha1 414670f6...)算 base_sha1, 登记 manifest+files 副本(patched_sha1 c44a730f...)。另: 维护者虚拟机截图问浏览器串流项在哪——设计是 stealth.json 填 browser_stream.url 后重启才出现在下拉(不填=不启用, 避免干扰普通用户); docs/browser-streaming.md 把路径改精确(<安装>\ok-ww\data\apps\ok-ww\working\stealth.json, app_dir=working)。
2026-12-19 v3.8.31.51 补（moonlight 补丁默认停用+主机脚本改名）：维护者决定 moonlight 适配层"保留并注释未完善, 等人开发"——adapters.apply() 注释掉四个补丁条目(dm_find_hwnd/window_switch/moonlight_stream/wgc_win10, 全属 moonlight 组), 代码/卸载链/配置结构原样保留, 重新启用取消注释即可; 卸载链 try/except+幂等标记, 不装时全安全空操作。README moonlight 段加状态注(推荐浏览器串流)、docs/moonlight-streaming.md 加停用横幅、发行说明删第 4 条(moonlight 增强未启用不对外宣传)、CHANGELOG .51 moonlight 小节加状态注。验证: py_compile 全过+运行时 apply() 输出无 moonlight 步骤+uninstall 幂等。主机侧脚本文件夹 D:\sunshine_scripts → D:\wuwa_stream_scripts(内部使用说明.txt 按 云玩加+Parsec 现状重写, 旧文是 Sunshine+Moonlight+SudoVDA 已过时)。
2026-12-19 v3.8.31.51（浏览器串流/云玩加分支）：框架原生 browser 设备(BrowserCaptureMethod+BrowserInteraction, 云鸣潮网页版用)接云玩加。三层设计: ①stealth.json browser_stream.url 配置共享链接, 运行时原地重定向 config['browser'](零 config.py 文件改动, 快照可恢复); ②两个 webrtc 门禁补丁——update_browser_device/start_browser 原版都绑 windows_graphics_available(WGC), Win10 19044 上 browser 设备整个消失, webrtc 模式帧来自页面视频帧/截图不需要 WGC, 绕开(wgc 模式保持原语义); ③串流输入时序(Moonlight 同款): CDP 按压>=40ms+按住键看护释放。实测依据: 扩展接管真机验证 CDP 合成键鼠对云玩加页全部生效(镜头转动/角色位移), 无需 pointer lock——云玩加"鼠标"模式把客户端光标位置转成主机相对位移; fake_pointer_lock 兜底页面主动请求锁定。内置运行时 20/20 PASS(重定向/补丁装卸/stub 下拉/真机 Edge 端到端抓帧+键鼠+关闭)。坑: unpatch 里 BrowserInteraction 从 capture_methods.browser 导入 ImportError 被 except 吞掉(自检测试抓到); [IntPtr]::Zero/$null 传 string 型 DllImport 参数被 marshal 成 "0"/""(适配 EnumDisplayDevicesW 时踩的, 与本层无关但已记 §10)。云玩加虚拟屏驱动=Parsec Virtual Display Adapter(监视器硬件ID PSCCDD0), 主机侧 start_wuwa.bat 自提权搬窗口已交付(D:\wuwa_stream_scripts, 非 okwwgb 仓库)。
2026-12-18 v3.8.31.50（Win10 强开 WGC，维护者要求"说不定有用"）：读透门槛代码——WGC_MIN_BUILD=19041(API 可用), WGC_NO_BORDER_MIN_BUILD=20348(仅无边框需要)。原版 windows_graphics_available 绑 20348 导致 Win10 19044 被误挡。新增 patch_wgc_win10(): 19041~20347 区间真实性 COM 探测通过后返回 True, WGC_REQUEST_BORDERLESS=False(不碰 Win10 不支持的 IsBorderRequired); 重绑 update.py 引用; 卸载对称恢复。moonlight_force_bitblt 默认 false, 点选不再强制 BitBlt 让 WGC 生效。本机 19044 验证 COM 探测/候选保留/borderless/重绑/卸载全过; E2E 确认 WGC 未被 OK 过滤。实验性, 需真机验证是否解决截图识别。

2026-12-18 v3.8.31.50（诊断增强）：维护者反馈"不触发自动战斗", 日志显示任务在跑(暂停Merge Panel)、截图拿到 1655x926 帧、confirm_btn 两模板命中(too many 2 是框架正常取最高置信度)。无证据表明 Moonlight 适配有问题。为拿到铁证, 串流诊断脚本 [5] 增加 PrintWindow 抓帧并存 串流抓帧.png + 均值/标准差(判断是否黑屏)。注意: 我此前说 BitBlt_RenderFull 是"屏幕像素复制、后台也能拿到画面"是臆断——框架描述明确它是 PrintWindow, 对硬件加速窗口可能截不到; 此点待抓帧验证。
2026-12-18 v3.8.31.50（诊断驱动修复）：维护者 VM 跑串流诊断.cmd 抓到真环境数据——串流窗 hwnd=656732 类=SDL_app 标题=DESKTOP-XXXX-Moonlight 可见=True, 但最小化时 DWM 边界 0x0@(-32000,-32000)。原合并代码 width<=10 直接丢弃, 下拉永远显示"未运行"。修: 新增 _moonlight_bounds() 四级兜底(DWM->GetWindowRect->同进程窗口->配置分辨率), 不再丢最小化窗; 排序优先非最小化窗避免误选隐藏 Qt 主窗; find_hwnd 权威分支与标题兜底同步改用; 诊断脚本 [4b] 原来用游戏 exe 测是误报, 改为列真实 moonlight 枚举+尺寸。确定性验证 A-D 全过(合成窗->下拉->点选->最小化仍识别->卸载)。
2026-12-18 v3.8.31.50（再续修）：维护者指出前台输入死结——点 okwwgb "开始"按钮后 Moonlight 失前, 上游 Pynput.clickable() 默认直接返回 False, 任务输入整段跳过。修: 选中 moonlight 时包装 clickable() 打开 keep_on_top, 每次输入前自动 bring_to_front (框架自带 Alt 键技巧), 切回游戏自动关闭; 真实前台切换验证 A-E 全过。另核实拟人化补丁: P1 坐标抖动/P2 MOVE 轨迹/P3 按下时长都在 input_guard.post_message 里, Pynput 不走它(不干扰转发也不生效); P4/task_wait 只加等待。并更正无依据说法: WGC 在 Win10 不可用的真因是 WGC_NO_BORDER_MIN_BUILD=20348 门槛。
2026-12-18 v3.8.31.50（再续修）：维护者指出原版 WGC 在 Win10 限制截图。核实代码：普通模式下拉切 moonlight 没有钳制捕获, 候选仍是 WGC→WGC_HDR→BitBlt_RenderFull, 原版 WGC_NO_BORDER_MIN_BUILD=20348, Win10(build 19044) 直接不可用——这是维护者指出的真实原因, 之前"硬件解码串流窗黑屏"是无依据说法, 已更正。修: 点选 moonlight 时固定 capture=BitBlt_RenderFull(屏幕像素复制, 需串流窗前台), interaction=Pynput; 切回游戏自动恢复原 capture/interaction。五项真实链路验证 A-E 全过。
2026-12-18 v3.8.31.50（再次续修）：维护者真机截图显示下拉只有游戏窗口、没有 moonlight——上一版只把【运行中】的 Moonlight 窗口合并进清单，没开串流时就一项都没有。改为固定 pc_moonlight 项常驻（未运行时 connected=False、显示"未运行"），先点后开串流时刷新自动 select_hwnd 接上；游戏没开也保留断开的游戏项保证能切回。六项验证 A-F 全过（未开也列出/点选即时/后开自动接上/标题无关/切回恢复/卸载对称）。另：桌面 ok-ww 快捷方式经 07/50 包逐文件比对确认非本轮改动——上游每次启动按 Basic Options.json 的 Create Desktop Shortcut=true 写 lnk，名字由隐蔽层伪装成 ok-ww，07 行为相同；要关就在设置里关该开关。
2026-12-18 v3.8.31.50（同日续修）：下拉零重启切换的四处真实缺陷——①find_hwnd 定义在 ok.util.window, DeviceManager/HwndWindow 都是模块级 import 绑定, 上一版只换 DeviceManager.find_hwnd 名字, 截图链路完全没被拦住, 真实应用实测点选后 hwnd 仍是鸣潮; ②get_preferred_interaction 只改显示值, win_interaction_class 仍 PostMessage, 输入到不了主机; ③选中权威让 update_pc_device 生成 pc_<hwnd>, 与点选的 pc_ml_<hwnd> 身份漂移, 刷新后首选跳变, 且游戏窗口从下拉消失; ④输入加固绑在 Moonlight Streaming 开关上, 与"点下拉即切"要求冲突。修法: 定义处包装+重绑两调用方/点选时 set_interaction(Pynput)+身份归一+原始 find_hwnd 补回游戏窗口/加固按 _streaming_active() 运行时判定。六项真实链路验证全过(含把窗口标题改成不含 Moonlight 仍识别)。教训: 模块级 from-import 绑定是 patch 的最大盲区, 必须核对真正调用点的模块属性; "显示值改了"≠"实际实现类改了"; 刷新后身份稳定性必须验证。
2026-12-18 v3.8.31.50：Moonlight 串流加固四项（stealthfw+config 层, 零框架改动）——①按压>=40ms+按键释放看护; ②F9 启动闸门放行; ③窗口匹配标题兜底(自建 user32 EnumWindows 零 psutil, 框架枚举在 psutil AccessDenied 时丢窗口); ④便携版适配(MoonlightPortable 进程名 Moonlight.exe——双名单 exe/自动查找优先扫运行进程/便携目录搜索)。验证: 维护者提供的真实便携包真实启动, 真实窗口端到端四场景 PASS。开发过程曾实现任务队列页+增强任务后按维护者要求删除。教训: 窗口匹配类修复必须真窗口真 API 端到端验证, mock 冒烟测不出枚举层丢弃; 适配形态前先确认用户实际用的是哪个发行形态(安装版 vs 便携版)
2026-12-17 v3.8.31.05：任务衔接等待三档化（>=5s 超长档 0~35%，战斗不受影响）+ human_delay 上限 16->24ms
2026-12-17 v3.8.31.04：修复 export 模式 fallback 无限递归（win32gui.PostMessage 被 patch 后 fallback 再调它；coco 侧验证暴露，两项目同修）
2026-12-17 v3.8.31.03 补：P4 短等待第二档（0.5~2s 加 0~8%，task_wait_short_extra 可调）
2026-12-17 v3.8.31.03：输入特征拟人化三件套（坐标散布 ±3px/分布对数正态化/按下时长方差，全部 stealthfw 层零宿主改动）
2026-12-16 v3.8.31.02：恢复 assets/char_heads 头像（上游 .31 整删被同步带走，插件灰头像回归）+ upgrade_from_zip PROTECTED_SUBPATHS 保护机制
2026-12-16 v3.8.31.01：任务等待随机化（stealthfw 层包装 TaskExecutor.sleep，只加不减 0~25%，零宿主改动）+ stealth_selfcheck 新增 E 组层状态检查（23 项）；修复 CI 部署源落后
2026-12-16 v3.8.31.00：同步上游 ok-ww v3.8.31（python_wgc/云游戏/ntfy/resize/pyappify 强化）；宿主补丁 10 条目三方合并移植；修复 pyappify 两文件漏登记被覆盖事故（补登记）+ upgrade_from_zip sha 行尾归一
2026-12-16 v3.8.30.27：设置页清理（启动器死设置+快捷方式开关隐藏）+ 自动启动游戏门禁（关闭时按钮不代启，提示手动启动）；宿主改动 start_controller.py 已登记 host_patches
2026-12-15 v3.8.30.26：内置插件 ok_coco_battle 升级 v2.1.0（引擎对齐上游 v2.0.3 + 自动打本页打法下拉），宿主/更新机制零改动
2026-12-15 v3.8.30.25：单启动器 + 每次启动自动换身份（重做 .24 双启动器方案）
  - 按维护者要求：包根有且只有一个启动器「OKWW-GB 启动.cmd」，删除 .24 新增的
    「换seed启动器.cmd」；seed_rotator.py 改为被主启动器调用的模块（rotate()），
    保留 root_files 登记随更新分发。
  - 每次双击唯一启动器：提权后先调 seed_rotator.rotate()（关上次宿主→cleanup_others
    清扫全部旧影子→写新 32hex seed），再把原参数透传 stealth
un.ps1；repair 用新
    seed 重建影子+启动。-Restore 不换 seed。
  - 修 %~dp0 尾部反斜杠导致 python -c 字面量语法错的坑：改用 %CD%（run.cmd 已
    cd 到包根），r'%CD%' 无尾反斜杠。CMD 纯 ASCII+CRLF。
  - 本机实测：测试副本（去 UAC 块）跑 -NoLaunch 全链路——轮换 seed 生效、
    run.ps1 收到参数、退出码透传；-Restore 不换 seed；rotate() 独立测试旧影子
    真删+二次 sweep 幂等。UAC 提权弹窗未真点（非交互 shell 拦截，如实标注）。
  - 老用户残留清理：root_files 对账只写不删，.24 升级上来的用户本地会留旧的
    「换seed启动器.cmd」；rotate() 开头加 _remove_legacy_launcher()，按特征串
    只删确认为旧启动器的同名文件（不匹配的用户文件不碰），实测删除+不误删均通过。

2026-12-13 v3.8.28.10：软件内自动更新（pyappify package_update）
  - 打包时生成官方格式 `pyappify-package.json`（全量文件 sha256 清单）与
    `dist/okww-gb-win32-update.json` 索引；清单排除用户数据（stealth.json/seed、
    configs、app.json、logs）——更新器永远不碰。
  - 更新源三处：GitHub（主）→ CNB → AtomGit；CNB/AtomGit 各建 stable Release，
    `tools/sync_mirrors.py` 推源码并覆盖上传索引+zip+sha256。
  - adapters 更新补丁按安装形态分流：zip 安装保留「关于」页更新卡片（只关启动
    自动检查防 gettext 污染）；git 开发机三处全断。两条路径均实测。
  - **package_apply 两处补丁**：① 全量包按清单写入——首测实测发现官方逻辑会把 zip 里的
    默认 stealth.json/configs 覆盖用户数据（seed 丢失），改为清单驱动后用户数据永不碰；
    ② _is_package_file/_top_folder 放行多层外壳目录（OKWW-GB/ok-ww/data/apps/ok-ww）。
  - 端到端实测：解压装机 → 本地 http 源 → update_to_version 真实下载并应用，校验
    代码升级、seed/个人设置保留、清单逐文件 sha256 一致。
  - 包根仍只有唯一启动器（用户要求，避免乱点）；救急命令写进 首次使用.txt。

2026-12-12 v3.8.28.07：修好「影子清理从来没生效过」+ 版本号两位修订位
  - **清理此前是空转的**：v3.8.28.1～.6 的 `_looks_like_shadow` 要求 `startup.py` +
    `app.json` + `python312.dll` 三者同时存在才算影子，而加载器名是按 seed 六选一
    （boot/entry/session/launch/startup/host.py），coco 的影子更是从来没有 app.json，
    于是**任何 seed 下都认不出影子，删 0 个**。用已发布的 HEAD 代码跑合成影子实测确认。
    现在改成与 seed 无关的结构判断（`python312.dll` + `app` 入口 + owner.txt/app.json/顶层 .py）。
  - 补上最后一个真实漏洞：最早期影子没有 owner.txt、coco 影子从来没有 app.json，安装目录一改名
    上面所有线索全断。新增 `_has_shadow_signature()`（解释器核心 + app 入口 + 宿主 exe +
    六选一加载器 .py），仅当 target 指向的安装已不存在（孤儿）时兜底认领；有明确外部版本号的一律
    保留，绝不误删另一项目正在用的影子。三处副本（working / 部署源 / coco）同改。
  - 归属判定补 `LEGACY_PATH_HINTS`（okww / ok-ww / mcww），老包改名也认得出来；
    新增 `_is_in_use()`：正在运行的影子跳过并如实报在 `cleanup_skipped_running`。
  - 版本号规则：上游 v3.8.28 → `.00`，本项目改动递增 `.01`…`.99`；避免字符串排序时 `.10` 排到 `.9` 前面。
    唯一实现在 `tools/version_rule.py`，`check_version.py`（CI）与 `upgrade_from_zip.py`、
    `publish_release.py` 都走它。
  - 发布纪律：`upgrade_from_zip.py` 不再自动打 tag；`publish_release.py` 要求原样输入 tag
    才发，且拒绝非两位修订位的 tag。
  - 文档全量扫描：删除“只删孤儿/旧包保留”等过时表述，修掉 README 自相矛盾的版本号与清理说明。

注：本文件是**开发记录**（技术细节、踩过的坑、每个开关的含义），不随发行包分发。
    面向使用者的说明在 首次使用.txt；版本历史在 CHANGELOG.md。
    早期把发行包叫 MCWW，自 v3.8.25.5 起统一为 OKWW-GB；文中出现的 MCWW 均指同一个项目。

==================================================================
 OKWW-GB —— ok-ww + stealth 框架 自包含整合包（开发记录）
==================================================================

文档索引
  · 首次使用.txt      给拿到压缩包的人：三步上手、快捷方式、更新、常见问题、还原
  · CHANGELOG.md      版本号规则（v<官方>.<两位修订位>）与完整更新日志
  · docs/GIT-LOG.md   每次 git 提交改了什么、为什么
  · docs/PACKAGE.md   分享包里到底有哪些文件、排除了什么
  · docs/KNOWN-ISSUES.md  已知问题与限制
  · NOTICE.md         组件来源、许可证、修改记录、源码提供方式
  · 本文件            逐次升级的技术记录、各开关含义、踩过的坑

本体版本：ok-ww 本体 v3.8.28（2026-12-12 由 v3.8.26.2 合入官方 release），
stealthfw 2.0.0、队伍工坊 1.1.4 原样保留。
当前集成版本：v3.8.37.03

双击：OKWW-GB 启动.cmd
  ├─ 自动提权（ok-ww 注入输入必须是管理员）
  ├─ 定位安装目录 → 本目录下的 ok-ww（不再依赖桌面上的那份）
  ├─ 核对影子运行时（链接指错/断链就在这一步修好，见 v3.8.25.8）
  ├─ 检测面预检（12 项）
  └─ 从影子宿主启动 ok-ww

参数（和原 patch 一致）
  OKWW-GB 启动.cmd                 正常启动
  OKWW-GB 启动.cmd -SkipCheck      跳过预检直接启动
  OKWW-GB 启动.cmd -Yes            预检有暴露项也照常启动
  OKWW-GB 启动.cmd -NoLaunch       只部署 + 预检，不启动
  OKWW-GB 启动.cmd -Restore        把 ok-ww 还原为原版（卸掉框架）
  OKWW-GB 启动.cmd -Target "路径"  指定别的 ok-ww 安装目录

目录结构
  OKWW-GB\
  ├── OKWW-GB 启动.cmd       一键启动（自提权）
  ├── 首次使用.txt           给使用者的说明
  ├── ok-ww\                 ok-ww 完整安装副本（820 MB，含自带 Python 运行时）
  │   └── data\apps\ok-ww\
  │       ├── working\       应用代码 + 已部署的 stealthfw
  │       └── python\        运行时（PySide6 / cv2 / openvino / onnxocr）
  ├── stealth\
  │   ├── run.ps1 apply.ps1  启动编排 / 部署（把 files\ 复制进安装目录）
  │   ├── files\             ★ stealthfw 的部署源（stealthfw 被删时从这里补装）
  │   ├── restore\           还原用的原版文件
  │   └── README.md STEALTH.md
  ├── tools\                 升级 / 打包 / 取证 / 部署源同步
  ├── docs\                  开发文档（本文件在其中）
  └── README.md CHANGELOG.md NOTICE.md LICENSE

两条必须记住的规矩（v3.8.25.8 因为违反它们踩过坑）
  1. `ok-ww\...\working\stealthfw` 是唯一在跑的代码；`stealth\files\...\stealthfw`
     是补装用的副本。两份必须一致 —— 改完前者立刻跑
     `python tools\sync_framework.py`，CI 也会用 `--check` 卡住漂移。
     以前两份靠手抄，结果部署源停更（缺 watchdog.py、shadow.py 还是老版本），
     「补装」等于装回旧代码。
  2. 影子运行时里 `stealth\...\working\stealth_shadow.txt` 记录的是**本机**路径。
     不要手删它、也不要手删 %LOCALAPPDATA% 里的影子目录 —— 启动器每次启动都会
     核对并改指，见下面 v3.8.25.8 那条。

相对原包做的 3 处改动（只改副本，原目录没动）
  1. run.ps1 / apply.ps1 的目录解析：优先用「本包的上一级\ok-ww」
     （原来的自动查找会命中 桌面\ok-ww），install.txt 也支持相对路径。
  2. 换了 stealth.json 的 seed → 影子运行时、中性进程名、互斥体、临时前缀
     全部重新派生，落在 %LOCALAPPDATA%\<由 seed 派生的目录名>\，
     与原来那套（%LOCALAPPDATA%\Packages\<影子目录>\）互不干扰，可同时存在。
     ★ 注意目录名和它的父目录（Programs / Cache / Packages / Components /
       Binaries）都是由 seed 随机派生的，别人的路径和你不一样，文档里不要写死。
  3. stealth.json 开关：identity.unlink_modules 打开（预检 module_list 才全绿）、
     integrate.window_sweep 关闭（这个窗口巡检会让 Qt 主窗口 3~5 秒后被关掉）。

整包搬家
  整个 OKWW-GB 目录可以直接剪切到别的盘/路径，双击启动即可——
  没有绝对路径依赖：影子运行时在 %LOCALAPPDATA% 下，搬完第一次启动时启动器会
  发现链接指的还是旧路径，当场改指（v3.8.25.8 之前这一步是坏的，会直接报
  「影子构建失败」）。

2026-12-09 升级：ok-ww 3.8.20 → 3.8.23（手动合入官方 release，非自动更新）
  - 只换应用代码：ok-ww\data\apps\ok-ww\working 下的 ok/、src/、i18n、assets、
    pyappify/、CHANGELOG、requirements.txt 全部来自官方
    ok-ww-win32-China-full-v3.8.23.zip；python 运行时与 site-packages 官方未变
    （python312.dll / python.exe 哈希一致），所以没动。
  - 原样保留：stealthfw\、stealth_main.py、stealth.json、stealth_shadow.txt、
    stealth_launch.cmd、ok_import\ok_team_workshop、configs\、logs\、cache\、
    screenshots\。
  - 重新打上的两处 config.py 改动：version = "v3.8.23"、'plugin': True
    （插件加载总开关）；另外删掉新版本自带的 'mirrorchyan_rid'（本包手动更新，
    不接 MirrorChyan 在线更新源）。
  - app.json 换成新版再把 update_method 改回 MANUAL_UPDATE；
    stealth_launch.cmd 已按新 app.json 重新生成（PYAPPIFY_APP_VERSION=v3.8.23）。
  - 适配 3.8.23 的框架变化（stealthfw/adapters.py）：
      * get_exe_by_hwnd 在 3.8.23 搬到 ok.util.win32_window，window_probe 现在
        直接 patch 那个模块（否则低权限探测挂不上）；
      * 新增 update_check 适配：关掉主窗口启动时的自动更新检查
        （影子 app 是 junction 不是 git checkout，自动检查只会报错；而且它会在
        界面语言落到 zh_CN 前先调 tr()，把 gettext 翻成 Failed 导致整个 UI 变英文）。
  - 新增 configs\ui_config.json：language=zh_CN（3.8.20 用 qfluentwidgets 默认中文，
    3.8.23 改成 AUTO 跟随系统，本机系统语言是英文，不写这个文件界面会变英文）。
  - 已验证：预检 11 项 + module_list 91 modules 全 [ok]（未提权时 elevated 一项
    按设计为 fail）；窗口标题 "Recorder v3.8.23 China"；工坊
    compatibility {'loader': 'vendored', 'helper': 'attached', 'hook': 'wrapped'}；
    新会话无 ERROR。
  - 备份：升级前的 3.8.20 备份已按用户要求于 2026-12-09 21:50 删除
    （官方 v3.8.20/v3.8.23 full 包与 OKWW-GB v1.5 都在 GitHub，可重建）。
  - 快捷方式：程序里「Create Desktop/Start Menu Shortcut」两个开关已关，
    stealth.json 里 artifacts.disable_shortcuts=true，运行时直接不写 lnk。
    启动入口只有 MCWW 启动.cmd（每次启动都双击它，它会提权→部署→预检→从影子启动）。
    想放桌面就给它建个快捷方式（右键 → 发送到 → 桌面快捷方式），不用手动设管理员，
    cmd 自己会提权。程序自动生成的 4 个 AppService*.lnk 已随备份一起删掉。
  - 打包分发：python tools\build_share_zip.py → dist\MCWW_v3.8.24_share.zip（约 300 MB）。
    会自动去掉 logs/screenshots/cache/__pycache__、本机配置（只留 ui_config.json 和
    Basic Options.json）、stealth_shadow.txt / stealth_launch.cmd、以及 stealth.json
    里的 seed —— 对方第一次启动会在他自己的 %LOCALAPPDATA% 重建影子、生成他自己的一套中性名。

2026-12-11 17:23 整包搬到 `工作区\OKWW-GB`（用户自己的操作，不是脚本）
  - 搬完 17:24 双击启动器：影子里的 5 个联接**自动改指**到新路径，程序正常起来 ——
    这就是 v3.8.25.8 修的那条（以前这种情况会报 mklink 183 + exit code 1）。
  - 新路径带一个空格（`automated software`）。实测预检 11 项照常（仅 elevated 红，未提权），
    说明空格不影响：`_junction` 用参数列表调用，不经过手工拼命令行。
    面向用户仍建议纯英文无空格路径，但不再是硬限制。
  - 旧路径 `D:\OKWW-GB` 被用户删进回收站、随后环境在原路径建了个空目录；文件没丢。

2026-12-11 17:36 核对了"影子消失"这件事（15:38 那两份）
  - 解析回收站全部 $I 记录：只有 17:27:46 删 `D:\OKWW-GB`（0.0 MB，空壳）一条。
    `Packages\c041fe3b` 与 `Cache\ba9ab1f4` **没有回收站记录** → 不是资源管理器删的，
    是被"不进回收站"的方式直接清掉的（清理/卸载残留类工具的特征）。
  - 时序：两个父目录 mtime 15:38:53 / 15:38:54；我删包本体是 16:29，且脚本第一步就报"不存在"。
  - 结论：包是本项目按用户要求删的；两份影子在之前就被别的程序清掉，具体程序无法指认。

2026-12-11 15:20 搞清楚 v1.6 的「队伍工坊」到底是什么（用户问：是不是把插件换成了 coco 的仓库）
  - v1.6 里**没有** Ryshcyn 的 ok_team_workshop 1.1.4。它的 `ok_import/ok_team_code/` 只有两个
    小文件：`manifest.json` + 68 字节的 `CharacterCodeTab.py`（一行 `from src.gui.CharacterCodeTab import ...`）。
    真正的实现在官方 `src/` 里：`src/char/Workshop.py`（联网+解析）与 `src/gui/CharacterCodeTab.py`（界面）。
    也就是说他改的是官方源码，而不是装一个插件。
  - `src/char/Workshop.py` 第 22 行：
        # MCWW: 多源合并（主源优先，其余补齐缺失版本）
        WORKSHOP_REPOS = ("wk321425/coco-ww-char-code", "yamadafz/ok-ww-char-code", ...)
    所以准确说法是：**把 coco 的仓库设为主源、把 yamadafz（我们现在用的那个）当补充源，两个合并显示**，
    不是"换成 coco"。界面上的 队伍头像 / 存档 / 拉取队伍 / 上传队伍 就是这套自己写的页面。
  - `wk321425/coco-ww-char-code` 本身**不是插件，是数据仓库**：`codes/*.zip` + `teams.json`（Actions 自动生成）
    + 静态网页 + 每队独立 json。它 fork 自上游 ok-oldking/ok-ww-char-code，给"椰果版"（coco-ww）的
    「角色代码 → 工坊」直接读，不经过别的站点。

2026-12-11 15:15 三方配队仓库的实测对比（数的是索引文件，不是看主页描述）
    | 来源 | 队伍 | 配置份数 | 最近提交 | 独家 |
    |---|---|---|---|---|
    | yamadafz/ok-ww-char-code（我们用·主源） | 54 | 82 | 2026-11-23 | 4 支 |
    | wk321425/coco-ww-char-code（coco 在线） | 50 | 71 | 2026-12-11 | 0 支 |
    | coco-ww 本地内置 | 31 | 31 | 随客户端 | 1 支（长离/绯雪/今汐） |
    | OKWW-GB v1.6 内置 | 31 | 31 | 11 月上旬 | 0 支 |
    | derek3411888/ok-ww-char-code（我们用·备用） | 7 | 10 | 2026-08-21 | 0 支 |
  - 插件主页写的"主源约 50 队 / 72 份"是 11-08 的数字；仓库 11-23 又合并了 "+10 codes"（commit
    `Merge XJTU-WW 1.3.0 offline workshop bundle`），所以实测是 54/82。主页说明比仓库旧。
  - 按角色组合去重：两边共有 50 支；我们主源独有 4 支（`Hiyuki_Suisui_Verina` 奉眠、
    `Aemeath_Denia_Mornye` 绯华永眠、`Hiyuki_Sanhua_Verina` 我不是懒狗、`Buling_Hsin_Suoming` 奉眠）；
    coco 在线 0 支独家，即它是我们的子集。
  - 版本数：8 支我们这边更多，coco 只有 `Hsin_Lily_Suoming` 多一版。更新时间：50 支共有里 39 支同日、
    9 支我们新、2 支 coco 新。
  - 结论：论覆盖，我们现在这套最全；论活跃，coco 的仓库今天还在自动提交（乐山是两边最大作者，
    39 / 40 份）。我们的主源是个人抢救镜像，停更就停在 54/82；要跟 coco 的新配队，用
    工坊「导入队伍」吃 ZIP 即可，不要改插件的 `WORKSHOP_INDEX_URLS`（那是失败切换，不是合并）。

2026-12-11 15:22 动作
  - 从 v1.6 取出唯一一支我们两个在线库都没有的配队 `Changli__Hiyuki__Jinhsi`（楽山 1.3.2，7 个文件），
    原样放进 `configs/custom_teams/`。用插件自己的 `list_custom_teams()` 验证：非提权下只能看到这 1 支
    （另外 4 支被 ACL 挡住），提权运行时应为 5 支。
  - 新增 `tools/修复配队权限.cmd`：管理员双击一次，对 `configs/custom_teams` 下每个队伍目录
    `takeown /r` + `icacls /reset /t`，把那 4 个"只有管理员能读"的目录修回继承权限。
    .cmd 用 GBK + CRLF 存盘（UTF-8 的批处理在 936 代码页下会被拆行，实测报"不是内部或外部命令"）。

2026-12-11 12:45 并入完整性核查 + 历次改动自查（用户问"更新到底有没有作用"）
  一、官方包有没有完整并进来（逐文件 sha1 对比，不是看目录）
    · 官方 `ok-ww/` 下 7344 个文件：**7307 个与本机逐字节相同**，缺失 2，不同 35。
    · 缺失的 2 个是**故意不带**的：`ok-ww-updater.cmd`、`data/apps/ok-ww/pyappify-package.json`。
      pyappify 的 `find_app_dir()` 认的就是后者，带上就等于激活整包更新链路，跑一次就把
      `config.py` 的 `plugin=True` 冲掉（工坊直接不加载）。所以本包永远不带这两个，
      并在 `tools/upgrade_from_zip.py` 里写成 `ROOT_SKIP` 常量 + 注释，不是"漏了"。
    · 35 个"不同"里：
        - `app.json`、`config.py`：我们故意改的（版本 v3.8.26.0、MANUAL_UPDATE、plugin=True）
        - `ok-ww.cmd`：**这是真漏洞**，之前一直没被升级脚本覆盖，里面还写着
          `PYAPPIFY_APP_VERSION=v3.8.23`。已用官方 3.8.26 原样覆盖，并把 `ROOT_SYNC` 写进脚本
        - 31 个 `python/Scripts/*.exe` 与 `*.dist-info/RECORD`：体积完全相同，差异只在
          末尾追加的 zip 负载的条目时间戳；把负载拆出来比 `__main__.py` 内容**完全一致**
        - `pip/_vendor/distlib/t32.exe`、`w32.exe`：本机是 859648 字节、尾部 `INGXXPADDING`，
          是原作者包用 pyappify 补过填充字节的旧件（官方是干净的 97792）。本包不用 distlib
          装包，留着不影响；没去换，避免动运行时的二进制。
    · 结论：**应用代码层面是完整并入的**（working/ 全量替换 + 逐文件校验），差的是包根两个
      更新器文件（刻意不带）和一个启动脚本（已补）。

  二、历次本项目改动，到底哪些有作用（自查，按证据分三档）
    A. 有实证：
       · 关自动更新检查 → configure 返回 `update_check: startup-check-off`，
         日志 `translation installed for zh_CN`（此前会被 gettext 污染回落英文）
       · 日志页指向真实日志 → configure 返回 `log_page: service-78aa.log`
       · 关 OpenVINO 遥测 → install 报 `telemetry: ga4-off`；`logs/shutdown_thread_dumps.txt`
         停在 12-10 17:15（补丁之前），之后再没新增
       · 禁止自动建快捷方式 → 桌面只有一个用户自建的 `OKWW-GB 启动.cmd - 快捷方式.lnk`，
         没有任何 `AppService*.lnk`
       · DeleteDC 兜底（v3.8.25.6）→ 已挂在 `apply()` 的 `dc_cleanup` 步骤里
       · 断链修复（v3.8.25.8）、3.8.26 并入 → 本轮实测通过
    B. 代码在、但无法证明效果（别当成果吹）：
       · `guard_workshop_reload`（任务中不替换角色）——要"任务运行中删/存队伍"才触发，没场景
       · `safe_team_delete`（删队伍改成 os.replace 到 .trash）——本机没有可用队伍，没验过
       · `capture_jitter` / `mutex_owner` / `overlay_class` / identity 各层——属"降特征"，
         只能证明预检里那几项收敛，证明不了"防不防封"
    C. 已撤回/证明无效（grep 确认无残留）：
       · 工坊 >800 行跳过语法高亮、`slow_ui_log`、`ui_lag_ms`、`IsHungAppWindow` 卡死取证
         （watchdog.py 只剩一行注释提到）、`hide_from_capture=false` 对照实验、
         `tools/patch_workshop_mirror.py`

  三、原作者 v1.6 的配队 vs 我们的工坊（用户最在意的一条）
    · v1.6 有 32 个配队；本机 `configs/custom_teams` 只有 5 个目录，其中 4 个是
      **ACL 拒绝访问的空壳**（就是日志里常年报警的那四个），1 个 `_probe2` 是测试残留
      → 也就是说本机工坊**实际可用配队是 0**。
    · v1.6 与我们同名的 4 个（Aemeath__Linnai__Mornye / Hiyuki__Lucilla__Suisui /
      Hsin__ShoreKeeper__Suoming / Phoebe__Verina__Zani）在 v1.6 里都是有 7 个文件的完整队伍。
    · v1.6 比我们多 28 个完整队伍 + 4 个空壳的内容；作者分布：楽山 25、cm&01… 1、
      我不是懒狗 1（Hiyuki__Sanhua__Verina，v1.6 独有）、无作者字段 4。
    · 和本机 `D:\coco-ww\configs\custom_teams`（31 个）比对：**同名 31 个、文件清单几乎一致**
      （coco 多一个 `dryrun.py.tool`）；`.py` 去掉 CRLF/LF 差异后内容相同，
      `team.json` 只差一个 `members` 字段。→ 这批配队两边同源，作者确实是从 coco-ww 那边搬的。
    · 处置建议：这些是会执行的 Python，按"单个导入 + 先读代码"来处理；
      4 个 ACL 空壳可以清掉后重导（需要管理员，可在启动器里做一次性修复）。

2026-12-12 v3.8.28.6：启动即清光旧影子
  - 需求：每次更新（新目录/覆盖）双击启动器就删掉所有旧影子，不要手动。
  - 改法：cmd_repair 从 cleanup_orphans 改为 cleanup_others；除当前外本项目全删。
  - 旧包还在也删；旧版本下次启动重建；运行中跳过；coco 影子不动。
  - 测试：current/old(live)/orphan/coco 四类，只留 current + coco。

2026-12-12 v3.8.28.5：复制型影子漏判
  - 用户现场：3.8.25/3.8.28.1 影子在，旧目录已删，自动清理没动。
  - 复现：app 为真实目录（复制降级）时 _app_target 返回 None，orphan/duplicate 都 false → 跳过；
    即使 owner=OKWW-GB。
  - 修复：target 未知但 owned（owner/版本线）且非当前 → 删；运行中由文件占用保护。
  - 测试：copy owner 删、copy 老 v3.8 删、copy coco 保留、copy v2 保留、活联接保留、孤儿联接删。

2026-12-12 v3.8.28.4：显式清理其他影子
  - 反馈：三套影子（3.8.25/3.8.28.1/3.8.28.2）都在，自动清理一个没删。
  - 原因：三个旧安装目录都还在，影子都是“活的”，按设计保留；自动只删孤儿/旧替身。
  - 新增 cleanup --purge-others：删本项目除当前外全部；owner/旧版本线认领；运行中跳过。
  - 测试：current/old(owner)/other(coco) 三套 → 只删 old；dry-run 一致。
  - 注意：测试曾误删开发影子（传错 current），已通过 parents 参数隔离；repair 已重建。

2026-12-12 v3.8.28.3：老影子按版本线认领
  - 反馈：用户删掉 MCWW_v3.8.25.0 后，旧影子 3d5b28e9 仍在；新包 .2 没删。
  - 原因：老影子无 owner.txt；按目标路径含 OKWW-GB 判断失败（目录叫 MCWW）。
  - 修复：_legacy_version 读影子 app.json 的 current_version，按版本线（OKWW v3 / coco v2）认领；
    仍认不出就保留。手动 cleanup 增加 --force-orphans。
  - 测试：MCWW v3 老影子 OKWW 删/coco 留；coco v2 老影子 coco 删/OKWW 留。
  - 未来版本：LEGACY_PREFIXES 冻结为 ("v3.8.",)，**主线升 v4 时不改**；v4 新影子靠 owner.txt。
    验证：v4+owner 孤儿删；v4 无 owner（异常）保留；coco v2 老目录保留。

2026-12-12 v3.8.28.2：覆盖安装与双项目共存
  - 覆盖安装：路径不变 → 旧影子不是孤儿，之前清不到。新增 duplicate 判定：
    app 目标 == 当前安装且 root != 当前 root → 视为旧替身，删除。
  - 跨项目：影子写 owner.txt（OKWW-GB / coco-ww-GB）；清理只处理 owner 匹配；
    老影子无 owner 时按目标路径含项目名判断，判断不了跳过。OKWW 与 coco 各自独立 seed，
    不会使用对方的影子。
  - 安全：删除顺序改为“先删文件、再摘联接”，宿主 exe 在跑时第一步失败即退出，避免半残。
  - 测试：覆盖替身/本项目孤儿/对方项目（带 owner 与老影子）/活影子四类，只删前两类。

2026-12-12 v3.8.28.1：影子回收
  - 问题：新包 stealth.json 去 seed，换包必生成新影子；旧影子指着的安装删掉后，旧影子永久残留。
  - 方案：不做“自动偷旧影子”（两个版本可能同时在用，抢 app 联接会让先启动的指错目录）；
    改为启动时自动清理**孤儿**：结构完整且 app 联接目标缺失才删，指向仍存在安装的一律跳过。
  - 实现：shadow.cleanup_orphans（naming.shadow_parents 覆盖 5 个池；rmdir 删联接，不跟目标）；
    cmd_repair 构建后调用；新增 `python -m stealthfw cleanup [--dry-run]`。
  - 测试：合成孤儿/活/当前三种影子，只删孤儿；dry-run 本机空列表。
  - 文档：README/首次使用/MAINTENANCE 写清“自动清理只删孤儿”、复制 stealth.json 复用、
    手动命令；并说明为什么不做自动抢影子。

2026-12-12 v3.8.28.0：跟上官方 3.8.28
  - 用 tools/upgrade_from_zip.py 合入官方包：新增 4 / 变更 42 / 清理 302 个 __pycache__。
  - 官方新增「4.0 前瞻兑换码」任务（12-14 到期）、ok-script 3.0.27b1、云游戏改 CDP 直控
    Chrome/Edge、精简 OpenCV/OpenVINO。
  - 踩坑 1：官方包不带 tests，升级脚本按“非官方文件”删除，实际本来就没有 tests；OKWW 的
    CI 也不跑单元测试，只做编译/双份一致/版本/卫生四项检查。
  - 踩坑 2：新任务浏览器控制懒加载 websockets，旧运行时没有。python312.dll 与官方一致，
    因此只从官方包补入 websockets 17.4，不整目录替换 python。
  - 踩坑 3：官方包根新增 ok-ww-updater.cmd / pyappify-package.json，必须继续排除，
    否则 pyappify 整包更新会覆盖 config.py 的 plugin=True。
  - 验证：CI 四项通过；隐蔽层自检 11/12（elevated 未提权）；实启动标题
    Recorder v3.8.28.0 China、日志 runtime init v3.8.28.0、关闭正常、无更新检查记录。
  - 事后加固：新增 tools/check_runtime_deps.py（打包前查 websockets，缺库直接中止）；
    upgrade_from_zip 默认拦截“官方没有的非缓存文件”删除（--allow-delete 才放行），
    PRESERVE 增加 tests。
  - 更新与影子的关系（2026-12-12 核对代码后确认）：换包不会删除旧影子；新包 `stealth.json`
    去 seed，首次启动生成新 seed → 新影子，旧影子弃用但不自动清理。若复制旧
    `working\stealth.json` 到新包，同 seed 会复用同一影子，`shadow.build` 发现 app 联接
    指向旧路径会自动摘掉并改指新包。README 原先“会沿用原 seed”的说法不准确，已修正。

2026-12-11 12:22 v3.8.26.0：跟上官方 3.8.26（本项目第一次随官方发版）
  - 流程：`tools\upgrade_from_zip.py "<官方 full 包>"` 先预览 → `--apply` 执行。
    计划是「新增 2 / 变更 11 / 删除 299」。删除项逐条核对过：**299 个全是 __pycache__ 的 .pyc**
    （脚本把本地编译缓存当成"新版没有的文件"），没有删掉任何源码。
  - 官方这版真实改动（自己 diff 出来的，不是抄更新日志）：代码只有 3 个文件
      * `ok/device/DeviceManager.py`：`end_child_session` 增加 `_child_session_started` 判定，
        只注销本程序启动的 Windows 子会话，OK-Manager 共用的那份（以及里面的游戏）不再被带走
      * `ok/ui/qt/child_session/child_session_tab.py`：启动子会话时补 `mark_child_session_started()`
      * `ok/ui/qt/kit/tabs.py`：重写 `_TabText`，放不下就 elide + tooltip（左右各留位避免错位）
    其余是六份 CHANGELOG、README、`readme/demo.webp`、`readme/demo_en.webp`。
    "ok-script 升到 3.0.26" 只能采信官方日志：仓库里是 vendored 源码，没有版本号可本地核对。
  - 隐蔽层**不需要适配**：注入点（`ok.util.win32_window` / 日志页 / update_check / OpenVINO 遥测 /
    工坊护栏）都不在这三个文件里。预检 11 项与升级前逐项一致，工坊 compatibility 不变。
  - 升级脚本重打了 `config.py`（version=v3.8.26.0、plugin=True、去 mirrorchyan_rid）与
    `app.json`（v3.8.26.0 + MANUAL_UPDATE）；`stealth_launch.cmd` 由 prepare 重新生成。
  - 验证：`run.ps1 -NoLaunch` 11 项（仅 elevated 红，未提权）；实启动窗口
    `Recorder v3.8.26.0 China`；日志 `ok:runtime init v3.8.26.0`，无 ERROR/Traceback。

2026-12-11 12:20 分析原作者 luisy686 的收尾版 OKWW-GB v1.6 —— 结论：不合并任何代码
  - v1.6 = 官方 ok-ww **v3.8.20** + 同一份 stealthfw 2.0.0（文件时间 12-05/12-07，与我们两版前的
    起点同源）+ 作者自己加的一堆东西：
      * `ok_import/ok_auto_farm` 1.0.0（自动打本：TowerTask / MatrixTask / WastesTask）
      * `ok_import/ok_run_record` 1.0.1（跑轴记录）、`ok_run_replay` 1.0.0（跑轴复盘）
      * `ok_import/ok_team_code` 1.0.0 —— 注意这是**旧版**工坊，我们用的是 ok_team_workshop 1.1.4
      * `src/endgame` 15 个、`src/recorder` 13 个、`ok/ui` 13 个（配套界面与回放）
      * `assets/char_heads` 70 张角色头像、`configs/custom_teams` 224 个配队、
        `configs/custom_team_variants` 54 个
  - 价值判断（写下来避免以后重复分析）：
      * 隐蔽层：**0**。同源，而且我们这边多出日志页修复、遥测关闭、更新检查关闭、工坊护栏、
        安全删队伍，以及 v3.8.25.8 的断链修复。
      * 游戏本体：**负**。3.8.20 落后我们 6 个版本，合进来等于回退。
      * 新功能：作者在 release 里自己写"完全没有经过测试，有很多未修复的 bug"；这批功能正是
        coco-ww 那条线在做的事，按项目划分不并入本包。
      * 唯一有残余价值的是**数据**：70 张角色头像（给 coco 侧的组队/打本界面用）、
        224 个社区配队（工坊可直接导入，但配队是会执行的 Python，必须逐个看过再用）。
  - 因此：okww-gb 不引入 v1.6 的任何代码；需要配队时按"单个导入 + 先读代码"处理。

2026-12-11 01:00 v3.8.25.8：修「整包搬家后启动器直接 exit code 1」
  现象：把 D:\MCWW 改名成 D:\OKWW-GB 之后双击启动器，黑窗口走到
        「检查影子运行时」就停：
          [warn] 影子运行时缺失，正在构建
          python.exe : shadow build failed: mklink /J: ▒▒▒
          ... run.ps1:117 char:23 ... NativeCommandError
          [exit code 1]
        照着上一版文档删了 stealth_shadow.txt / stealth_launch.cmd 和
        %LOCALAPPDATA%\Packages\ 下那个影子目录，依旧一样。

  真正的成因（三个 bug 叠在一起，少修一个都还是失败）：
  1) 影子目录里留的是**断链 junction**。影子位置由 seed 派生，改名不会变，
     所以 %LOCALAPPDATA%\...\04dbc5c6\Lib 仍然指向已经不存在的 D:\MCWW，属断链。
     断链的 os.path.isdir() 返回 False → shadow._junction 以为「没有旧链接」，
     不去 rmdir → mklink 报「当文件已存在时，无法创建该文件」(WinError 183)
     → copytree 兜底也报同样的 183 → 整条影子链断掉。
     判断存在性必须用 os.path.lexists()（断链也是 True），摘链接必须走 os.rmdir()
     （rmdir 只删链接本身，rmtree 会跟进去删目标内容）。
  2) 错误信息被吞成空白。mklink 的中文报错是 GBK，原代码用
     subprocess(..., text=True) 让 Python 按 UTF-8 解码，直接抛 UnicodeDecodeError，
     读线程死掉，stdout/stderr 都是空 → 用户只看到「mklink /J: 」后面一片乱码。
     改为按控制台代码页解码（oem → mbcs → utf-8 逐级降级）。
  3) PS 5.1 把子进程的 stderr 当终止性错误。run.ps1 在
     $ErrorActionPreference='Stop' 下写 `$prep = & $python ... 2>&1`，python 往
     stderr 写一行，PowerShell 就抛 NativeCommandError 并**终止脚本** ——
     所以后面「改用复制模式」「写构建日志」的兜底一步都没执行，只留下一行
     exit code 1。改成调用前临时把 EAP 调成 Continue、调用后还原。

  改法（只动 stealthfw 与启动脚本，ok-ww 官方代码没碰）：
  - shadow._junction：lexists 判断存在性 → 断链/指错先 os.rmdir 摘掉 → mklink
    → 仍失败再 copytree（先清扫同名残缺目录）。失败信息按代码页解码后保留原文。
  - shadow.is_ready：不再只看 isdir，改为核对链接**实际指向当前这份安装**
    （realpath / 复制标记）。否则搬到新路径后，旧链接还连着搬家前那份目录时，
    启动器会一声不响地拉起旧副本。
  - 复制模式（mklink 建不出来时）在影子目录写 .okwwgb-origin 标记，
    下次启动才知道这份副本是谁的，不会每次启动都重抄 700MB。
  - stealthfw 新增 `python -m stealthfw repair`：只核对/修复影子链接，不重新
    装各层（避免启动器进程里把日志脱敏、痕迹清理重复跑一遍）。
  - run.ps1：每次启动都跑 repair（链接都对时什么都不做，增量约 1 秒），
    没通过就 --force 再来一次；彻底失败时打印 4 条排查顺序并以 exit 4 退出，
    不再出现「一句话都不说就没了」。
    顺便踩到第二个坑：PowerShell 的 `Test-Path` 对**断链的目录联接仍然返回 True**
    （FileSystem 提供程序只看条目在不在），所以第一次改完启动器照样打 [ok]、
    实际一启动就崩。判断改成 `[IO.Directory]::Exists()` + repair 的退出码。
    另外 prepare / repair 必须在 working 目录下调用（`-m stealthfw` 靠 cwd 找包），
    旧的 prepare 调用点带 Push-Location，一旦漏掉就会 "No module named stealthfw"；
    现在由 Invoke-FramePython 统一负责切目录。
  - 删除 `shadow_copybuild.py`（第二个影子构建器，与 shadow.py 重复且各自演化，
    正是它能修 A 不能修 B 的来源）。复制兜底统一收在 shadow._junction 里。
  - 删除 `apply_fix.ps1` + `安装补丁.cmd` + `working\shadow.py`（v3.8.25.7 时
    临时发的补丁安装器；它同样踩了上面第 3 条，而且把 D:\MCWW 写死在提示里）。
    现在启动器自己会修，不再需要单独装补丁。
  - 新增 `tools\sync_framework.py`：把 working\stealthfw 单向同步到
    stealth\files 部署源（stealth.json 去掉 seed）。CI 用 --check 卡住漂移。
    同步前的实况：部署源缺 watchdog.py、shadow.py 与 __init__.py 都是 12-05 的
    老版本、stealth.json 里还留着作者的 seed（补装等于装回旧代码 + 全员同名）。

  验证（本机仓库，影子目录 %LOCALAPPDATA%\Programs\<seed目录>）：
    · repair 前：Lib/DLLs/Scripts/tcl/app 全指向 D:\MCWW（断链）
    · repair：5 个 junction 全部重建为 D:\OKWW-GB，exit 0
    · 再跑一次 repair：全部 "exists"，不改任何东西（幂等）
    · run.ps1 -NoLaunch：11 项预检只 elevated 一项 fail（未提权，按设计）
    · 直接跑 stealth_launch.cmd：窗口标题 "Recorder v3.8.25.7 China"，
      logs\service-78aa.log 无 ERROR/Traceback，关闭正常

  顺手修的口径错误（都是文档撒谎，不是新 bug）：
    · README/首次使用写「12 项预检」，实际 selfcheck 是 11 项
    · README 写影子在 %LOCALAPPDATA%\Local\Binaries\，实际父目录由 seed 在
      Programs/Cache/Packages/Components/Binaries 里随机取
    · README.txt 改名 docs\DEVLOG.md（本文件），发行包里不再带开发记录

  新增 tools\publish_release.py：发布说明直接从 CHANGELOG 对应小节取，凭据用 git 的
  凭据助手（不落盘），资产上传后一律 GET 复核。原因是这台机器上 GitHub 的写请求
  （POST/PATCH）会回 500 但实际已经生效（TLS 中间人网络环境），只看状态码会误判成失败。

2026-12-10 21:45 v3.8.25.1：移除卡死看门狗
  - `IsHungAppWindow` 那套从未抓到过现场（窗口卡死时 Python 线程一起停住；外部
    py-spy 因 unlink_modules 认不出进程），整段删除，stealth.json 的 diagnostics 一并去掉。
  - watchdog.py 只留“插件加载后安装护栏”这一件事，装完线程即退出。
  - 保留：安全删队伍、任务运行中不替换角色。

2026-12-10 17:52 撤回“切换卡顿”相关的全部尝试
  - 撤回：插件 WorkshopTab.py 的 >800 行跳过着色（已恢复插件原样）、
    watchdog 里的 slow_ui_log 计时、ui_lag 事件循环监控、stealth.json 的
    diagnostics.slow_ui_log / ui_lag_ms 两个键。
  - 保留：卡死取证（hang_dump）、工坊护栏（任务中不替换角色）、安全删队伍
    （os.replace 到 .trash）、日志页路径、自动更新检查关闭、OpenVINO 遥测、
    禁止自动建快捷方式。
  - 结论：切换卡顿定位到编辑器重绘层，不属可安全修复范围，停止折腾。

2026-12-10 17:40 修“切换队伍顿一下”（插件侧，不碰 ok-ww / 不动隐蔽层）
  - 实测：QSyntaxHighlighter 在 setPlainText 时逐 block 跑正则，252 行 12ms、2016 行 91ms、
    4032 行 184ms、上万行 500ms+，全在 GUI 线程 —— 这就是“点一下顿一下”的来源。
  - 修法：在插件自带的本地补丁区（WorkshopTab.py 的 `# >>> ok-workshop extras ...`，
    插件自更新会整段保留）加阈值 _OK_WORKSHOP_HIGHLIGHT_LIMIT = 800：超过 800 行不着色，
    纯文本显示；小文件照旧有颜色。实测同样 4032 行，加载从 184ms 降到 12.8ms。
  - 隐蔽层的 window.hide_from_capture 曾临时改成 false 做过对照，已还原为 true 并提交。

2026-12-10 17:45 版本库
  - D://MCWW 现在是 git 仓库（本地，无远程）：45.3 MB / 873 个文件 / 基线标签 v3.8.25。
  - 收录：ok-ww 代码 824 个、stealthfw 36 个、队伍工坊源码+补丁、tools、文档。
  - 不收录：python 运行时（724MB）、dist、logs/cache/screenshots/configs、
    stealth_shadow.txt / stealth_launch.cmd（本机生成）、__pycache__。
  - 注意 working/.gitignore 里官方忽略了 ok_import/，工坊是用 git add -f 强制纳入的。

2026-12-10 17:15 工坊切换卡顿的测量手段
  - 日志里没有任何 >80ms 的工坊切换记录 → 点选/加载代码本身不慢，顿感来自界面重绘。
  - 新增 ui-lag 监控：MainWindow 构造完成后装 QTimer(100ms)，事件循环被拖慢
    >120ms 就写一行 “ui event loop lag N ms”。开关 diagnostics.ui_lag_ms。
    （configure 阶段 QApplication 还没创建，直接建 QTimer 不生效，所以挂到 MainWindow 构造之后。）
  - 工坊函数计时阈值从 80ms 降到 40ms。

2026-12-10 15:05 升级 v3.8.25 + 工坊切换计时
  - 官方 3.8.25 改动 14 个文件：ok-script 3.0.24、RDP 下显卡检查异步化、WGC 切窗竞态、
    日常副本内重登修复、技能冷却 OCR 暗色回退。ok/ 只动了 start_controller、
    DeviceManager、hwnd_window、gpu_driver_settings，stealthfw 注入点全部照旧。
  - 新增 diagnostics.slow_ui_log：给工坊 _team_selected/_member_selected/
    _load_editor_code/_refresh_team_list 加计时，超过 80ms 写一行
    “workshop xxx took N ms”到日志，用来定位“切换队伍卡顿”。

2026-12-10 14:45 针对“F9 暂停后删队伍必卡死”的处理
  5) 安全删除：工坊删队伍原来是 GUI 线程里直接 shutil.rmtree，目录 ACL 异常/被占用
     时整个界面一起卡住。新增 integrate.safe_team_delete（默认 true）：
     先同盘 os.replace 秒移到 configs\custom_teams\.trash\<名字>-<时间>（只改父目录项，
     不碰子项 ACL），真正删除丢给后台线程；移不动就退化成后台删除。界面立刻返回。
     想恢复原行为：stealth.json 里 "safe_team_delete": false。
  6) 卡死取证工具：tools\dump_hang.cmd（双击、UAC 点“是”）。用 py-spy 从进程外抓
     Python 堆栈，写到 MCWW\hang-<时间>.txt 并自动打开记事本。窗口卡死时日志线程
     也会停，只有它能拿到现场。
  7) watchdog 启动时会往 logs\watchdog.log 写一行心跳，用来确认它确实起来了。

2026-12-10 13:20 追加：卡死取证 + 工坊护栏（同样只改 stealthfw）
  3) 卡死取证：新增 stealthfw\watchdog.py，后台每 2 秒用 IsHungAppWindow 检查
     自己的主窗口（任务管理器“未响应”同款判断），持续 >8 秒就把全部线程堆栈
     写进 logs\hang-<时间>.log。窗口卡死时日志线程本身也会停，只能靠这个现场快照。
     开关：stealth.json 的 diagnostics.hang_dump / hang_seconds。
  4) 工坊护栏：工坊删/存队伍会在 GUI 线程里 _reload_live_team_code，把战斗中
     已实例化的角色对象替换成新类 — 战斗线程还在用它们，最可能卡死在这里。
     新增 integrate.guard_workshop_reload（默认 true）：任务运行中跳过替换并记日志，
     下次开始任务自然用新代码。运行时给 WorkshopTab 挂补丁，插件文件不改。

2026-12-10 13:10 修两个实际影响使用的毛病（都在 stealthfw 里，没碰 ok-ww 代码）
  1) 日志页空白：ok-ww 的日志页默认读 logs\ok-script.log，而 stealthfw 第 3 步
     把日志改成了 activity-699a.log，页面永远显示“等待 ok-script.log”。
     新增 adapters.patch_log_page()：把日志页的默认路径指到真实文件。
  2) 关程序卡死/未响应：OpenVINO 的 GA4 遥测把 urlopen 丢进线程池且没设超时，
     网络不通时退出会一直等（logs\shutdown_thread_dumps.txt 里能抓到：
     backend_ga4._send_func -> urlopen -> socket.create_connection）。
     新增 adapters.patch_openvino_telemetry()：把 _send_func 置空，退出恢复正常，
     顺带满足“关遥测”。install() 里新增 telemetry 一步，configure() 里新增 log_page 一步。
  说明：工坊“删除队伍”本身在日志里没有异常记录（插件删除不打日志）；12:25 那次
  “卡死”的实际时间线是 12:25:48 关窗口 → 12:25:51 强制退出，属于上面第 2 条。

2026-12-09 22:12 再升一级：v3.8.23 → v3.8.24（同样只换应用代码）
  - 官方改动仅 12 个文件：CHANGELOG 六份、config.py、src/OnnxYolo8Detect.py、
    src/globals.py、src/task/{CultivationTask,FarmEchoTask,GalGameTask}.py；
    ok/ 框架与 python 运行时一字未动，stealthfw 的注入点全部照旧。
  - config.py 重打：version = "v3.8.24"、'plugin': True、删 mirrorchyan_rid。
  - app.json 换成 v3.8.24 + MANUAL_UPDATE；stealth_launch.cmd 已重新生成。
  - 已验证：日志 ok:runtime init v3.8.24、窗口标题 "Recorder v3.8.24 China"、
    translation installed for zh_CN、工坊兼容层正常、无 ERROR、且没有再生出任何 lnk。
  - configs\custom_teams\Hsin__ShoreKeeper__Suoming 这个目录 ACL 拒绝访问
    （工坊 22:00 导入留下的空目录），备份/读取会跳过它，新版运行不受影响。

已验证（2026-12-05）
  - 定位：<MCWW 目录>\ok-ww（不是桌面那份）
  - 影子：%LOCALAPPDATA%\Local\Binaries\ccc4268b\ClientHost.exe
          app/Lib/DLLs/Scripts 四个 junction 全部指向 MCWW\ok-ww\...
  - 预检：11 项全部 [ok]，含 module_list 90 modules、environment clean、
          command_line/working_directory 均为中性路径
  - 运行：ClientHost.exe 存活，窗口标题 "Notes v3.8.20 China"，40 秒稳定
  - 原目录未动：Desktop\ok-ww 的 stealth_shadow.txt 仍指向 Packages\<影子目录>\SessionHost.exe

注意（与框架本身无关的两点）
  - 原包 README 里的那句结论仍然成立：客户端伪装只能去掉黑名单式命中，
    内核加载回调 / 内存字符串 / 行为统计这三层覆盖不到。
  - 如果以后想更换中性名字，删掉 MCWW\ok-ww\...\working\stealth.json 里的 seed 键，
    下次启动会重新生成一套，并重建影子运行时。
------------------------------------------------------------------
 团队工坊（ok-team-workshop 1.1.4 插件）
------------------------------------------------------------------
恢复旧版 OK-WW 的「角色代码 / 团队配队工坊」：浏览社区配队、一键导入、
按角色编辑自动化代码、导出分享，并在内置代码与导入代码之间切换。

  位置         左侧导航「团队工坊」（插件自带页签，和任务/计划任务/日志同级）
  插件目录     ok-ww\data\apps\ok-ww\working\ok_import\ok_team_workshop\
  安装方式     已预装；把 zip 解压到 ok_import\ 下、目录名必须是 ok_team_workshop
  版本         1.1.4（manifest: file_name=ok_team_workshop，script_name=队伍工坊）

功能
  · 工坊浏览：按队伍/角色/作者/描述搜索，查看版本与详情
  · 一键导入：下载配队 ZIP，预览确认后导入并自动重载
  · 团队管理：新建、删除、导入本地 ZIP、导出配队
  · 代码编辑：按角色改自动化代码，可保存为导入代码，或重置回内置代码
  · 内置/导入切换：单个队伍切换，也可一键切换全部队伍
  · Ask AI：把当前代码和提示词复制到剪贴板，交给 AI 修改
  · 插件内更新：左侧「更新插件」检查 GitHub Release 并暂存，重启生效

日志确认（logs\ok-script.log）
  Loading imported script '队伍工坊' from ...\ok_import\ok_team_workshop
  ok-workshop compatibility: {'loader': 'vendored', 'helper': 'attached', 'hook': 'wrapped'}

注意事项
  · 目录名与 manifest 的 file_name 必须一致（ok_team_workshop，下划线），
    否则主程序直接跳过，日志只留一行 Plugin folder must match its manifest file_name
  · 配队本质是 Python 代码，导入前请确认来源可信，重要配队先导出备份
  · 插件只增加一个页面，不改主程序、不读游戏内存
  · 更新/删除：退出 OK-WW 后替换或删除 ok_import\ok_team_workshop，再启动
## v3.8.30.22 开发记（2026-12-14，隐蔽层强化）

- verres.py 构建器核心坑：VS_VERSIONINFO 的 wLength 必须含 6 字节节点头，
  少算则 OS 解析器拒收而自写解析器（同约定）自洽通过——版本资源构建必须
  用 OS 读回（VerQueryValue）校验，自解析通过不算数。修复后与 pythonw 原版
  资源逐字节一致（952B / 0 diff）；GetFileVersionInfo 返回的 blob 根节点外
  有对齐残留尾数据，按 root wLength 解析可安全忽略。
- 语言变体：pythonw 资源 lang=0x0000、conhost(中文系统)=0x0804，UpdateResource
  必须把两种语言都覆盖，否则任务管理器可能仍读旧 "Python" 变体。
- 标题拦截：正则 `v?` 收紧为 `[vV]?`（大写 V 变体漏拦，真实 PySide6 窗口测试
  抓到）。Qt 源头包装（QWidget/QWindow）是根治，巡检只做兜底。
- run.ps1 补 Defender 排除块（此前仅注释声称、未实现）：Add-MpPreference 幂等
  + 失败不阻断；非管理员会话读取排除项返回 N/A，验证需提权。
- 磁盘层面边界（设计定位）：隐蔽的是运行面（进程/命令行/窗口/遥测/日志），
  影子目录里 python312.dll 等文件名可见——防刻意翻盘取证不在本机制范围。

## v3.8.30.23 开发记（2026-12-15，图标/痕迹/扩池）

- verres 图标资源替换的两个新坑：
  1. LoadLibraryExW 不设 restype → HMODULE 被默认 c_int 截断成负数，回传
     符号扩展成错地址，枚举静默失败（err=0、回调零触发）——与
     BeginUpdateResource 同源，**所有返回句柄的 API 必须显式 c_void_p**；
  2. 组图标与位图的 (name, lang) 可能完全相同（pythonw 组=序号1、位图=序号
     1..12），按 (name, lang) 合并列表会把位图当组删，第二次 UpdateResource
     必炸 87 并级联 1359——**图标条目必须三元组 (rtype, name, lang)**。
- 删除图标用 UpdateResource(lpData=NULL)，所有 type/name/lang 组合都要枚举
  （EnumResourceNames × EnumResourceLanguages）。
- Qt 图标补丁：QPixmap 在 QApplication 创建前实例化会让 Qt 直接 abort
  （进程级硬崩，stdout 缓冲全丢，表现为 exit 127 + 0 字节输出）——包装器
  必须在调用时懒构建图标，apply 阶段只装包装。
- owner.txt hex 化：保持项目级确定性（不能 per-install 随机），_owner 同时
  兼容旧明文；跨项目防互删锚点不变。
- 位置池扩到 12：shadow_parents() 池化扫描天然覆盖迁移；同 seed 派生结果
  会因词池长度变化而重派 → 旧影子由 cleanup_others 全池扫描清掉。

2026-12-15 v3.8.30.24：换seed启动器（一次启动 = 一套全新身份）
  - 包根新增「换seed启动器.cmd」+ seed_rotator.py（维护者同意入包，root_files 登记：
    build_share_zip.py root_names 加入两项，collect 自动收录进 zip）。
  - 流程：psutil 按 exe 完整路径精确杀上次宿主（缺失降级 taskkill 按名）→
    stealthfw.cleanup_others 清扫全部位置池旧影子（结构识别不依赖 seed、owner hex
    锚点防跨项目误删、junction 只删链接、in-use 保护）→ 新 32hex seed 写
    stealth.json（其余键原样保留）→ 调主启动器，repair 二次清扫兜底。
  - stealthfw 不可用降级为定点删除 stealth_shadow.txt 记录的影子，不拦启动。
  - --no-launch 参数：只换 seed 不启动（测试/排障用）。
  - 本机实测：dry-run 识别正确 → --no-launch 真实轮换（旧影子 04dbc5c6 删除、
    seed 更换、9 键保留）→ 二次 sweep 结果为空（幂等删干净）；cmd 纯 ASCII+CRLF。
