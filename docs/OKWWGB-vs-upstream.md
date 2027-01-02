# OKWW-GB 对原版 ok-ww 的改动总账（v4.0.7.01，2027-01-03 修订位轮：内置插件更新）

> 基线：官方 `ok-ww-win32-China-full-v4.0.7.zip`（2027-01-02 同步；含 v4.0.6）。
> 本项目版本：**v4.0.7.01**（版本规则：`<官方三段>.<两位修订位>`；2027-01-03 修订位 +1，官方基线仍 v4.0.7；上一已发布 v4.0.7.00：tag `v4.0.7.00`→`31ac9fd`）。
> 比对口径：`git ls-files` 的 `ok-ww/data/apps/ok-ww/working/` 与官方 zip 同前缀
> 逐文件比对，内容先做 CRLF→LF 归一；不含 `python/` 运行时与 `__pycache__`/`.pyc`。
> 本次实测（2027-01-02 rev7 后口径）：**上游改动文件 22 个（rev5 新增登记 MainWindow.py、imported_tabs.py；rev7 新增 ok/task/task.py、src/task/SquareUpTask.py）；自有新增/替换文件 328 个（`git ls-files working/`
> 中官方 zip 无同名路径者：内置插件 246 个 = coco 176 + 工坊 16 + ok_cube_duel 42 + ok_cloud_pointer_lock 4 + ok_darts 8、stealthfw 25 个、其它 6 个、`assets/images/` 51 张角色特性参考图）+
> `assets/char_heads/` 121 张（随包且受保护；含 2026-12-24 补的 Anna.png、2026-12-30 补的 `circles/Baizhi.png`、2027-01-01 补的 `cards/` 46 张实拍卡面；合计 449 个跟踪文件）；上游缺失 0 个**
> （上游 v4.0.1 自身已删除 `RahaiBlocksTask.py` / `rahai_blocks.py`，本项目不再携带；
> `GalGameTask.py` 按维护者要求保留，见下）。
>
> **发布状态（2027-01-03 00:58）**：v4.0.7.00 维护者审核通过并已发布（tag `v4.0.7.00` → `31ac9fd`，rev9 发布构建；含内置 ok_coco_battle v3.0.8 / 工坊 v1.4.1 rev2 / ok-cube-duel 1.2.6 等）；下文各增补里的「待审核」为当时快照。
> **v4.0.7.01（2027-01-03，已发布）**：维护者 2027-01-03 01:48 审核通过，tag `v4.0.7.01` → `84c9ff0`（GitHub Release 四资产 + CNB/AtomGit stable）；修订位 +1——内置 coco v3.0.9（重开/暂停菜单快速刹停）/ 工坊 v1.4.2（列表已导入标注）/ 云视角锁 v1.1.0（上游热切换重构）；宿主补丁文件无变化（仅 `config.py` 版本行重算）。
> 本文件是"改了上游什么"的逐文件权威清单，与 `开发者工作流程.md` **§2.1**（一页摘要）/§12、
> `tools/host_patches/manifest.json` 配套。同步上游后必须按本表核对；`host_patches` 哈希一律 LF 归一口径（`norm_sha`）。
> 加密发行方案已停用并存档于 `docs/加密发行方案存档-2026-12-24.md`（不在本表范围）。

## 一、总览

| 类别 | 数量 | 位置 | 同步保护 |
|---|---|---|---|
| 上游原文件改动（已登记） | 22 | `tools/host_patches/manifest.json`（23 条 = 22 条上游文件 + 1 条仅保留文件 GalGameTask.py） | `upgrade_from_zip` 自动重打；官方动同文件则 exit(3) 人工移植 |
| 自有替换/保留文件 | 3 | `working/src/task/{BossBook,BookSelect,GalGameTask}.py` | `PROTECTED_SUBPATHS` 前缀保护（防「官方没有就删」）；`BossBook`/`BookSelect` 另列 `OURS_ONLY_SUBPATHS`（防官方同名文件重铺覆盖，2026-12-25 补）；`GalGameTask` 另有 host_patches 登记 |
| stealthfw 自有层 | 25 个 py | `working/stealthfw/` + `stealth/files/`（部署源；2027-01-02 新增 `updater_core.py`/`updater_gui.py` 独立更新窗口） | `PRESERVE`；改后跑 `sync_framework.py` |
| 启动器/隐蔽根文件 | 2 | `working/stealth.json`、`working/stealth_main.py` | `PRESERVE`（seed 不入库） |
| 首页背景 | 1 jpg | `working/assets/home_background.jpg` | `PROTECTED_SUBPATHS` |
| 插件头像资源 | 121 png | `working/assets/char_heads/`（根目录 59 张含 Anna.png + circles 1 张 `Baizhi.png` + cards/variants 61 张含 2027-01-01 自 coco-ww v4.0.18 补的 46 张实拍卡面） | `PROTECTED_SUBPATHS`（gitignore，随包发布） |
| 工坊特性参考图 | 51 png | `working/assets/images/`（coco-ww 角色特性参考图，`coco_annotations.json` 引用） | `PROTECTED_SUBPATHS`（2027-01-02 rev6 补，随包发布） |
| 内置插件 | 5 个插件 | `working/ok_import/ok_coco_battle`（v3.0.9，内置 176 文件与插件仓一致：镜像 v4.0.19 + 2 新特征模板 + 桥接层快速刹停）；`ok_team_workshop`（v1.4.2，16 文件，无自更新代码，v4.0.19 定位「刷4C」/老包场景，列表已导入/将覆盖标注）；`ok_cube_duel`（发布版 1.2.6 = 上游 Ryshcyn/ok-cube-duel v1.2.5 + OKWW-GB 规则补丁 rev1，42 文件，与官方原生任务 `exclusive_group` 互斥，插件页描述注明分工）；`ok_cloud_pointer_lock`（上游 Ryshcyn/ok-cloud-pointer-lock v1.1.0 适配版，4 文件）；`ok_darts`（上游 Ryshcyn/ok-darts v1.0.3 适配版，8 文件，默认关） | `PRESERVE`；前两个走插件仓两步同步（§13/§13b），后三个是第三方上游、只在工作区本地仓维护（§13c，不推本项目 GitHub） |
| 包根文件/目录 | 7 项 + `stealth/` | 见 §五 | `root_files` 登记 + 启动器对账 |
| 仓库 tools / docs | `tools/` 顶层 14 py + 2 cmd、`host_patches/files/` 21 py + po/mo/清单；`docs/` 9 md（另有 `tools/tests` 19 py、`docs/release-notes` 44 md） | `tools/`、`docs/` | 不进包，随仓库走；发布正文只用 `docs/release-notes/<tag>.md` |

## 二、上游原文件改动（22 个，全部已登记 host_patches）

登记表 `tools/host_patches/manifest.json` 共 23 条：22 条针对上游存在文件 + 1 条
`src/task/GalGameTask.py`（上游 v3.8.39 已删除，按维护者 2026-12-24 要求保留，转为保护文件）。
每条含 `base_sha1`（官方 zip 内容 LF 归一）与 `patched_sha1`，副本在 `tools/host_patches/files/<path>`。

| # | 路径 | 改动内容 |
|---|---|---|
| 1 | `config.py` | 版本行跟踪 + Moonlight 串流组（默认停用）+ 浏览器串流（云玩加）配置页（已停用）+ 浏览器/云游戏组 + `global_configs` 注册 + `windows` 三分支；保留 `GalGameTask` 在 onetime_tasks 列表；`plugin=True`、`version` 由 `upgrade_from_zip.patch_config` 写；v4.0.1.14：About 页 `links` 改本项目——`github`→`https://github.com/Moore-king/OKWW-GB`、去掉 `discord`、加 `qq_group`→`https://qm.qq.com/q/k7bwyq5zpe`（faq 不变）；**v4.0.3.00**：并入上游 `Mouse Lock Mode`（云游戏锁定鼠标模式，默认 `Fake Lock (legacy)` 旧行为，`cloud_config_option` 默认/类型/说明）与 `onetime_tasks` 新增 `MainQuestTask`（自动主线任务，DailyTask 之后），保留 GB 全部改动 |；**v4.0.5.00**：上游 config.py 无结构变化，重放 GB 全部改动（patch_config 写 `v4.0.5.00`/`plugin=True`，patched_sha1 重算）
| 2 | `i18n/zh_CN/LC_MESSAGES/ok.po` | gettext 文案：Auto Start Game → 自动启动游戏；新增「游戏未运行，请先手动启动游戏」+ BossBook/特异梦魇文案 + 角色名等 15 条；并入上游新增条目（v4.0.3.00：并入上游 v4.0.3 新增 100+ 条与 5 条文案修订） |；**v4.0.5.00**：并入上游新条目、去掉已废弃的「Cultivation Target requires Simplified Chinese」旧条，保留 GB 15 条
| 3 | `i18n/zh_CN/LC_MESSAGES/ok.mo` | 上条 po 的编译产物（自写 GNU mo 编译器，v4.0.3.00：742 条，gettext 回读通过） |；**v4.0.5.00**：按合并后 po 重建 743 条，gettext 回读 PASS
| 4 | `ok/core/plugins.py` | 插件启停开关：`plugin_enabled` / `set_plugin_enabled` / `read_plugin_switches` / `forget_plugin_modules`，状态存 `configs/plugin_switches.json`；v4.0.1.13 新增战斗提供者注册表（`register_combat_provider`/`unregister_combat_provider`/`get_combat_providers`，通用契约，宿主不 import 插件代码） |
| 5 | `ok/ui/qt/plugins/PluginTab.py` | **v4.0.7.00 重写 + 21:05 修订 + 21:45 修订 3 + 22:00 修订 4（`c9366720…`）**：**22:00 修订 4：`打开独立页面` 对所有插件显示（每个插件都有侧栏页面；未加载/停用置灰）**；**只保留 左侧插件列表（搜索 + 固定行高插件行，底部 stretch）+ 右侧头部操作条**（标题/版本/来源 `本地导入`/描述 + 停用插件/启用插件、从侧边栏收起/显示在侧边栏、打开独立页面（22:00 起对所有插件显示）、取消待生效、删除插件）；**不内嵌 TaskDetail 设置详情 / 自定义页 / 展开全宽 / 合并页签**（插件功能页本来就在左侧边栏）；**不含任何检查更新 / 更新到新版 / 后台自动检查**（维护者口径：所有插件不允许自动更新，只随整包更新）；插件管理仍含 ZIP / GitHub 安装（staging）、启用/停用、手动收纳（默认全部保留侧边栏，`configs/plugin_nav.json`，反射 `ImportedTabs.refresh` 重应用）；全部文案走 `og.app.tr`（ok.mo）|
| 6 | `ok/ui/qt/kit/navigation.py` | 左侧导航栏图标档宽度：`COMPACT_WIDTH 60 → 78`（12-14）→ `64`（12-24 反馈 78 偏宽）→ `48`（12-25 反馈 64 仍宽：图标 18px + 左右各 15px 居中）；折叠档 `NavItem` 左右边距对称 `ICON_LEFT=5`、图文间距 `0`，隐藏折叠档滚动条（仍可滚轮）避免占宽裁切/挤偏；角标改叠加图标右上角；展开档图标 `x=15`；**21:45**：栏目右键菜单与移动（`move_item`/`section_items`/`item_section`/`refresh_sections`/`reset_layout`，上移/下移/移动到分组/重置布局）+ 布局持久化函数（`snapshot_nav_layout`/`apply_nav_layout`/`save_nav_layout`/`load_nav_layout`，存 `configs/nav_layout.json`）、空分组自动隐藏（`144c532f…`） |
| 7 | `ok/core/start_controller.py` | 自动启动游戏门禁 `_may_launch_game`：Basic Options 开关关闭且游戏未运行时 `_do_start` 不代启、提示手动启动；任务内 `start_device` 重启路径不受影响；**v4.0.3.00**：并入上游 `_start_child_session` 子会话已连接重试修复（`AGENT_TIMEOUT_SECONDS`），门禁保留 |；**v4.0.5.00**：并入上游 macOS `_start_macos`/`start_device` macos 分支（不经过 Windows 门禁），GB 门禁保留；**rev7**：`_mark_task_enabled` 启用后调用 `disable_exclusive_group_peers()`（防开始任务/启动器路径绕过互斥） |
| 8 | `ok/util/GlobalConfig.py` | `Auto Start Game When App Starts` 默认 `False → True`（2026-12-16 维护者要求）；v4.0.1.14：`register_basic_options` 建 Config 前 `_keep_saved_plugin_basic_options()` 把已保存但不在宿主默认里的 Basic Options 键（插件的 悬浮按键框/按键框位置 等）按保存值并进默认并先标 hidden（插件 `add_settings` 加载后覆盖正式元数据）——修启动时 `verify_config` 丢弃插件键并覆盖文件导致每次重启重置插件设置 |
| 9 | `pyappify/package_apply.py` | `_is_package_file/_top_folder` 支持两级顶层（包根 `OKWW-GB/ok-ww/...`）；`_root_writes` 根级文件写入计划；apply 写 `root_files` + 清理旧根级 + 错位副本清理；成功后推进 `app.json current_version`；并入上游 validate_identity/恢复/严格 manifest |
| 10 | `pyappify/package_range.py` | 增量更新把变更的 `root_files` 并入增量包（`root/root_deleted` 键）；版本校验用上游原生 `validate_identity` |
| 11 | `ok/ui/qt/shell/connection.py` | browser 设备的截图/交互选项显示中文友好标签（WebRTC / CDP 说明），替代生硬英文 |；**v4.0.5.00**：并入上游 macOS 设备标签/抓帧/交互选项分支，GB 浏览器中文标签保留
| 12 | `src/task/FarmEchoTask.py` | 2026-12-24 群友反馈修复：改为按 Boss 名字选择（`BossBook` + `BookSelect.click_book_target_by_name`，旧序号配置首次运行按默认顺序自动换算为名字；外文客户端仍按实际行数兜底）。游戏「限时提前开放」会把新/复刻材料首领从原地区置顶到顶部（同一时刻只出现一处），解锁传送点或卡池结束后回到原地区默认顺序——按名字找不受动态位置/分组影响，修复选 7 中 8、第 5/6 报「滚动后仍找不到前往挑战按钮」；信息栏显示 Boss 名（旧序号不再 -1）；另加 po/mo 文案 8 条；v4.0.1.11 三个旧序号配置项说明改为「旧版兼容项，仅旧配置迁移/外文客户端用」注释；另修「限时提前开放」首领传送——点「直接挑战」先弹剧情提示，核对左取消模板+OCR 完整文案+左取消右确认后点确认（点前重读一帧）；讨伐强敌（如刻托）确认后直达副本（`in_team+in_realm` → `DIRECT_REALM`，等 120s）；列表页用 `boss_proceed`（0.9）挡住会误匹配的界面特征（`BookSelect.wait_book_destination`）；v4.0.1.14：`restart_in_realm` 点击「重新挑战」被游戏吞掉后不再盲等 120s 停整夜——ESC 后 `settle_time=0.5` 等弹窗按钮框稳定再点，点后 `rechallenge_click_result`（loaded/dialog/加载中）宽限 3s 复核，弹窗仍在则重新 OCR 取框再点（≤3 次、总 120s 封顶）；弹窗一直在报 `Could not verify the Rechallenge button. Stopped.`，加载超时才报 `Rechallenge did not finish loading. Stopped.` | **v4.0.3.00（冲突权衡）**：上游重写该文件（4C 首领头像图鉴选择 `boss_picker`/`_weekly_portrait`/`_field_portrait`、`_wait_book_destination` 的 `DIRECT_REALM/DIRECT_WORLD`、Fenrico 拾取、云重启 `run/farm_once`、`_boss_profile`/`_teleport_mode`、`on_hub` 等）——**合并决策**：① 战歌重奏/讨伐强敌采纳上游头像图鉴为主选择方式，GB 旧配置 `Weekly Boss Name`/`Boss Challenge Name` 在 `post_init` 自动迁移为图鉴编号（规范化名字对应，键隐藏保留）；② 特异梦魇保留 GB 按名字选（`Special Nightmare Name` 下拉 + `click_book_target_by_name`，上游图鉴只覆盖战歌/讨伐；旧序号自动换算、外文按序号兜底）；③ 保留 GB `restart_in_realm` 点击复核重试；④ GB 旧「限时提前开放提示/直达副本」由上游 `_early_travel_confirm` + `_wait_book_destination` 取代；⑤ `Which Special Nightmare to Teleport` 等旧键隐藏保留。patched_sha1 `45d1d563…` |
| 13 | `ok/core/task_manager.py` | 2026-12-24 v4.0.1.05：`load_imported_tasks` 跳过 `plugin_enabled()` 为 False 的插件（修复插件管理页停用后重启仍加载任务/页签/记录器钩子的问题）；v4.0.1.13 新增 `_sync_combat_provider()`：活动插件注册战斗提供者时把宿主原生 `src.task.AutoCombatTask`(trigger)/`src.task.FarmEchoTask`(onetime) 原地换成插件 coco 任务（类名/顺序不变，`-t` 与任务页索引照旧），插件停用/卸载/加载失败自动还原原生任务；**rev7**：`_enforce_exclusive_triggers`（启动/重载后同组只留 1 个启用：最近启用者胜、平手内置优先，写回 `_enabled`） |
| 14 | `ok/ui/qt/tasks/tasks_page.py` | v4.0.1.13：`_build_filters` 对带 `imported_file_name` 的插件任务页（`ImportedTaskTab`）清空分组页签——导入任务 `group_name == 插件 script_name`，否则「全部/手动/触发任务」后会重复出现与页签标题同名的分组筛选；`_layout_sections` 对插件任务页按内容高度收紧分区（不再拉伸整列留大片空白；主任务页维持原布局） |；**v4.0.5.00**：并入上游选中任务卡圆角描边 `paint_rounded_border`，GB 插件页不列分组页签 + 分区收紧保留
| 15 | `ok/ui/qt/about/AboutTab.py` | v4.0.1.14：About 页「相关项目」只保留 `ok-script` / `ok-script 应用模板` + 鸣潮相关项目（`ok-ww（原版）`→ok-oldking/ok-wuthering-waves、`ok_coco_battle`、`ok-team-workshop-GB`、`okwwgb-plugin-guide`），移除其它游戏（少前2/星痕共鸣/二重螺旋/卡厄斯梦境/阴阳师/终末地/异环/棕色尘埃2/蓝色星原）；`_other_projects` 列表改写，其余逻辑（与本项目 github 同 URL 过滤/卡片布局）不变；v4.0.1.15：列表新增 `ok-cube-duel（上游）`、`ok-cloud-pointer-lock（上游）` 两条上游地址（files/ 副本同步、patched_sha1 重算）；2027-01-02 晚：新增 `ok-darts（上游）`（11 项）；**2027-01-02 22:00 括号表述统一**：`ok-ww（官方原版）`、`ok_coco_battle / ok-team-workshop-GB（本项目插件）`、`coco-ww（插件上游）`、`coco-ww-char-code（工坊上游）`、`okwwgb-plugin-guide（插件开发指南）`、`ok-cube-duel / ok-cloud-pointer-lock / ok-darts（第三方插件）`（files/ 副本同步，`patched_sha1 10355ddb…`） |
| 16 | `src/task/AutoPickTask.py` | v4.0.1.14：`combat_task()` 按类找不到自动战斗任务时退回 `executor.get_task_by_class_name('AutoCombatTask')`（战斗提供者把宿主 AutoCombatTask 换成 coco_src 任务，类对象不同）；新增 `_check_abyss_start(combat, has_f)` 在 combat 为 None 时返回 False——修「自动拾取开启后被自动关掉」（`'NoneType' object has no attribute 'check_abyss_start'`，触发器异常被 TaskExecutor disable） |
| 17 | `src/task/BaseCombatTask.py` | v4.0.1.14：`switch_healer_enabled` 在 `owns_switch_healer_config=False` 时按类查 `AutoCombatTask` 失败（同上被 coco 任务替换）→ 加 `get_task_by_class_name('AutoCombatTask')` 兜底，否则宿主任务读不到「Switch to Healer before and after Combat」 |
| 18 | `src/task/DailyTask.py` | v4.0.1.14：每日任务附加「Teleport and Farm 4C Echo」在 coco 接管（宿主 FarmEchoTask 被换成 `coco_src.combat_tasks.FarmEchoTask`）后 `get_task_by_class(FarmEchoTask)` 返回 None → `.config` / `run_task_by_class` 抛 AttributeError；新增 `farm_echo_task()`（按类找不到时 `executor.get_task_by_class_name('FarmEchoTask')` 兜底）与 `run_farm_echo_task()`（用解析到的实例跑、`info` 共享/还原同 `run_task_by_class`），`validate_additional_tasks` 对 None 容错；`run_additional_tasks` 改走 `run_farm_echo_task`；**v4.0.3.00**：并入上游 `post_init`（`guide.install_target_editor`）与 `game_lang` 判断（CultivationTask 按游戏语言），GB 兜底保留 |；**v4.0.5.00**：并入上游 `mac_foreground` 入口分支与培养目标提示区分（未加载/非简中），GB COCO 兜底保留
| 19 | `ok/ui/qt/MainWindow.py` | **21:45 新增登记（`acbcc001…`）**：侧边栏分组拆分——原「运行」标题改「原版运行」（`Original Run`）、新增「插件运行」分组（`SECTION_PLUGIN_RUN="plugin_run"`，`Plugin Run`）；接 `navigation.layout_changed` 写 `configs/nav_layout.json`，启动与 `update_imported_tabs` 后回放布局（`_apply_saved_nav_layout`/`_save_nav_layout`/`_nav_layout_path`） |
| 20 | `ok/ui/qt/plugins/imported_tabs.py` | **21:45 新增登记（`934191fc…`）**：插件贡献的任务页 / 自定义页由 `add_page(..., "run")` 改归 `SECTION_PLUGIN_RUN`（「插件运行」分组） |
| 21 | `ok/task/task.py` | **2027-01-02 rev7 新增登记**：`TriggerTask` 新增 `exclusive_group` / `exclusive_group_peers()` / `disable_exclusive_group_peers()`，`enable()` 后自动停用同组其它已启用触发任务（官方方块对决·命运博弈任务 ↔ 内置 ok-cube-duel 插件只能二选一）；base=`f41f0541…`、patched=`2166f2c7…` |
| 22 | `src/task/SquareUpTask.py` | **2027-01-02 rev7 新增登记**：类属性 `exclusive_group = "square_up"`（与 ok-cube-duel 插件互斥）；base=`f9e145fb…`、patched=`6b0a5855…` |

### 已移除的加密专用补丁（2026-12-24 取消加密发行）
`src/OnnxYolo8Detect.py`、`src/OpenVinoYolo8Detect.py`、`ok/ui/qt/tasks/EditTaskTab.py` 三条
（当时的 `ok/core/task_manager.py` 加密 digest 回退）已恢复官方原文并移除登记；v4.0.1.05
重新登记 `ok/core/task_manager.py`（插件停用开关过滤）。
旧补丁内容可从 git 提交 `cae43e0` 恢复，步骤见 `docs/加密发行方案存档-2026-12-24.md`。
`ok/core/task_manager.py` 曾在 v4.0.1.00 因 `base==patched` 清理（manifest 14→13 条），v4.0.1.05 因插件停用过滤重新登记（→14 条）。

## 三、自有新增/替换文件（不在官方 zip 中：313 个 git 跟踪 + char_heads 121 张 + assets/images 51 张）

- `working/src/task/BossBook.py`：F2 素材获取列表名字工具（分类名表、模糊匹配、提示条过滤、
  变更迁移；来自 coco-ww v2.0.10）。**受保护**（`PROTECTED_SUBPATHS`）。
- `working/src/task/BookSelect.py`：按 OCR 行 + 右侧按钮归属扫描列表，`click_book_target_by_name`
  按名字模糊匹配（重复行取可点/最像/靠上的一行）、名字为空或外文客户端按实际可点行数
  （跳过分组标题/梦魇聚落；滚动条翻页/回顶重扫/自动学习新名字）；`click_book_target_by_serial`
  为兼容包装；`_click_hit` 优先调用 `task.wait_book_destination`（2026-12-25：限时提前开放剧情提示
  确认 + 讨伐强敌直达副本 `DIRECT_REALM`）。**受保护**。
- `working/src/task/GalGameTask.py`：上游 v3.8.39 删除，按维护者要求保留；含自有排程兜底补丁
  （主候选落空按休息优先扫三标签页、全落空保存空日程继续推进）；**受保护**。
- `working/stealthfw/` 25 个 py（`__init__`、`__main__`、`adapters`、`artifact_guard`、`backends`、
  `behavior_stats`、`browser_stream`、`capture_guard`、`cli`、`identity`、`input_guard`、`launch_prep`、
  `maintenance`、`moonlight_stream`、`naming`、`native`、`proc_guard`、`rhythm`、`selfcheck`、`shadow`、
  `updater_core`、`updater_gui`、`verres`、`watchdog`、`win_guard`）：
  启动/影子运行时/进程窗口输入痕迹处理/任务等待与输入拟人化/资源守卫等；`updater_core`/`updater_gui`
  为 2027-01-02 新增的独立更新窗口（点更新→主程序退出→Tk 进度窗全程下载/校验/替换→官方启动器重启）；
  `moonlight_stream`、`browser_stream` 两套补丁默认停用（代码保留）。部署源 `stealth/files/` 由 `tools/sync_framework.py`
  同步到 `stealth/files/data/...`。
  - 2026-12-24 备注：`CustomCharLoader` 不再需要宿主加密回退；stealthfw P0/P1 改动后已运行 `sync_framework.py` 同步部署源（`--check` 通过）。
- `working/stealth.json`、`working/stealth_main.py`：隐蔽层配置与入口（`seed` 由 `.gitignore`
  的 skip-worktree 保护，不入库；打包时剥掉）。
- `working/assets/home_background.jpg`：首页默认背景图。
- `working/assets/char_heads/` 121 张 png（根目录 59 张含 `Anna.png` + circles 1 张 `Baizhi.png` + cards 49 张（含 46 张实拍卡面）+ variants 12 张）：插件/工坊用角色头像（上游 v3.8.31 整删过，靠保护保住；
  `.gitignore` 排除但打包收集时必须带上）。
- `working/assets/images/` 51 张 png（`0.png`…`50.png`，3.6MB）：coco-ww 角色特性参考图，`assets/coco_annotations.json` 按裁剪框引用；rev6 补入，工坊角色框旁特性图/头像兜底用。
- `working/ok_import/ok_team_workshop/`：ok-team-workshop-GB **v1.4.2** 内置副本（16 文件：WorkshopTab/TeamCodePrecheck/TeamCodeCompat/WorkshopNet + vendor/{CustomCharLoader,TeamDetails,TeamVariants,MacroKit,builtin_code_history.json,team_details_i18n} + manifest/CHANGELOG/NOTICE/LICENSE + docs/images 2 张；v1.4.1 已删 `WorkshopExtras.py` 与自更新挂载块、manifest 补 `description`；v4.0.19 同步 `STYLE_FARM`/`farm4c`「刷4C」定位与 `code_scenes` 老包场景；v1.4.2 工坊列表加「已导入 / 将覆盖」状态标注与五语言词条；改动记录见插件仓 `docs/对上游coco-ww的改动总账.md`）。
- `working/ok_import/ok_coco_battle/`：ok_coco_battle v3.0.9 内置副本（176 文件，含 `assets/templates/` 三张 Anna 特征模板 + v4.0.19 两张 `lily_heavy_tale`/`youhu_no_antique`、`src_mirror/src/{char/kits.py,task/kit_switch.py}`（v4.0.19 新增）、`src_mirror/src/task/WWOneTimeTask.py`（rev4 切前台镜像）、`coco_src/` 桥接层（`combat_tasks.py` 含剧情对话界面 F 不开战防护、v3.0.9 重开/暂停菜单快速刹停 `_GbAbortWatcher` / `run_cleanup.py` / `keybar_settings.py`，以及 rev2 新增的上游 GUI 适配版 `TableRowDrag.py` / `MatrixAidDialog.py`）、`docs/上游同步与宿主适配.md`；与 `github.com/Moore-king/ok_coco_battle` 逐文件一致，仅 `settings.json` 例外；`tools/` 不进包；改动记录见插件仓 `docs/适配改动总账.md`）。
- `working/ok_import/ok_cube_duel/`：**发布版 1.2.6** = 上游 Ryshcyn/ok-cube-duel v1.2.5 基线（MIT）+ OKWW-GB 适配与规则补丁 rev1 的内置副本（42 文件：`CubeDuelBattleTask.py` + `engine/` + `vision/` + `assets/templates/` + `data/*.npz` + manifest/README/LICENSE；已删 `plugin_updater.py` 与 `install_updater_ui()` 接线，不自行更新，随整包更新；rev6 规则补丁 rev1：聚响/共舞计分表、特效骰按所在组合加分、衡平·Ⅹ 按文本比例、律令·Ⅶ 上限 = 敌方阶段生命 //4、深黄/橙红重投概率、`dp_tables.npz` 重算 83,231 B、斩杀优先结算/硬规则；rev7 升 1.2.6 并声明 `exclusive_group = "square_up"`（与官方方块对决任务互斥，本地仓 `ee7539f`）；`manifest.json` description 与任务 description 写明与官方原生任务二选一的分工；改动记录见 `ok-cube-duel/README.md`「🔧 OKWW-GB 适配版说明」「🆚 和官方原生任务怎么选」「🩹 OKWW-GB 规则补丁」；单测 `test_ok_cube_duel_rules.py` 14 项）。
- `working/ok_import/ok_cloud_pointer_lock/`：上游 Ryshcyn/ok-cloud-pointer-lock v1.1.0（MIT）适配版内置副本（4 文件：`CloudPointerLockTask.py` + manifest/README/LICENSE；已删 `plugin_updater.py` 与 `install_updater_ui()` 接线；`_enabled` 默认 `False`、可逆桥接脚本初始 `fake` 模式；v1.1.0 上游含热切换桥接重构/手操临时显示菜单鼠标/刷新重连重同步；改动记录见 `ok-cloud-pointer-lock/README.md`「🔧 OKWW-GB 适配版说明」）。
- `working/ok_import/ok_darts/`：上游 Ryshcyn/ok-darts v1.0.3（MIT）适配版内置副本（8 文件：`DartsBattleTask.py`、`input_driver.py`、`geometry.py`、`vision.py`、`__init__.py` + manifest/README/LICENSE；`input_driver.py` 云鸣潮后台相对移动改为自持虚拟光标 + `page.mouse.move()`（Playwright 1.65 已移除私有 `Mouse._x/_y/_dispatch`）、补 MIT LICENSE；任务「飞镖自动对局」默认关；改动记录见 `ok-darts/README.md`「OKWW-GB 适配版」；本地仓 `ok-darts` 基线 `b7baba2` + 适配 `69a8521`）。
- `working/configs/` 的默认配置（`ui_config.json`、`Basic Options.json` 等）属用户数据区，不计入 diff。
- 包根/其他新增：`stealth/` 目录（`apply.ps1`、`Run-OkWW.cmd`、`files/` 部署种子等）、
  `ok-ww/STEALTH.md`、`OKWW-GB 启动.cmd`、`OKWW-GB一键更新.cmd`、`seed_rotator.py`、
  `首次使用.txt`、以及仓库侧 `tools/`（顶层 14 py + 2 cmd、`host_patches/` 21 py + po/mo/清单；`tools/tests/` 19 py，均不进包）、`docs/`、`.github/workflows/checks.yml` 等。

### 上游已删除、本项目跟随删除
- `working/src/task/RahaiBlocksTask.py`、`working/src/task/rahai_blocks.py`（官方 v3.8.39 移除
  已结束的拉海洛方块任务，随上游删除；`config.py` 不再注册）。
- 官方 `ok-ww.cmd` / `ok-ww-updater.cmd` / `pyappify-package.json` / 裸 exe **刻意不进发行包**
  （`build_share_zip.py` 的 `ROOT_SKIP` / `SKIP_NAMES`；`upgrade_from_zip.py` 同步时也不带入），
  包根唯一入口是「OKWW-GB 启动.cmd」。

### 仓库形态 vs 发行形态（易混点）
- `.gitignore`、`requirements.txt` 在 GitHub 仓库根与官方打包态内容不同，属官方打包流程差异，
  **不要**登记 host_patches；`upgrade_from_zip` 以官方 zip 为基线。
- `python/` 运行时不在 git（`.gitignore` 排除，500 MB+），由打包脚本从工作树收集。

## 四、config.py 自有内容（host_patches 第 1 条）

除官方内容外包含：
- `version` 行（由 `upgrade_from_zip.patch_config` 按版本写入，当前 `v4.0.7.01`）；
- Moonlight 串流模式整段（查找/命令行/配置组，页面标【未完善·默认停用】，开关暂不生效）；
- 浏览器串流（云玩加）配置页（标【已停用】，字段不生效）；
- `global_configs` 追加 `moonlight_config_option`、`browser_stream_config_option`；
- `windows` 配置三分支（Moonlight / 浏览器串流 / 官方原分支）；
- `onetime_tasks` 中保留 `["src.task.GalGameTask", "GalGameTask"]`（官方 v4.0.1 已删）；
- `plugin: True`（本地手动更新形态）。

## 五、包根 root_files（7 项 + stealth 树）

`OKWW-GB 启动.cmd`（唯一入口，启动前调 `seed_rotator.py` 换 seed）、`OKWW-GB一键更新.cmd`、
`seed_rotator.py`、`首次使用.txt`、`CHANGELOG.md`、`NOTICE.md`、`LICENSE`；
`build_share_zip.py` 另把 `stealth/**` 全部登记进 `root_files`；`ok-ww/STEALTH.md` 一并登记。
`OKWW-GB 串流诊断.cmd` / `streaming_diag.py` 已停用，不进包（源码保留）。
根目录还保留 `ok-ww.cmd`（官方原版启动器，供源码形态用），**任何形态不进发行包**。

## 六、当前发行形态（2026-12-24 起）

- **明文正常打包**：`python tools\build_share_zip.py` 一次产出两份（同一份代码与更新清单）：
  - `dist/OKWW-GB_v<版本>_share.zip`：手动新装/覆盖用（含默认配置、app.json、stealth.json）；
  - `dist/OKWW-GB_v<版本>_update.zip`：软件内自动更新/全量兜底用（只含清单声明 app 文件 +
    根级/stealth 文件，**不含** `app.json`、`working/configs/`、`working/stealth.json`、插件
    `settings.json`；全量 applier 会检查清单外 app 文件，旧版 v3.8.37.03 的 applier 也认）。
  - 更新索引 `okww-gb-win32-update.json` 的 `full` 指向 `_update.zip`（sha256/size 为 update 包）；
    `publish_release.py`、`sync_mirrors.py` 同时上传 share/update 两个包与索引。
  - `check_release_ready.py` 为明文口径（含反向禁 `okww.enc` / `_enc_boot.pyc`、校验 update 包
    无清单外 app 文件/含 root_files/索引 hash 对应 update 包）；更新清单 7844 条（v4.0.7.01 包实测：share 7908 / update 7899 条目，manifest 7844 / root_files 52；与 v4.0.7.00 条目数相同；纳入
    `working/ok_import/`，排除插件 `settings.json` 与用户数据）；`dist` 只留最新双包 + share
    sha256 + 更新索引。
- 本地私有加密工具保留在 `tools/`（不入库）；旧加密包已移入 `归档/`（详见存档文档）。

## 七、同步后自检清单

1. `python tools\check_release_ready.py`（内置运行时；调试可 `--allow-dirty`）→ 全部通过（当前 40/40（干净工作区），以脚本实际输出为准；含更新索引说明无内部词、文档口径一致（预检项数/基线版本）检查）；
2. `python tools\check_version.py`；`python -m doctest tools/version_rule.py`；
3. `python tools\sync_framework.py --check`；`python tools\check_runtime_deps.py`；
4. `python -m compileall -q ok-ww/data/apps/ok-ww/working/src ...` + 宿主/插件导入冒烟；
5. 按 §二–§五 逐类核对：22 个上游文件改动（manifest 23 条含 GalGame 保护）+ 3 个自有 task 文件 + 25 stealthfw +
   char_heads 121 张 + assets/images 51 张 + home_background + ok_import 五插件（246 文件）逐文件一致 + config/root_files；
6. 版本三方一致（config.py / app.json / CHANGELOG / README / DEVLOG 首行）；
7. 工作区干净、临时目录清理（只读扫描列清单后按确切路径删）、`dist` 只留最新。

## 八、2026-12-24/25/26/27 后续版本记录（v4.0.1.04 → v4.0.2.00）

> 本节按版本记录本日夜间增量；对应细节见 CHANGELOG/DEVLOG 与插件仓 `docs/适配改动总账.md`。

- **v4.0.1.04**：stealthfw P0（不再每次启动写 Defender 排除项；影子/日志名按安装路径稳定；
  Lib/app 禁止静默复制兜底；artifact_guard 精确路径 + UserAssist 默认关；单测 18 项）。
- **v4.0.1.05**：`ok/core/task_manager.py` 插件停用过滤（host_patches 第 13 条）；
  stealthfw P1（启动链合并 `launch_prep.py`、自检范围声明 + 6 项新检查、浮窗白名单、串流模块懒加载）。
- **v4.0.1.06**：注释/文档口径修正（限时提前开放机制）；插件 v2.5.1；新增旧版升级 E2E
  （v3.8.37.03→最新 增量/全量双路径 hard_diff=0）。
- **v4.0.1.07**：行为层第一批（`stealthfw/rhythm.py` 双侧有界等待抖动/流程停顿/周期停顿、
  `stealthfw/behavior_stats.py` 观测写 `logs/behavior_stats.jsonl`、`input.min_gap_ms`）；
  stealthfw 自有层 21→23 个 py。
- **v4.0.1.08**：内置插件 v2.6.0（keybar 悬浮按键框：镜像 5 文件、HomeTab 开关/位置、dispose 生命周期）；
  补齐 34 个此前漏 `git add -f` 的内置插件文件到宿主 git。
- **v4.0.1.09**：插件 v2.6.1（`_task` 按类名回退修复自动战斗卡片/刷4C 页签隐藏及 keybar 开关不可见；
  HomeTab 隐藏与宿主全局运行栏重复的启动按钮/状态胶囊）；补 `assets/char_heads/Anna.png`（74 张）；
  新增插件 `docs/适配改动总账.md`。
- **v4.0.1.10**：host_patches 第 6 条 `ok/ui/qt/kit/navigation.py` 折叠宽度 78 → 64 → **48**（12-25 反馈 64 仍宽：
  折叠档左右对称 `ICON_LEFT=5`，图标 18px + 左右各 15px 居中；折叠档隐藏滚动条仍可滚轮；角标叠加图标右上角；
  展开档图标 x=15）；内置插件升级 ok_coco_battle v2.7.0（自动打本切页提速：方案 LRU 缓存 + planner/缓存优化 +
  PickCombo/LazyCombo；工坊三源并集 + 下载兜底/并发 + `local_catalog_stamp` 自动重读目录）；
  构建工具 `build_share_zip.changelog_notes` 更新索引 notes 改取 `docs/release-notes/<版本>.md`（防内部词公开），
  `check_release_ready` 新增「更新索引说明无内部词」检查（38 → 39 项）；内置工坊插件同步 v1.2.7
  （12-25 交互复查：旧下载服务器地址映射到主源 raw 完整路径 + `rawUrl`/`downloadUrl`/`codes/<文件名>` 兜底）。
- **v4.0.1.11**：`src/task/FarmEchoTask.py` + `src/task/BookSelect.py` 修「限时提前开放」首领传送——
  点「直接挑战」弹「提前到达目标位置可能影响剧情体验，是否确认前往？」后原逻辑把弹窗/列表页误认成
  地图/队伍界面（默认阈值 0.8 下 fast_travel_custom 0.874 / remove_custom 0.875 / gray_teleport 0.836 /
  team_start_challenge 0.843 误匹配）空等 120s 并重试；现核对文案+左取消右确认后点确认（点前重读一帧），
  讨伐强敌直达副本返回 `DIRECT_REALM`（`in_team+in_realm`，等 120s），列表页用 `boss_proceed` 0.9 挡住
  误匹配、目标特征阈值 0.88；三个旧序号配置项说明加注释「旧版兼容项：仅在未选 Boss 名时生效（旧配置迁移/
  外文客户端用）；中文客户端按上方 Boss 名选择即可」；ok.po/ok.mo 同步重编（713 条，含新日志译文）。
  2026-12-25 晚文档口径校正：README / 首次使用 / NOTICE / CONTRIBUTING / PACKAGE / MAINTENANCE / GIT-LOG
  对齐当前基线 v4.0.1、19 项预检、体积（python 约 712 MB）、影子路径/seed 说明（安装稳定 + seed 轮换）、
  更新源；NOTICE 重写为 v4.0.1 基线及 13 上游补丁/插件版次；`tools/stealth_selfcheck.py` `naming.rotation`
  按 12-24 命名语义改断言（stable 不变 / seed 字段全变）；`check_release_ready` 增「文档口径一致」检查
  （39 → 40 项）；重建 .11 包（未发布）。
- **v4.0.1.12**：内置 `ok_coco_battle` 升 v2.8.0（163 文件同步）——插件加载时 `coco_src.register_keybar_basic_settings()`
  把 `悬浮按键框`/`按键框位置` 经上游 `add_settings` 注册进宿主 `Basic Options`（分组 Game、说明、`sub_configs`
  开关才显示位置、下拉 上方/下方；存 Basic Options.json）；HomeTab 卡片 toggle/按钮与设置页同源；
  旧 `HomeTab.json` 两键一次性迁移；不改宿主 config.py。宿主版本行/副本/manifest/config hash/app.json/E2E
  默认包名/README/NOTICE/PACKAGE/发行说明同步；单测 61、隔离宿主 E2E（含设置页控件断言）。
- **v4.0.1.13**：自动战斗/刷 4C 声骸统一改用 COCO 战斗引擎——宿主 `ok/core/plugins.py` 新增战斗提供者
  注册表（`register_combat_provider`/`get_combat_providers`，通用契约不 import 插件）、
  `ok/core/task_manager.py` 新增 `_sync_combat_provider()`（provider 激活时把宿主原生
  `src.task.AutoCombatTask`(trigger)/`src.task.FarmEchoTask`(onetime) 原地换成插件 coco 任务，插件停用/卸载
  还原；`-t` 名称与任务页序号不变），两条均登记 host_patches（manifest sha 重算）；内置 `ok_coco_battle`
  升 v3.0.1（`coco_src/combat_tasks.py` 包装类 + 独立配置 + 旧配置迁移 + 刷4C 旧序号项在设置页隐藏
  `config_type[key]={'hidden': True}`，键保留给换算/外文兜底；战斗层缺模块不再静默回退宿主 src；
  HomeTab 严格解析 coco 任务；`tools/sync_upstream.py` 上游镜像同步预检 + `tests/test_host_contract.py` 5 项
  + `docs/上游同步与宿主适配.md`）、内置 `ok-team-workshop-GB` 升 v1.3.0（队伍代码只由 coco 引擎加载 + 导入前
  干跑预检 + AST 静态属性检查 `self.<属性/方法>` 是否在基类/类内存在，问题当场列出确认）；宿主 `ok/ui/qt/tasks/tasks_page.py` 插件任务页不列
  重复分组页签（登记 host_patches 第 15 条）；
  **刷 4C「限时提前开放」处理在桥接层补回**（剧情确认提示点确认、讨伐强敌直达副本、列表页不误判——
  宿主 v4.0.1.11 已修但 coco 镜像 v2.0.10 缺失，换引擎会回归；不改 `src_mirror`）。
  测试：插件 `test_combat_tasks.py` 19 项 + `test_host_contract.py` 5 项 + `test_sync_upstream.py` 5 项 +
  `test_keybar.py` 61 项 + 工坊 `test_team_precheck.py` 18 项 + `test_stealthfw.py` 29 项全过。
  对照核对：工作区 `coco-ww`（上游 v2.0.10）与 `src_mirror/src` 实测 143/142 文件：109 clean、19 adapted
  （与插件总账吻合）、15 已知不镜像、0 漂移。
- **v4.0.1.14**：刷 4C「重新挑战」点击被吞后复核重试（群友反馈挂机 4 小时 12 分 / 477 场后任务面板报
  「重新挑战加载超时，已停止。」停住，画面停在「提示 / 确认离开」弹窗；日志 440 次点击 439 次坐标恒
  1288/1289,1356，出事一次 OCR 框偏 16px 到 1289,1372 点击未生效后 120s 盲等超时）。宿主
  `src/task/FarmEchoTask.py` `restart_in_realm`：ESC 后 `settle_time=0.5` 等按钮框稳定再点 + 点后宽限 3s
  复核弹窗仍在则重新取框再点（≤3 次、总 120s 封顶；host_patches manifest sha 重算）；内置 `ok_coco_battle`
  升 v3.0.2（桥接层 `FarmEchoTask.wait_click_feature` 拦截 `claim_cancel_button_hcenter_vcenter`+`relative_x=2`
  点击后 `rechallenge_click_verify()` 复核重点，不改 `src_mirror`）；新增宿主单测
  `tools/tests/test_farm_echo_restart.py` 6 项、插件 `test_combat_tasks.py` 19 → 24 项；版本行/副本/app.json/
  E2E 默认包名与断言/README/NOTICE/PACKAGE/DEVLOG/release-notes/v4.0.1.14.md 同步。
  同日 15:40 增补（同属 v4.0.1.14 待审核）：① About 页——`config.py` links 改本项目（github→Moore-king/OKWW-GB、
  去 discord、加 `qq_group` qm.qq.com/q/k7bwyq5zpe），`ok/ui/qt/about/AboutTab.py` 相关项目精简为 6 项并新登记
  host_patches 第 15 条（manifest 16 条：15 上游文件 + GalGameTask 保留；config sha `b3626c23…`、AboutTab sha `88141590…`）；
  ② 工坊 v1.3.1：`WorkshopDialog` 等弹窗宽度被宿主 `Dialog._fit` 按 `self._width` 重置回 440 → `TranslatedDialog(parent, width=)`
  把宽度交给 `Dialog.__init__`（工坊 1100 宽六列与 OK-WW 版一致；导出 520/导入 560/详情 560/三按钮确认框 `box._width`），
  新增 `tests/test_workshop_dialog_width.py` 3 项；③ coco 插件 README 补上游 coco-ww 链接。重构建产物哈希见手册状态块。
  同日 16:05 增补（同属 v4.0.1.14 待审核）：①自动拾取被自动关掉——`AutoPickTask.py`（combat_task 按类名兜底 +
  `_check_abyss_start` 容忍 None）与 `BaseCombatTask.py`（switch_healer_enabled 同类名兜底）新登记 host_patches 第 16/17 条
  （manifest 18 条 = 17 上游文件 + GalGameTask 保留），新测 `test_autopick_combat_lookup.py` 5 项；②悬浮按键框等插件设置
  重启被重置——`ok/util/GlobalConfig.py` `_keep_saved_plugin_basic_options()` 建 Config 前保留已保存插件键（sha 重算），
  新测 `test_basic_options_persist.py` 4 项。
  同日 16:40 增补（同属 v4.0.1.14 待审核）：①跑轴复盘「删除本局…」——插件 `AxisRecorderTab.py` 继承镜像页并插菜单项 +
  `coco_src/run_cleanup.py` 把当前一局（`.jsonl`/`.media`/`.media.idx`/`.game.json`/`.video.json`）移到回收站
  （`SHFileOperationW` FOF_ALLOWUNDO；导入包删最后一局连包回收；只删记录目录内合法局文件），新测 `tests/test_run_cleanup.py` 8 项；
  ②每日任务附加刷 4C 查找兜底——`src/task/DailyTask.py` 新登记 host_patches 第 18 条（manifest 19 条 = 18 上游文件 +
  GalGameTask 保留），新测 `tools/tests/test_daily_farm_echo_lookup.py` 6 项；内置插件 165→166 文件。
  同日 17:05 增补（同属 v4.0.1.14 待审核）：首页「悬浮按键框」开关/位置改动后设置页「游戏」仍显示旧值（重启才变）——
  两处同读 Basic Options，但宿主设置页控件只在建页时读一次 config；插件 `coco_src/keybar_settings.py` 在首页写入后
  定位已建设置页控件 `update_value()` 并补发 `value_changed`（位置子项显隐同步），未建页则跳过；HomeTab 两处调用；
  新测插件 `tests/test_keybar_settings_sync.py` 5 项；内置插件 166→167 文件。
- **v4.0.1.15**：新增两个内置第三方插件——`working/ok_import/ok_cube_duel/`（Ryshcyn/ok-cube-duel v1.2.1，MIT，42 文件，命运博弈自动对局，默认关）与 `working/ok_import/ok_cloud_pointer_lock/`（Ryshcyn/ok-cloud-pointer-lock v1.0.0，MIT，4 文件，云鸣潮真实鼠标锁/假指针切换，**默认关**）。适配内容：删 `plugin_updater.py` 及两个任务里的 import 与 `install_updater_ui()` 调用（插件不再自行从 GitHub 下载覆盖内置目录，随整包更新）；云插件 `default_config['_enabled']` 由 `True` 改 `False`、可逆桥接脚本初始 `mode` 由 `real` 改 `fake`（关闭时与原版假指针锁定一致）；上游发行 zip 未附许可证，按上游仓库补入 MIT `LICENSE`；两插件在工作区本地仓 `ok-cube-duel` / `ok-cloud-pointer-lock` 维护（git init、无远端、不推本项目 GitHub）。关于页「相关项目」新增两条上游地址（`AboutTab.py` files/ 副本同步 + patched_sha1 重算 `dda405ca…`；`config.py` 版本行 .14→.15 patched_sha1 重算 `673411f7…`）；`tools/tests/e2e_isolated_host.py` 断言改四插件并新增「新插件默认关闭 / 无自更新按钮 / 无 plugin_updater 模块」检查；`test_about_links.py` 期望 URL 加两条；版本行/app.json/CHANGELOG/README/NOTICE/PACKAGE/DEVLOG/release-notes/v4.0.1.15.md 同步；内置插件 179→225 文件、自有新增/替换 208→254、跟踪文件 282→328。NOTICE 第二节内置插件清单补记两个第三方插件；发布前复核补记（仅文档，包重建）。
- **v4.0.1.16**：内置 `ok_coco_battle` 升 **v3.0.4**（167 文件不变）。先 v3.0.3：同步 6 个源文件 + 插件文档/manifest；①「跑轴记录」默认关闭：`recorder/AxisRecorder.py` `AxisRecorderTask.default_config['_enabled']` 由上游 `True` 改 `False`（维护者口径：发行包里这类开关默认一律关闭）；另两个默认关任务（命运博弈自动对局、云鸣潮视角锁）维持 `False`，隔离宿主 E2E 新增 `coco_task_info` 断言 `AxisRecorderTask` `enabled=False`/`cfg_enabled=False`。② 工坊宏无怪兜底：`combat/CombatCheck.py` 新增 `enemy_visible()` / `_tick_macro_enemy_guard()`（0.5s 节流，宏持有 `skip_combat_check` 或打本计时在走时检查；只读当前帧血条/首领标识/锁定框模板，HUD 不在不计时，`in_liberation` 跳过；连续 5s 没怪判收手）/ `_mark_macro_no_enemy_idle()` / `abort_macro_no_enemy()`；`task/BaseCombatTask.py` `do_check_in_combat` 打本 idle 保持循环等下一波或 `fight_over` 结算页（HUD 不回最多 8s）、`stop_after_fight` 按键前兜底抛脱战；`char/BaseChar.py` `perform` idle 跳过角色代码只睡 0.2s；`task/TowerTask.py` / `task/WastesTask.py` `combat_loop` 结束条件加 `macro_enemy_idle or` 等下一波/结算；新增插件 `tests/test_macro_enemy_guard.py` 24 项 → 插件单测 108→132。③ `config.py` 版本行 .15→.16（`files/config.py` 同步 + `patched_sha1` `98666660…`）；E2E 脚本默认包名/`last_version` 改 `.16`；CHANGELOG/README/NOTICE/PACKAGE/DEVLOG/release-notes/v4.0.1.16.md 同步。随后 v3.0.4（2026-12-27 02:2x，同步上游 coco-ww v2.0.10→v4.0.11，工作区 `coco-ww` `logs/update.log` 实测 26 文件替换、`config.py` v4.0.11）：上游 src 143→152、镜像仍 142：`keybar/bar.py` 采纳后台显示/层级（`on_screen`/`layer`/`_place` 用 `hwnd`）、`keybar/watch.py` 采纳移除 `_start` 提前读 `_in_team`（保留报错文案适配）、`recorder/RecorderTab.py` 采纳 `addSpacing(12)`；上游新增 9 文件 `gacha/*` + `gui/Gacha*/OtherTab`（「其他 → 抽卡记录」）不镜像，`tools/sync_upstream.py` `NOT_MIRRORED` 15→24；`tests/test_keybar.py` 跟进上游 +`LayerTest` 3 项 → keybar 61→64、插件单测 132→135；`sync_upstream` 复测 152/142：clean 107 / adapted 21 / 已知不镜像 24 / upstream-new 0 / mirror-only 0；内置副本同步 3 源文件 + 插件文档/manifest（`diff -rq` 零差异）；隔离宿主 E2E 复跑（keybar 创建/配置/停用清理、`AxisRecorderTask` 默认关）通过。发布（2026-12-27 02:40）：tag `v4.0.1.16`→`e76352d`，Release 四资产 share 319,115,186 B `82172295…` / update 319,112,455 B `aebde4e7…` / sidecar 95 B / index 1,884 B；CNB/AtomGit stable 同步，三源独立复核 PASS（含两 zip 全量流式 sha256 相等、master `a948649`/tag `e76352d` 一致）；归档 `.15` 入 `归档/OKWW-GB_v4.0.1.15_本地旧构建/`。
- **v4.0.2.00**（2026-12-27，待审核）：同步官方 ok-ww **v4.0.2**（`upgrade_from_zip.py --apply`：新增 0 / 变更 36 / 删除 365=仅未跟踪 `__pycache__`；提交 `7d3c64f`）。① 上游改动文件三方合并：`config.py` 官方仅版本行（GB 段全保留，发行态版本 `v4.0.2.00`，patched_sha1 `e080fc01…`）；`src/task/BaseCombatTask.py` 上游加「协奏环低分辨率缩放」（`CON_REFERENCE_HEIGHT=63` + `cv2.resize`）与 GB `switch_healer_enabled` 按类名兜底合并（`a4e77c25…`）；`src/task/DailyTask.py` 上游七日签到逐份领取/先约电台领奖弹窗/月卡补领与 GB `farm_echo_task`/`run_farm_echo_task` COCO 接管兜底合并（`2e521ea2…`）；其余 16 条 host_patches 由 `upgrade_from_zip` 自动重打（19 条 patch 副本与 working 逐文件一致、manifest `patched_sha1` 校验全过）；② `stealth/restore/` 14 文件按官方 v4.0.2 zip 原版 LF 归一重建（旧档停在 v3.8.37，逐文件与 zip 归一比对零差异）；③ 内置 `ok_cube_duel` 升上游 Ryshcyn **v1.2.2**（本地仓 `ok-cube-duel` 基线 `3014367` + 适配 `1362cbe`：再删 `plugin_updater.py`/`install_updater_ui`、补 MIT `LICENSE`、README 适配说明，内置副本 42 文件 `diff -rq` 零差异）；④ `ok_coco_battle` 复核仍为 v3.0.4，与工作区 `coco-ww` v4.0.11 镜像一致（152/142：clean 107 / adapted 21 / 已知不镜像 24 / new 0 / mirror-only 0；无新改动，未升版）；⑤ 版本行 `v4.0.2.00`：working/config.py、app.json、host_patches files/config.py + manifest、E2E 默认包名、CHANGELOG/README/NOTICE/PACKAGE/DEVLOG/release-notes/v4.0.2.00.md 同步；⑥ 对照上一发布版无删除/无计划外新增，自有 328 跟踪文件（自有新增/替换 254 + 头像 74）口径不变。发布（2026-12-27 15:45）：tag `v4.0.2.00`→`7cad525`；Release 四资产 share 319,127,008 B `86e77a7e…` / update 319,124,278 B `a88ed7fd…` / sidecar 95 B / index 1,988 B；CNB/AtomGit stable 同步，三源独立复核 PASS（含两 zip 全量流式 sha256 相等、master `984c0b9` / tag `7cad525` 一致）。
- **v4.0.2.01**（2026-12-27，已发布）：修订位——① `config.py` `browser.nick` 由上游旧文案「云游戏(需要Win11并安装Chrome或Edge)」改为「云游戏(Win10/11 可用，需安装Chrome或Edge)」（默认 `capture='webrtc'`，`update_browser_device`/`start_browser` 的 WGC 门禁仅对非 webrtc 生效，Win10/11 均可用）；版本行 `v4.0.2.01`；`host_patches config.py` `patched_sha1` `e080fc01…`→`e8baa43a…`，files/ 副本同步；E2E 默认包名 `.01`；② 内置 `ok_cube_duel` 升上游 Ryshcyn **v1.2.3**（Release tag `v1.2.3` / commit `609c2b8`，官方更新说明 4 点逐条核对落码；本地仓 `ok-cube-duel` 基线 `a764ac3` + 适配 `0fe8f9b`：删 `plugin_updater.py`/`install_updater_ui`、保留 MIT LICENSE、README 适配说明 v1.2.3；42 文件与内置一致）：① 校准 3D 骰子点击中心与按压时长——`vision/regions.py` `DICE_ROW_Y` 0.45→0.462、`vision/actuator.py` `click_norm`/`select_dice` 加 `down_time`（默认 0.05=50ms、补点 0.065=65ms，TypeError 退回旧签名）、`CubeDuelBattleTask.py` 两次补点重试微调纵坐标 0.470→0.452；② 残局（<6 颗）回合得分不误清零——首掷去重清零仅整盘 `len(active_dice) >= 6` 时触发，`_joined_mid_turn` 含 `ANIMATION_WAIT`；③ 旧「当前未选中任何得分组合」淡出提示不误拦——`score_rose_cleanly`（得分上涨且无红框）时忽略过期 hint；④ 空选（0 颗选中）同样拦截盲目「结算」，`[选骰安全拦截]` 日志输出实测分与目标分；`manifest.json` 1.2.3；③ 包内 `NOTICE.md` 为 12-27 修正版（官方 v4.0.2 基线、coco 3.0.4、cube 1.2.3、cloud 1.0.0）；④ 其余同 v4.0.2.00（官方 v4.0.2 同步、coco v3.0.4）。 发布（2026-12-27 21:25）：tag `v4.0.2.01`→`3f8ec17`；Release 四资产 share 319,128,362 B `6e1d1798…` / update 319,125,632 B `741e4e74…` / sidecar 95 B / index 1,629 B；CNB/AtomGit stable 同步，三源独立复核 PASS（含两 zip 全量流式 sha256 相等、master `ec7b8e9` / tag `3f8ec17` 一致）。
- **v4.0.2.02**（2026-12-28，已发布）：修订位——① 内置 `ok_cube_duel` 升上游 Ryshcyn **v1.2.5**（累计 v1.2.4+v1.2.5；tag `v1.2.5`/commit `2d07ba2`、v1.2.4 tag/commit `dd27f98`；本地仓 `ok-cube-duel` 基线 `8fa6b27` + 适配 `49b8882`：删 `plugin_updater.py`/`install_updater_ui`、保留 MIT LICENSE、README 适配说明 v1.2.5；42 文件与内置一致）：v1.2.5 选骰高亮识别与策略修复（`vision/battle_recognizer.py` `_badge_red_ratio` 菱形掩码滤木纹桌面红框误报、绿色选中光圈采样窗 `[0.504, 0.516]`、星痕 80893014 红框回退按普通 1 点重算、`_is_iridescent_die` 排除星痕 ID）＋v1.2.4 速度/识别/诊断（`vision/actuator.py` `is_post_message` 分云·鸣潮 20ms+0.14s 与 PC PostMessage 45ms 首点/65ms 补点、多骰连点合并刷新；`vision/battle_recognizer.py` `include_dice_id=False` 轻量闭环、`_is_iridescent_die` 变彩方块误认修复；`engine/weather_parser.py` 清洗特殊效果 OCR 前缀杂字；`CubeDuelBattleTask.py` `[场上识别]` 日志与信息面板、结算倍率角标缓存、连续 3 次拦截/animation_wait>25s 自动 `log_error`+存图 `logs/ok_cube_duel/diag_*.png`；`manifest.json` 1.2.5）；② 版本行 `v4.0.2.02`（working/config.py、app.json、host_patches/files/config.py、E2E 默认包名）；`host_patches config.py` `patched_sha1` `e8baa43a…`→`1c755d68…`；③ 其余同 v4.0.2.01（云游戏文案、NOTICE 修正版、官方 v4.0.2、coco v3.0.4）。 发布（2026-12-28 00:45）：tag `v4.0.2.02`→`2558950`；Release 四资产 share 319,132,048 B `17f3e167…` / update 319,129,318 B `d4b14351…` / sidecar 95 B / index 1,807 B；CNB/AtomGit stable 同步，三源独立复核 PASS（含两 zip 全量流式 sha256 相等、master `b11c63d` / tag `2558950` 一致）。
- **v4.0.2.03**（2026-12-28，已发布）：修订位——① 内置 `ok_coco_battle` 升 **v3.0.5**（167 文件不变；桥接层 `coco_src/combat_tasks.py` 的 `FarmEchoTask`）：刷 4C 声骸拾取（群友 2026-12-28 日志实证梦魇声骸击败后约 3.5–7 秒自动刷新下一个 BOSS，3.8 连续挑战模式重新挑战直接刷怪不读条；11 轮里 4 轮 `walk_find_echo None`；按 F 后固定 `after_sleep=1` + `has_claim` 轮询 1.5 秒必等满）——参考 WWA「边打边捡」+ 保留原版走路顺序：覆写 `on_combat_check()` → `_try_pick_echo_during_combat()`（0.5s 节流，只认 `find_f_with_text(吸收|Absorb)` 文字提示，命中才 `_press_echo_f` 并 `incr_drop(True)`，日志 `farm echo picked during combat`；未拾声骸留原地，下一场战斗靠近自然吸走）、`pick_f`/`pick_echo` 按 F 后 `after_sleep=0.2` + 领奖弹窗确认 `0.4s`、不覆写 `walk_find_echo` 保持原版「先退 1 秒→再进 3 秒」，不动 `src_mirror`；`tests/test_combat_tasks.py` `EchoPickupSpeedTest` 13 项 → 37 项、插件 7 模块 135→**148 项**；② 版本行 `v4.0.2.03`（working/config.py、app.json、host_patches/files/config.py、E2E 默认包名）；`host_patches config.py` `patched_sha1` `1c755d68…`→`60d8f1d1…`；③ 文档 CHANGELOG/README/NOTICE/PACKAGE/release-notes/v4.0.2.03.md 同步；其余同 v4.0.2.02（cube v1.2.5、云游戏文案、官方 v4.0.2）。 发布（2026-12-28 18:35）：tag `v4.0.2.03`→`8a39669`；Release 四资产 share 319,135,102 B `1128f961…` / update 319,132,372 B `e39010cc…` / sidecar 95 B / index 1,078 B；CNB/AtomGit stable 同步，三源独立复核 PASS（含两 zip 全量流式 sha256 相等、master `35a2e51` / tag `8a39669` 一致）。插件 ok_coco_battle v3.0.5 Release（`ok_coco_battle-3.0.5.zip` 981,555 B `d1f5d88d…` + sidecar 90 B，tag `v3.0.5`→`d34c177`）。
- **v4.0.3.00**（2026-12-30，待审核）：同步官方 ok-ww **v4.0.3**（`upgrade_from_zip.py --apply`：新增 71 / 变更 55 / 删除 411=仅未跟踪 `__pycache__`；提交 `46ca965`）。① 上游新功能全部采纳：自动主线任务 `MainQuestTask`（`quest_*` 15 模块 + `guide_targets`/`GuideTargetPicker`/`TargetEditor`）、简中 4C 首领头像图鉴选择（`boss_picker.py` + 42 模板 + 启动器/页签 `TargetEditor`）、简中多选聚落/单选无音区（`guide_targets.py`）、云游戏锁定鼠标模式 `Mouse Lock Mode`（默认 Fake Lock 旧行为）、云鸣潮刷 4C 出错重启浏览器续刷（`cloud_restart.py` + `Cloud Error Restarts`，默认 0 关闭）、手动标准融合 `standard_fusion.py`/`MergeEchoTask`、选中主属性超时/批量强化截图/F2 周本无音区定位/子会话重试等修复；② 6 条 host_patches 人工三方合并（其余 13 条自动重打，manifest 仍 19 条 = 18 + GalGameTask 保留）：`config.py`（`Mouse Lock Mode` + `MainQuestTask` + 保留 GB 全部，patched_sha1 `f9f10eb2…`）、`ok/core/start_controller.py`（上游 `AGENT_TIMEOUT_SECONDS` 修复 + GB 门禁，`30de533b…`）、`ok.po`/`ok.mo`（并入上游 100+ 新条目与 5 条修订 + 保留 GB 15 条，mo 742 条 gettext 回读 PASS，`34cdf9de…`/`77790e36…`）、`src/task/DailyTask.py`（上游 `post_init`/`game_lang` + GB 兜底，`824ef01c…`）、`src/task/FarmEchoTask.py`（冲突权衡见 §二 #12，`45d1d563…`）；③ `stealth/restore/` 14 文件按官方 v4.0.3 zip 原版 LF 归一重建；④ 内置 `ok_coco_battle` 升 **v3.0.6**（同步上游 coco-ww v4.0.11→v4.0.15：自动矩阵 S3、深塔/矩阵/海墟 16:9 校验与挑战场地防误点、刷 4C 世界流程首领副本内重开；「悬浮大地图」42 文件不镜像——维护者明确不合并；插件 8 模块 154 项；`assets/char_heads/circles/Baizhi.png` 入宿主头像 74→75）；⑤ 版本行 `v4.0.3.00`：working/config.py、app.json、host_patches files/config.py + manifest、E2E 默认包名、CHANGELOG/README/NOTICE/PACKAGE/DEVLOG/release-notes/v4.0.3.00.md 同步；⑥ 对照上一版无删除、自有跟踪 329（254 + 头像 75）口径。
- **v4.0.7.00**（2027-01-02，同步官方 v4.0.7 + v4.0.6；待审核）：`upgrade_from_zip.py --apply` 预览 新增 13 / 变更 54 / 删除 469（非源码）；① 上游新功能全部采纳：`src/task/SquareUpTask.py` + `src/task/square_up/`（方块对决·命运博弈触发任务，默认关；自动配装/难度/困难→对决/曼弗雷德六徽记连打；简中/英文）、`_open_portrait_tab` 窄屏头像页签、4C 首领头像滚动校验+图鉴坐标缩放、噩梦巢穴续刷复核、云游戏领奖 ESC 前重读帧、3840×2160 窗口、ok-script 3.0.40（子会话提权/就绪校验、本地源码跳过更新检查）、Mac 实验入口源码；② 6 条 host_patches 人工三方合并（以官方 v4.0.5 正式 zip 为基线）：`config.py`（版本 `v4.0.7.00` + trigger_tasks 增 SquareUpTask，patched_sha1 `cc7472bd…`）、`ok/core/start_controller.py`（`e76c616e…`）、`ok/ui/qt/tasks/tasks_page.py`（`28640467…`）、`src/task/FarmEchoTask.py`（`a06bb867…`）、`ok.po`/`ok.mo`（`2b285ef3…`/`c1eed6d0…`，mo 814 条 gettext 回读 PASS）；其余 13 条自动重打；GB 自有行零丢失；③ `tools/upgrade_from_zip.py` `PROTECTED_SUBPATHS` 增 `assets/images/`（51 张特性参考图不被清）；④ 内置插件不变（coco v3.0.7 / 工坊 v1.4.0 / ok-cube-duel v1.2.5 / 云视角锁 v1.0.0）；上游新增 SquareUp 任务与 ok-cube-duel 插件重叠（均默认关，二者选一，分析见工作流程 §53）；⑤ 测试/E2E 默认包名改 v4.0.7.00；上游改动文件 18（16 py + po/mo）、自有跟踪 436。
- **v4.0.7.00 增补（2027-01-02 20:30，同号重建，待审核）**：① 新增内置第 5 个第三方插件 `ok_import/ok_darts/`（上游 Ryshcyn/ok-darts v1.0.3，MIT；本地仓 `ok-darts` 基线 `b7baba2` + 适配 `69a8521`：`input_driver.py` 云后台相对移动改自持虚拟光标 + `page.mouse.move()`（Playwright 1.65 已移除 `Mouse._x/_y/_dispatch`）、补上游仓库 MIT LICENSE + README 适配说明；TriggerTask 默认关）；② `PluginTab.py` 重写 + 侧边栏收纳（`8b115e08…`）；`AboutTab.py` 相关项目加 ok-darts 上游（`7e50b748…`）；③ 测试：宿主 68→77（+`test_plugin_fold.py` 3、+`test_ok_darts_adapter.py` 6）、E2E isolated_host 增插件页/收纳断言、`test_about_links` +1 URL；④ 口径：用户文档去除上游 Mac 实验入口表述（属上游自身内容，与 OKWW-GB 无关）；⑤ 重建包 share 325,558,113 B / update 325,555,384 B / index 2,701 B（share 7905 / update 7896 条目，manifest 7841 / root_files 52）；自有跟踪 446（含头像 121；内置插件 243）。
- **v4.0.7.00 增补 2（2027-01-02 21:10，同号重建，待审核）**：① **`ok-team-workshop-GB` v1.4.0 → v1.4.1**（16 文件，内置插件 243→242、自有跟踪 446→445）：删除 `WorkshopExtras.py` 与 `WorkshopTab.py` 尾部 `# >>> ok-workshop extras` 挂载块（自更新残留；维护者口径「所有插件都不允许自动更新」），插件仓新增 `tests/test_no_self_update.py` 4 项（工坊 33→37 项）；② **`PluginTab.py` 修订（`4bc9c7b0…`）**：默认不再收纳（全部插件保留侧边栏，收纳改为手动开关）、`_rebuild_rows` 补回 stretch + 插件行固定高度（修列表被拉高）、任务+自定义页合并 pill 条（COCO 3 任务 + 4 自定义页可切）、文案改走 `og.app.tr` + `ok.po`/`ok.mo`（`016813ac…`/`4ec0fe45…`）新增 55 条 zh_CN 译文（mo 814→866 条含 header，gettext 回读 PASS）、按钮文案「停用插件/启用插件」「从侧边栏收起/显示在侧边栏」「打开独立页面」；③ 测试同步：`test_plugin_fold.py` 默认策略改全 pinned、isolated_host E2E 断言（默认无收纳 / 中文文案 / COCO 7 页签 / 列表 stretch+Fixed / 手动收纳往返）；宿主 77 + 插件 184 + 工坊 37 = **298 项**；④ `ok-cube-duel` 本轮一字节未改；⑤ 重建包：`dist/` share / update / index（哈希见工作流程状态块 / DEVLOG）。
- **v4.0.7.00 增补 3（2027-01-02 21:50，同号重建 rev3，待审核）**：① **侧边栏分组**：原「运行」→「原版运行」、新增「插件运行」（`SECTION_PLUGIN_RUN="plugin_run"`）；`ok/ui/qt/MainWindow.py`（`acbcc001…`）与 `ok/ui/qt/plugins/imported_tabs.py`（`934191fc…`）新登记 host_patches（19→**21** 条 = 20 上游文件 + GalGameTask；上游改动文件 18→**20**）；② **栏目自由移动**：`ok/ui/qt/kit/navigation.py`（`144c532f…`）右键菜单 上移/下移/移动到分组/重置布局 + 布局存 `configs/nav_layout.json`（启动/插件导入后回放）+ 空分组自动隐藏；`ok.po`/`ok.mo`（`5300e029…`/`6923ef0c…`）新增 6 条中文（原版运行/插件运行/上移/下移/移动到/重置侧边栏布局，mo 872 条含 header）；③ **插件页最终形态**：`PluginTab.py`（`46bcdddc…`）只保留 左侧插件列表 + 右侧头部操作条（不内嵌 TaskDetail/自定义页、不展开全宽/合并页签），**删除检查更新/更新到新版/后台自动检查**（插件只随整包更新）；④ 测试：新增 `tools/tests/test_nav_layout.py` 5（宿主 77→**82**；宿主 82 + 插件 184 + 工坊 37 = **303**），`e2e_isolated_host.py` 重写插件页/分组/移动断言并增 `FStartCombatTask` 实时读设置探针；⑤ 重建包：share **325,556,965 B** `76fe6c9f…` / update **325,554,236 B** `1a02a211…` / index **3,100 B**（条目 7904/7895、清单 7840/root 52）。
- **v4.0.7.00 增补 4（2027-01-02 22:00，同号重建 rev4，待审核）**：① **`PluginTab.py` 修订 4（`c9366720…`）**：「打开独立页面」按钮对所有插件显示（每个插件都有侧栏页面：任务页或自定义页；停用/未加载置灰），点它跳到该插件自己的侧栏页（cube → `tasks_page_ok_cube_duel`、COCO → `tasks_page_ok_coco_battle`、darts → `tasks_page_ok_darts`、工坊 → 它的自定义页）；② **工坊 / COCO 插件补 `manifest.json` `description`**（插件页卡片展示；工坊仓提交含 dist 重建 `ok_team_workshop-1.4.1.zip` 16 文件 346,044 B sha256 `27a5eebd…` + sidecar 95 B；coco 仓 `manifest.json` + CHANGELOG rev5）；③ **`AboutTab.py` 修订（`10355ddb…`）**：相关项目括号表述统一——ok-ww（官方原版）、ok_coco_battle / ok-team-workshop-GB（本项目插件）、coco-ww（插件上游）、coco-ww-char-code（工坊上游）、okwwgb-plugin-guide（插件开发指南）、ok-cube-duel / ok-cloud-pointer-lock / ok-darts（第三方插件）；`test_about_links.py` 增名称断言（3 项不变）；④ 群友反馈「过剧情按 F 自动攻击」分析：非 GB bug（coco 上游 `AutoCombatTask.should_start_combat_by_key` 只排除 `is_open_world_auto_combat()`＝非大世界，剧情副本 `in_realm()` 为真 → F 开战；默认 `按 F 开始战斗=True`；关掉即恢复），建议插件侧加对话界面防护（未改代码）。
- **v4.0.7.00 增补 5（2027-01-02 23:00，同号重建 rev5，待审核）**：**内置插件同步上游 coco-ww v4.0.19**（宿主自身代码/补丁无改动，host_patches 仍 21 条）：① `ok_coco_battle` v3.0.7 rev5 → **v3.0.8**（176 文件 = 172 + `char/kits.py` + `task/kit_switch.py` + 2 新特征模板；镜像 v4.0.18→v4.0.19 三方合并 3 冲突；GB 适配：旧宿主 ok-script 3.0.40 的 `before_input`/`paused_seconds`/`check_key_interval` 兼容层、新模板 `ok_coco_battle/` 命名空间、**剧情/对话界面按 F 不开战**；新增 `test_upstream_v4_0_19.py` 16 项 + `test_upstream_v4_0_19_pause.py` 5 项 → 插件 13 模块 205 项；dist `ok_coco_battle-3.0.8.zip` 176 文件 1,130,007 B sha256 `03a99412…` + sidecar 93 B）；② `ok_team-workshop-GB` v1.4.1 **rev2**（16 文件；vendor/TeamDetails.py 同步 `STYLE_FARM`/`code_scenes`，WorkshopTab 用它显示/筛选场景；测试 38 项；dist 重建 16 文件 346,504 B sha256 `879bf128…` + sidecar 95 B）；③ 自有新增/替换跟踪 324→**328**、内置插件 242→**246**、合计 445→**449**；④ 群友「夜之城副本过剧情按 F 自动攻击」修复（插件侧对话 UI 防护）。
- **v4.0.7.00 增补 6（2027-01-02 23:40，同号重建 rev6，待审核）**：① **ok-cube-duel 规则补丁 rev1**（本地仓 `64b4752`；按游戏内计分面板与规则文本独立重写，未复制 AGPL 源码）：聚响对子表 `{1:350,2:100,3:120,4:150,5:200,6:250}`、L2 双对子按对子原值 +10%；共舞顺子按连数 600/750/900/1250（6 连走共舞表、命运仍 1500）；铸铁/瑰盐/深空按所在得分组合归属加分（`combo_face_groups`）；衡平·Ⅹ 按文本百分比（默认 20%）；律令·Ⅶ 上限 = 敌方阶段最大生命 //4（`_enemy_max_hp` + `weather_with_enemy_hp_cap`，回退 1600）；深黄任意面首次重投锁点、橙红重投必出不同面；`dp_tables.npz` 重算（82,396→83,231 B）；斩杀优先排序 + 封顶/剩 1 骰硬规则；`manifest.json`/任务描述/README 写明与官方原生任务二选一的分工；② 新增宿主单测 `tools/tests/test_ok_cube_duel_rules.py` 14 项（宿主 96、合计 339）；③ 夜之城对话截图模板实测命中（`btn_auto_play_dialog` 0.995 / `btn_dialog_eye` 0.986，阈值 0.75）；④ rev6 中间包 share 325,632,605 B / update 325,629,876 B / index 4,050 B（随后 rev7 重建，见下条）。
- **v4.0.7.00 增补 7（2027-01-03 00:30，同号重建 rev7，待审核；维护者 23:56：方块对决两任务必须互斥 / ok-cube-duel 迭代 1.2.6 / 全仓审查 / 整理工作流程与过时文档）**：① **官方「方块对决·命运博弈」与插件「命运博弈」强制互斥（框架级）**：`ok/task/task.py` `TriggerTask` 新增 `exclusive_group` / `exclusive_group_peers()` / `disable_exclusive_group_peers()`，`enable()` 后自动停用同组其它已启用任务；`src/task/SquareUpTask.py` 声明 `exclusive_group = "square_up"`；`ok/core/task_manager.py` 新增 `_enforce_exclusive_triggers()`（启动/重载后同组只留 1 个：配置 mtime 最近者胜，平手内置优先，写回 `_enabled`），`ok/core/start_controller.py` `_mark_task_enabled` 同步兜底；host_patches 21→**23 条**（新增 `ok/task/task.py`、`src/task/SquareUpTask.py`；`task_manager.py`/`start_controller.py` 哈希更新）；② **ok-cube-duel 升 v1.2.6**（本地仓 `ee7539f`）：`manifest.json` 1.2.6 + 描述「开启一个会自动停用另一个」，`CubeDuelBattleTask.exclusive_group = "square_up"`，README 同步；仍 42 文件默认关、内置副本一致；③ 新增宿主单测 `tools/tests/test_trigger_exclusive.py` 6 项（宿主 **102**；合计 **345** 项）；`e2e_isolated_host.py` 增 `exclusive_guard` 探针验证真实两任务双向互斥与启动收敛；④ 仓库/发行包/默认开关审查（`开发者工作流程.md` §16）：无密钥入库、本机路径/主机名脱敏（DEVLOG / GIT-LOG / upgrade_from_zip.py / coco 与工坊总账）、zip 无 tools/内部文档/tests/pyc/用户配置，默认开关清单落 §16.3；⑤ 文档：`okwwgb-plugin-guide` 补 manifest description/author、插件页与侧边栏、`exclusive_group`、禁自更新（已推 main `2b5f3be`）；两插件仓脱敏提交 `7a74d87` / `de7796c`（本地）；⑥ 包 share **325,634,734 B** `453455e5…` / update **325,632,005 B** `bc2653fe…` / index **4,038 B**（share 7908 / update 7899 条目，manifest 7844 / root_files 52）。
- **v4.0.5.00**（2027-01-01，待审核；v4.0.3.00 未发布即被取代）：同步官方 ok-ww **v4.0.5**（含 v4.0.4；`upgrade_from_zip.py --apply`：新增 25 / 变更 70（含 18 自有补丁文件）/ 删除 443=仅未跟踪 `__pycache__`；提交 `9b6ed5d`）。① 上游变化：修 v4.0.3 云鸣潮浏览器启动即关（#2005）、副本连续两次走不到奖励退出重试（#2001）、培养目标提示区分、周常乐园装饰文字误读（#2008）、自动战斗角色短暂识别不到不崩溃（#2016）、边框细缝、Apple Silicon Mac 实验性前台支持（源码运行，Windows 包不启用）；② 7 条 host_patches 人工三方合并（`config.py`、`start_controller.py`、`connection.py`、`tasks_page.py`、`DailyTask.py`、`ok.po`/`ok.mo`；其余 12 条自动重打，manifest 19 条重算）；③ `stealth/restore/` 14 文件按官方 v4.0.5 LF 重建；④ 内置 `ok_coco_battle` 升 **v3.0.7**（171 文件；rev2 补齐页签 UI：配队表卡片+整行拖动、增幅列算力支援 + AidPickDialog、选轴定位筛选/详情卡、开打前 ask_matrix_aid 门禁；coco-ww v4.0.15→v4.0.18：矩阵算力支援/定位/实拍卡面/工坊索引跟随，`assets/char_heads/cards/` 46 张实拍卡面进宿主；刷 4C 桥接层对齐宿主：头像图鉴选 Boss + 旧名字配置迁移、云游戏出错重启（默认关）、名字学习过滤修复；宿主 `BookSelect`/`BossBook` 同改）；⑤ 新增宿主测试 `test_boss_book_learning.py` 6 项（宿主 59→65）；⑥ 版本行 `v4.0.5.00` 与 CHANGELOG/README/NOTICE/PACKAGE/DEVLOG/release-notes/E2E 默认包名同步；⑦ 自有跟踪 382（261 + 头像 121）；⑧ 工坊 `ok-team-workshop-GB` 升 **v1.4.0**（17 文件；对齐 coco-ww v4.0.18 队伍数据：vendor 加载器/TeamDetails/TeamVariants/MacroKit/builtin_code_history/team_details_i18n、队伍配置 details 导出与列表定位列、导入存档语义 + 存档下拉切换/删除；rev2–rev4 弹窗整页滚动、队伍列表头像/按主C分组/多词搜索、工坊列表头像与悬停配置卡；rev5 界面照上游重做（8 列工坊弹窗/卡片式导出/存档栏/拉取同队）；rev6 特性参考图 51 张 + 头像兜底；工坊 33 项单测）。
   rev6（2027-01-02，同号重建，待审核）：插件镜像 `task/WWOneTimeTask.py`（深塔/矩阵/海墟开跑切前台）+ `manifest.json` 注册隐藏兼容壳 `FStartCombatTask`（旧队伍代码读按 F 开始战斗设置）→ 插件 172 文件、184 项测试；工坊 33 项；宿主 `assets/images/` 51 张；自有跟踪 434（313 + 头像 121）。

- **rev8（2027-01-03 00:36，无代码改动）**：仅文档记账口径修正（工坊 v1.4.1 rev2/16 文件、cube 1.2.6、补 `ok_darts` 段、tools/docs/test 计数、更新清单 7844 条、五插件 246 文件、增补 6/7）与临时文件清理；宿主补丁/包内程序文件与 rev7 相同（dist 因 NOTICE/CHANGELOG 文档修正重建，share 325,635,539 B / update 325,632,810 B / index 4,038 B）。
- **rev9 / 发布（2027-01-03 00:58，无代码改动）**：订正 `.gitignore` `cache/playwright` 注释（用户登录数据，禁止清理）与 CHANGELOG rev8 措辞后重建发布包；`check_release_ready` 40/40；GitHub Release 四资产（share 325,635,673 B `ca1a305f…` / update 325,632,944 B `c9878d86…` / index 4,038 B）+ CNB/AtomGit stable 同步并三源复核一致；ok_coco_battle v3.0.8 / 工坊 v1.4.1 同日发 Release。
