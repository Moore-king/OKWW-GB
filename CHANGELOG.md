# OKWW-GB 更新日志

OKWW-GB = ok-ww 官方版 + stealthfw 隐蔽层（2.0.0）+ 队伍工坊插件（1.4.2）+ 本项目的集成修复。

## 版本号规则

```
OKWW-GB 版本 = <ok-ww 官方版本>.<两位修订位>
```

- 官方发新版（例如 v3.8.28）→ 本项目同步升级，版本号变成 **v3.8.28.00**，修订位归零；
- 官方版本不变、本项目又改了东西 → 修订位 +1，固定两位：**v3.8.28.01**、`v3.8.28.02`……`v3.8.28.99`。
- 修订位**只在本项目内**有意义，不表示任何官方改动。

当前版本：**v4.0.7.01**（上游基线 ok-ww v4.0.7，2027-01-03 修订位更新）

## v4.0.7.01 — 2027-01-03

**内置插件更新（官方基线仍 v4.0.7）：`ok_coco_battle` v3.0.9（重开 / 暂停菜单快速刹停 + 清空角色实例）+ `ok-team-workshop-GB` v1.4.2（工坊列表「已导入 / 将覆盖」状态标注）+ `ok-cloud-pointer-lock` v1.1.0（上游热切换重构：手操显示菜单鼠标、刷新/重连重同步，默认关）。**

- **`ok_coco_battle` v3.0.9（176 文件；仅改 `coco_src/combat_tasks.py`）**：后台 50ms 线程监测物理 ESC 上升沿（脚本自按 ESC 过滤、前台且未暂停才计）与 `executor._last_frame` 纯黑加载屏（32 步长采样、连续 ≥0.35s）；`AutoCombatTask.sleep()` / `next_frame()` 末尾只查两个布尔位，命中后 `reset_auto_combat`（清 `chars` / `freeze_durations` + 脱战状态）并抛 `NotInCombatException`（ESC 后 0.15s 核对 `in_team()[0]`，2s 窗口）；`run_auto_combat` 正常结束也清空 `chars`，下一局按 F 从启动轴第 1 帧开始；不改镜像、不加设置项、不改默认值。新增 `tests/test_combat_fast_abort.py` 10 项 → 插件 14 模块 **215 项**；E2E 新增 `fast_abort` 探针。
- **`ok-team-workshop-GB` v1.4.2（16 文件；仅改 `WorkshopTab.py`）**：新增 `local_team_import_status` 读本地 `custom_teams/<队伍>/team.json` 对比版本/作者——同版本按钮「已导入」（可重导），本地已有但版本/作者不同悬停提示「本地已有该队伍代码（vX 作者），导入将覆盖」；导入成功后弹窗即时刷新；五语言词条同步；新增 `tests/test_workshop_import_status.py` 3 项 → 工坊 **41 项**。
- **`ok-cloud-pointer-lock` v1.1.0（4 文件，上游 v1.0.0 → v1.1.0）**：上游 `CloudPointerLockTask.py` +232/-81（热切换桥接重构、手操时临时显示菜单鼠标、刷新/重连自动重同步；脚本名改「云鸣潮视角热切换」）；适配：删 `plugin_updater.py` 与 `install_updater_ui()` 接线、`_enabled` 默认 `False`（桥接初始 `fake` 上游已自带）、保留 MIT `LICENSE`、README 补适配说明；新增宿主单测 `tools/tests/test_ok_cloud_pointer_lock.py` 2 项。
- **版本号**：`v4.0.7.00` → `v4.0.7.01`（修订位 +1）；`working/config.py`、`app.json`、`host_patches/files/config.py` + `manifest.json`（`config.py` patched_sha1 `6531699c…`）、E2E 默认包名/版本、NOTICE / README / PACKAGE / vs-upstream / release-notes/v4.0.7.01.md 同步；`ok-cube-duel` 未动（WuwaSquareUp-Assistant v1.2.14 的 cube 引擎/数据与规则补丁 rev1 已吸收内容一致，无新规则可吸收）。
- **文档**：两插件 README/CHANGELOG/总账（coco v3.0.9、工坊 v1.4.2、云视角锁 v1.1.0）；工作流程 §2/§2.1/§13/§13b/§13c/§14/§15/§16 与历史复盘 §65。

## v4.0.7.00 — 2027-01-02

**同步官方 ok-ww v4.0.7（含 v4.0.6：新增「方块对决·命运博弈」自动任务 / 4C 首领头像滚动与图鉴坐标缩放修复 / 噩梦巢穴续刷 / 云游戏领奖重读帧 / 3840×2160 窗口 / ok-script 3.0.40）+ 新增内置「飞镖自动对局」插件 + 插件页重做（只保留插件列表与操作条 · 无内嵌详情 · 无更新入口 · 中文文案）+ 侧边栏分「原版运行 / 插件运行」且栏目可右键移动 + 工坊 v1.4.1（移除自更新残留）+ 内置插件同步 coco-ww v4.0.19（ok_coco_battle v3.0.8 / 工坊 v1.4.1 rev2）+ 剧情对话界面按 F 不开战 + 保留全部 GB 自有改动**

- 同步官方 ok-ww **v4.0.7**（含 v4.0.6，`upgrade_from_zip.py --apply`：预览 新增 13 / 变更 54 / 删除 469（均为 `__pycache__` 等非源码）；6 个冲突补丁文件人工三方合并，其余 13 条自动重打）：
  - **上游新变化**：新增 4.0 骰子活动「方块对决·命运博弈」触发任务（`src/task/SquareUpTask.py` + `src/task/square_up/`：简中/英文客户端，走到对手前打开挑战详情 → 自动配装/选难度（含困难→对决连打与对决押注）→ 打完收尾；含教学引导、曼弗雷德六徽记连打、结算自动继续、2 倍速）；修复 PC 窗口窄于 16:9 时 Boss 血条位置偏移检测（#2014）；修复 4C 声骸首领头像列表滚动校验与图鉴坐标按分辨率缩放（#2020）；噩梦巢穴支持继续完成已有进度的指定巢穴并在推进前复核一次缺失进度（#2019）；云游戏领取奖励弹窗重试 ESC 前重新读取一帧（#2009）；窗口大小新增 3840×2160；ok-script 升 3.0.40（Windows 子会话代理提权/就绪校验、本地源码检出跳过启动更新检查并说明不支持更新的环境）。（上游 v4.0.6 另附 Mac 入口源码，属上游自身内容、与 OKWW-GB 无关，不属于本包改动。）
  - **三方合并（以官方 v4.0.5 正式 zip 为基线）**：`config.py`（版本行 `v4.0.7.00`，并入 `trigger_tasks` 的 `SquareUpTask`，GB 全部自有段保留）、`ok/core/start_controller.py`（保留自动启动游戏门禁）、`ok/ui/qt/tasks/tasks_page.py`（保留插件任务页去重分组 + 分区收紧）、`src/task/FarmEchoTask.py`（并入上游 `_open_portrait_tab` 等，保留 GB 特异梦魇按名字选/旧名字迁移/重挑复核）、`i18n/zh_CN/LC_MESSAGES/ok.po`（并入 SquareUp 等新文案，保留 GB 15 条）；`ok.mo` 用自写 GNU mo 编译器按合并后 po 重编（814 条含 header，gettext 回读校验 PASS）。GB 自有行存活核查：config 222 / start_controller 23 / tasks_page 14 / FarmEchoTask 135 / po 30 行全部保留（仅版本行按规则换新）。
  - **工具**：`tools/upgrade_from_zip.py` 的 `PROTECTED_SUBPATHS` 增 `assets/images/`（工坊 51 张角色特性参考图；上游 zip 不带，未保护会被「官方没有就删」清掉）。
  - **内置插件**：ok_coco_battle **v3.0.8**（176 文件，新增同步 coco-ww v4.0.19，见下）、ok-team-workshop-GB **v1.4.1**（16 文件，rev2 同步 v4.0.19 定位/场景，见下）、ok-cube-duel v1.2.5（本轮一字节未改）、ok-cloud-pointer-lock v1.0.0；另有新增第 5 个 ok-darts v1.0.3（见下）。**注意**：上游新增的「方块对决·命运博弈」任务与内置 ok-cube-duel 插件功能重叠（均已随包、默认关闭），请只启用其中一个；比较与建议见 `开发者工作流程.md` §53 / DEVLOG 当轮记录。
  - **新增第 5 个内置第三方插件 `ok-darts`（飞镖台·旧伊甸 自动对局；上游 Ryshcyn/ok-darts v1.0.3，MIT，本地仓 `ok-darts` 适配提交 `69a8521`）**：`ok_import/ok_darts/` 8 文件（`DartsBattleTask.py` / `geometry.py` / `vision.py` / `input_driver.py` / `__init__.py` / `manifest.json` + 上游仓库 main 补入的 `LICENSE` + 适配说明 `README.md`），任务名「飞镖自动对局」，TriggerTask 默认关；301/501/701 最优收尾 + 闭环准星伺服 + 黄色完美区/白针追踪 + 结算自动退出（需游戏内金色稳定性最高飞镖）。相对上游唯一行为改动：云鸣潮后台相对移动不再用 Playwright 1.65 已移除的私有接口（`Mouse._x/_y/_dispatch`），改为驱动自持虚拟光标 + `page.mouse.move()`（桥接 `__okDartsAimBridge` 照旧接管 movementX/Y）。
  - **插件页重做 + 侧边栏收纳**（思路借鉴 Ryshcyn/ok-plugin-workshop，按宿主结构重写，不引入其在线商店/自更新/Git 分支通道）：`ok/ui/qt/plugins/PluginTab.py` 重写为左右两栏——左列可搜索已装插件列表，右栏复用宿主 `TaskDetail` 直接启停/触发开关/配置/实时信息（多任务带页签），纯自定义页插件页面内嵌显示并支持「展开全宽」「独立页面」；启用/停用、检查更新/更新到新版/取消待生效、删除集中在右栏头部并显示加载错误/待生效/更新提示。**侧边栏收纳**：只带任务页的插件默认收进插件页、不再在左侧边栏各占入口（当前：命运博弈、云鸣潮视角锁、飞镖自动对局），带自定义页的插件默认保留（COCO 战斗与打本、队伍工坊）；每个插件可单独「固定到侧边栏 / 收纳到插件页」，状态存 `configs/plugin_nav.json`（用户数据，不进包、不改插件目录）；热加载/启停插件后自动重新应用（反射 `ImportedTabs.refresh`）。
  - **插件页修订（同号重建；维护者 20:53 反馈首版不满意后）**：① **默认不再收纳**——所有插件页保留在左侧边栏（首版默认把纯任务插件收进插件页，真机一开就找不到；现在收纳只是手动开关，点「从侧边栏收起 / 显示在侧边栏」才生效，状态仍存 `configs/plugin_nav.json`）；② **修左侧插件列表被拉高**：`_rebuild_rows` 清空后补回底部 stretch、插件行垂直方向固定高度；③ **中文文案补全**：PluginTab 全部文案改走 `og.app.tr`，新增 55 条 zh_CN 译文进 `i18n/zh_CN/LC_MESSAGES/ok.po` 并重编 `ok.mo`（866 条含 header），按钮改为「停用插件 / 启用插件」「从侧边栏收起 / 显示在侧边栏」「打开独立页面」；④ **任务与自定义页合并一个 pill 条**（任务在前、自定义页在后）：COCO 战斗与打本在插件页里可直接切换 3 个任务 + 首页 / 详细面板 / 结束挑战 / 跑轴记录 4 个自定义页（内嵌显示、可展开全宽 / 打开独立页面）；⑤「打开独立页面」按钮只在选中自定义页页签时出现。
  - **内置 `ok-team-workshop-GB` 升 v1.4.1（16 文件；维护者口径：所有插件都不允许自动更新）**：删除残留的 `WorkshopExtras.py`（v1.2.2 起 `attach()` 已是空操作、界面无按钮，但 305 行自更新器与挂载块一直在包内）和 `WorkshopTab.py` 尾部 `# >>> ok-workshop extras` 挂载块（`_install_workshop_extras`）；包内不再有任何更新检查 / 下载 / 暂存代码，只随 OKWW-GB 整包更新或由宿主插件页管理。插件仓 `tests/test_no_self_update.py` 4 项（工坊 33 → 37 项）；已核查其余 4 个内置插件（coco 3.0.7 / cube-duel 1.2.5 / cloud-pointer-lock 1.0.0 / darts 1.0.3）均无自更新代码；ok-cube-duel 本轮一字节未改。
  - **插件页与侧边栏修订 2（同号重建 rev3；维护者 21:28 再反馈）**：① **插件页只保留「左侧插件列表 + 右侧头部操作条」**（标题/版本/来源/描述 + 停用插件/启用插件、从侧边栏收起/显示在侧边栏、打开独立页面（仅带自定义页的插件）、取消待生效、删除插件）；移除上一版内嵌的 TaskDetail 设置详情、自定义页内嵌、展开全宽与合并页签——插件功能页面本来就在左侧边栏各自展示，不再重复一份。② **删掉插件页的检查更新 / 更新到新版 / 后台自动检查**（维护者：插件不允许自动更新；插件只随 OKWW-GB 整包更新）。③ **侧边栏「运行」拆成「原版运行」与「插件运行」**：原版页面（任务/计划任务/日志/子会话）留在原版运行，插件贡献的页面（任务页 + 自定义页）统一进插件运行；分组空了自动隐藏。④ **侧边栏栏目可自由移动**：栏目上右键「上移 / 下移 / 移动到（原版运行/插件运行/游戏/开发）/ 重置侧边栏布局」，布局存 `configs/nav_layout.json`（用户数据，不进包），启动与插件页重建后自动回放。⑤ host_patches 新增 2 条登记（`ok/ui/qt/MainWindow.py`、`ok/ui/qt/plugins/imported_tabs.py`，manifest 19→**21** 条 = 20 上游文件 + GalGameTask 保留）；新增 6 条 zh_CN 译文（原版运行/插件运行/上移/下移/移动到/重置侧边栏布局，ok.mo 872 条）；新增 `tools/tests/test_nav_layout.py` 5 项（宿主 77→82）。
  - **插件页 / 关于页修订 3（同号重建 rev4）**：① **「打开独立页面」按钮对所有插件显示**（每个插件在侧边栏都有独立页面——任务页或自定义页；点击跳到该页，未加载/停用时置灰）——此前只给带自定义页的工坊 / COCO 显示；② **工坊与 COCO 补上插件描述**（`manifest.json` 新增 `description`，插件页卡片标题下方展示；工坊 v1.4.1 包同步重建）；③ **关于页「相关项目」括号表述统一**：`ok-ww（官方原版）`、`ok_coco_battle / ok-team-workshop-GB（本项目插件）`、`coco-ww（插件上游）`、`coco-ww-char-code（工坊上游）`、`okwwgb-plugin-guide（插件开发指南）`、`ok-cube-duel / ok-cloud-pointer-lock / ok-darts（第三方插件）`；④ 群友反馈「过剧情按 F 自动攻击」核查结论：非 GB 引入的 bug，属 coco 上游设计（只排除大世界，剧情副本被算作副本，默认开启「按 F 开始战斗」）；建议后续在插件侧加「对话/剧情界面忽略 F」防护。
  - **内置插件同步上游 coco-ww v4.0.19（同号重建 rev5；维护者 22:33 告知上游更新）**：
    - **`ok_coco_battle` v3.0.7 rev5 → v3.0.8**（176 文件；镜像 v4.0.18 → v4.0.19：新增 `char/kits.py`、`task/kit_switch.py`，20 文件三方合并更新；按机制切人、大招不漏放、按 F9 暂停恢复从断开处接着打、边普攻边放大招 R 不再按不出（每键独立间隔）、自动矩阵点卡/前往失败自动补点、选 Boss 半截按钮先翻屏、跑轴记录暂停恢复马上续记；GB 适配：旧宿主 ok-script 3.0.40 无 `before_input`/`paused_seconds`/`check_key_interval` 的兼容层；新特征模板 `lily_heavy_tale`/`youhu_no_antique` 放插件 `assets/templates/` 走 `ok_coco_battle/` 命名空间；**剧情/对话界面按 F 不再误开自动战斗**（检测 `btn_dialog_close`/`btn_auto_play_dialog`/`btn_dialog_eye`，修夜之城剧情副本反馈））；新增单测 `test_upstream_v4_0_19.py` 16 项 + `test_upstream_v4_0_19_pause.py` 5 项（插件 13 模块 205 项）；dist `ok_coco_battle-3.0.8.zip` 176 文件 1,130,007 B sha256 `03a99412…` + sidecar 93 B；插件仓提交 `054e170`。
    - **`ok_team-workshop-GB` v1.4.1 rev2**（16 文件；`vendor/TeamDetails.py` 同步 v4.0.19：`STYLE_FARM`/`farm4c`「刷4C」定位 + `code_scenes`；`WorkshopTab.py` 筛选/列表/搜索/悬停改用它，没填配置的老包按工坊索引显示场景；测试 37→38 项；dist 重建 16 文件 346,504 B sha256 `879bf128…` + sidecar 95 B；插件仓提交 `6df687b`）。
  - **内置 `ok-cube-duel` 规则补丁 rev1 + 插件页区别说明（同号重建 rev6；维护者 23:21「那就按你说的来」）**：把 WuwaSquareUp-Assistant 核对出的计分/规则纠错按事实独立重写进 ok-cube-duel（本地仓提交 `64b4752`，仍记上游 v1.2.5 + OKWW-GB 规则补丁 rev1，MIT，42 文件）：聚响对子基础分 `{1:350,2:100,3:120,4:150,5:200,6:250}`、L2 双对子改为按对子原值各 +10%（不再整单 ×1.10）；共舞顺子只按连数 600/750/900/1250（与起点无关，6 连走共舞表）；铸铁/瑰盐/深空方块只对**所在得分组合**满足条件的骰子加分（新增 `combo_face_groups` 按组归属判定）；衡平·Ⅹ 的 1/5 点降分按规则文本百分比（默认 20%，旧写死 0.55）；律令·Ⅶ 单次伤害上限改为对手阶段最大生命 // 4（任务层以本场观测到的最高敌方血量 // 4 动态设置 `WeatherModifiers.damage_limit`，拿不到回退 1600，旧写死 1600/1650）；深黄方块任意点数首次重投锁点（回合内第二次起按普通骰）、橙红方块重投必出不同点数（其余五面各 0.2）；`dp_tables.npz` 按新计分重算（仅聚响/共舞两套表变化，82,396→83,231 B）；可斩杀时直接结算优先于更高重投期望（`finish` 排序）、达到单次伤害上限 / 最低选骰数场地剩 1 骰无法合法选取时按规则强制结算/提前结算。**插件页区别说明**：`manifest.json` description 与任务 description 写明「官方原生「方块对决·命运博弈」任务负责全流程（找对手/配装/选难度到结算），本插件只接管战斗内投掷/选骰/重投/结算，二者只启用一个」；README 增「和官方原生任务怎么选」对照表 + 「OKWW-GB 规则补丁」清单，并清掉残留的「插件内一键更新」旧文案。新增宿主单测 `tools/tests/test_ok_cube_duel_rules.py` 14 项（宿主 82→96，合计 339 项）；内置副本与本地仓 `diff -rq` 零差异；其余 5 个内置插件不变。
  - **官方「方块对决·命运博弈」与插件「命运博弈」强制互斥 + ok-cube-duel 升 v1.2.6（同号重建 rev7；维护者 23:56）**：① **宿主框架（host_patches 21→23 条）**：`ok/task/task.py` `TriggerTask` 新增类属性 `exclusive_group`、`exclusive_group_peers()`、`disable_exclusive_group_peers()`，`enable()` 后自动停用同组其它已启用任务；`src/task/SquareUpTask.py` 声明 `exclusive_group = "square_up"`；`ok/core/task_manager.py` 新增 `_enforce_exclusive_triggers()`（启动加载/插件重载后把同组已启用触发任务收敛为 1 个：最近启用者胜，时间相同或取不到时内置任务优先，并写回 `_enabled`；`__init__` / `load_imported_tasks` / `_reload_tasks` 末尾调用）；`ok/core/start_controller.py` `_mark_task_enabled` 启用后同步停用同组任务（防止开始任务/启动器路径绕过）。② **ok-cube-duel 升版 1.2.6**（本地仓提交 `ee7539f`；`manifest.json` version 1.2.5→1.2.6，description 写明「开启一个会自动停用另一个」；`CubeDuelBattleTask` 声明 `exclusive_group = "square_up"`、任务描述同步；README 徽章/适配说明/对照表同步；仍为 42 文件、默认关）；内置副本同步。③ **测试**：新增 `tools/tests/test_trigger_exclusive.py` **6 项**（启用一侧自动停用同组另一侧正反两向、组外/无组不受影响、启动收敛取最近启用者正反两向、mtime 相同/缺失时内置优先、单开无操作）；宿主 96→**102**（合计 **345** 项：宿主 102 + 插件 205 + 工坊 38）；E2E 隔离宿主新增 `exclusive_guard` 探针（真实 `SquareUpTask`/`CubeDuelBattleTask` 同组、双向 `disable_exclusive_group_peers`、`_enforce_exclusive_triggers` 只留一个并写回 `_enabled`）。④ **仓库与发行包卫生审查 + 文档整理**见 `开发者工作流程.md` §16（发行包无 tools/tests/内部文档/日志缓存文件内容；包内 `logs/`、`cache/` 空目录与内置插件 `CHANGELOG/NOTICE` 属可讨论项；跟踪文件中本机路径/主机名已脱敏；`docs/DEVLOG.md` 等内部运维文档是否继续公开待维护者决定）。
  - **改动记录补齐 + 临时文件清理（同号重建 rev8；维护者 2027-01-03「改动都要记录好，临时测试文件该删的删，不准删错」；**无代码改动**）**：① 改动总账补齐——`docs/OKWWGB-vs-upstream.md` 修正旧口径（`tools/` 顶层 13 py + 2 cmd、`host_patches/files/` 21 py + po/mo/清单、`tools/tests` 18 py、`docs/release-notes` 43 md；工坊 v1.4.1 rev2/16 文件；cube 1.2.6；更新清单 7844 条；ok_import 五插件 246 文件；`config.py` 版本行说明改「按版本写入，当前 v4.0.7.00」），补 `ok_darts` 自有文件段与「增补 6（rev6 规则补丁）/ 增补 7（rev7 互斥 + cube 1.2.6）」；`改动总账索引.md` 改为 22 个上游文件补丁 / manifest 23 条，新增 `ok-cube-duel` / `ok-cloud-pointer-lock` / `ok-darts` 三行（改动记录在各自 README 适配说明）；`开发者工作流程.md` §2.1 同步（adapted 25 / `NOT_MIRRORED` 67、AboutTab 11 项与括号表述、PluginTab rev4、互斥两行、tools 计数）；`ok-team-workshop-GB/docs/对上游coco-ww的改动总账.md` 更新 v4.0.19 口径（TeamDetails 572/606、CharacterCodeTab 2677 行、测试 13 项、manifest description）；`ok_coco_battle/docs/适配改动总账.md` 补桥接层文件与 v3.0.8 测试清单；`ok-cloud-pointer-lock/README.md` 清掉残留「插件内一键更新」旧文案；`NOTICE.md` 工坊改 v1.4.1 rev2 / 16 文件 / coco-ww v4.0.19、`README.md` 工坊 1.4.1；② 临时文件清理（送回收站）：`stealth_build.log`、各仓与内置副本 `__pycache__`、`.workbuddy/tmp/tog0~2.png`、`working/logs` 与 `working/screenshots`（旧测试截图 30 MB）、`%TEMP%/okww_e2e_old_ranged-incremental_*` 与 E2E 日志；**未动**用户数据 `working/configs/`、`working/cache/`、`cache/playwright/`（浏览器登录资料）、`python/` 运行时、`dist/`、`归档/`。
  - **发布构建（同号重建 rev9；维护者 2027-01-03 00:42 全部审核通过）**：无功能改动；订正 `.gitignore` 中 `cache/` 注释（`cache/playwright` 是 CDP 浏览器登录资料，用户数据，禁止当测试缓存清理）与 rev8 清理记录措辞；重建 share / update / index 并发布 v4.0.7.00。
  - 版本号 `v4.0.7.00`：`working/config.py`、`app.json`、`host_patches/files/config.py` + `manifest.json`（`PluginTab.py` 修订版、`AboutTab.py` 相关项目表述）、E2E 默认包名与断言、NOTICE / README / PACKAGE / vs-upstream / release-notes/v4.0.7.00.md 同步。

## v4.0.5.00 — 2027-01-01

**同步官方 ok-ww v4.0.5（修 v4.0.3 云鸣潮启动即关 / 副本奖励重试 / 周常乐园装饰文字 / 自动战斗角色短暂识别不到崩溃 / 边框细缝）+ 内置 ok_coco_battle v3.0.7（coco-ww v4.0.18 矩阵算力支援·定位·实拍卡面；刷 4C 补齐头像图鉴·云游戏重启·名字学习过滤）**

- 同步官方 ok-ww **v4.0.5**（含 v4.0.4，`upgrade_from_zip.py --apply`：新增 25 / 变更 70（含 18 个自有补丁文件）/ 删除 443=仅未跟踪 `__pycache__`）：
  - **上游新变化**：修复 v4.0.3 中云鸣潮浏览器启动后立即关闭的问题（#2005）；副本中连续两次走不到奖励处会退出副本并在次数限制内重试（#2001）；培养目标无法执行时提示区分「未加载 / 未识别出简中」；周常乐园忽略游历值下方细小装饰文字误读（#2008）；自动战斗短暂识别不到当前角色时不再崩溃（#2016）；修复按钮、选项卡片、任务行边框细缝；新增 Apple Silicon Mac 国际服客户端实验性前台支持（需源码运行，Windows 包不带 Mac 运行配置也不启用）。
  - **7 条宿主补丁人工三方合并**（其余 12 条自动重打；manifest 仍 19 条 = 18 上游文件 + GalGameTask 保留）：`config.py`（上游无结构变化，重放 GB 全部改动，版本 `v4.0.5.00`）；`ok/core/start_controller.py`（并入上游 macOS `_start_macos`/`start_device` 分支，保留 GB `_may_launch_game` 自动启动门禁）；`ok/ui/qt/shell/connection.py`（并入 macOS 设备标签/抓帧/交互选项，保留 GB 浏览器设备中文友好标签）；`ok/ui/qt/tasks/tasks_page.py`（并入选中任务卡圆角描边 `paint_rounded_border`，保留 GB 插件任务页不列分组页签 + 分区按内容收紧）；`src/task/DailyTask.py`（并入上游 `mac_foreground` 入口分支与培养目标提示区分，保留 GB `farm_echo_task()`/`run_farm_echo_task()` 兜底）；`i18n/zh_CN/LC_MESSAGES/ok.po`·`ok.mo`（并入上游新条目、去掉已废弃的旧培养提示条，保留 GB 15 条；mo 重建 743 条 gettext 回读 PASS）。
  - `stealth/restore/` 14 文件按官方 v4.0.5 zip 原版 LF 归一重建；文件口径：上游改动 18、自有跟踪 382（自有新增/替换 261 + 头像 121）、上游缺失 0。
- **内置 `ok_coco_battle` 升 v3.0.7**（同步 coco-ww v4.0.18 + 刷 4C 补齐宿主强项 + rev2 页签 UI 补齐，171 文件）：
  - 自动矩阵：**算力支援**（特殊回路献祭三名未耗疲劳限定五星、1.45 倍）、**定位**（椰果/进阶/轮椅/海墟上半，按定位认轴）、**实拍卡面认人**（没截过卡面的角色/皮肤也认得出，`cards/` 新增 46 张实拍卡面，头像 75→121）、1080p 疲劳数字先放大再读、工坊索引开打前自动跟随（三个本）、按配队表打矩阵照表打/开跑切前台/打崩局不拉低估分、全自动凹分顺序（椰果→进阶→轮椅）。
  - **刷 4C 对齐宿主**（插件是默认在用的主路径）：战歌重奏/讨伐强敌**头像图鉴选 Boss**（复用宿主 `boss_picker`，旧名字配置自动迁移为图鉴编号，特异梦魇仍按名字）；**云游戏出错重启** `Cloud Error Restarts`（0/1/3/5，默认关）；**Boss 名字学习过滤修复**（同屏两帧误读不再被当「稳定」学进下拉，找不到自动剔除；修复 `configs/boss_book_names.json` 学到「日日」这类脏名字的问题，宿主 `BookSelect`/`BossBook` 同步同改）。
  - **「自动打本」页签补齐上游 v4.0.18 界面**（rev2）：矩阵配队表一行一张卡片、按住整行可拖动换出场顺序（人、轴、算力支援跟着走）；奇点扩张「增幅」列多「算力支援…」项，
    选中弹窗挑献祭三人（按位置存 `matrix_aids`，换人/换队/删队/改回自动同步）；选轴面板按定位（轮椅/进阶/椰果/海墟上半）筛选、带配置的轴悬停显示配置卡；
    「开始自动矩阵」与首页右卡开始接开打前 `ask_matrix_aid` 门禁（仅全自动分析 + 奇点扩张才问）。
- **内置 `ok-team-workshop-GB` 升 v1.4.0（17 文件）——对齐 coco-ww v4.0.18 队伍数据、与 ok_coco_battle v3.0.7 互通**：
  - 数据层升级到 coco-ww v4.0.18（`vendor/CustomCharLoader` + 新增 `TeamDetails` / `TeamVariants` / `MacroKit` / `builtin_code_history` / `team_details_i18n`，由 `TeamCodeCompat` 装成 `src.char.*`）：队伍配置 `details`（场景/定位/号位/命座/武器/精炼/共效/说明）、同一队多份代码的存档库 `custom_team_variants`、`from src.combat.MacroKit import` 导出内联/导入折叠。
  - 工坊列表新增「定位」列（椰果/进阶/轮椅/海墟上半），搜索支持定位/场景；详情/导入/队伍信息显示队伍配置卡片（中繁日韩西五语言词条并入翻译兜底）。
  - 导出对话框新增「队伍配置」（场景/定位/三张角色卡/位置不限），写 `team.json` 的 `details` 并自动拼说明（旧版仍可读），本队已有配置时预填；自动矩阵的「按定位选轴」能认到工坊导出的轴。
  - 导入改为存档语义：旧代码先收进存档再换新代码；编辑区上方新增「存档」下拉（随时切换，当前代码自动收进存档）+ 删除存档（勾选非生效存档）；删队同时清存档生效标记。
  - 弹窗不再超出屏幕（23:22 / 23:41 维护者反馈「文字太长划不下去」「整个配置详情很长根本看不到下面的」）：内容型弹窗（配置详情/导入/队伍信息/导出/删除存档/建队）整个正文放进整页滚动区并按窗口高度限高（≤78%），长配置可滚到底，确定/关闭按钮固定可见；有配置卡时不再重复显示说明文本框。
  - 工坊弹窗加「定位」「场景」筛选下拉（第二行）；队伍工坊左侧队伍列表加搜索框（队名/角色/定位/场景），有定位的队伍名后显示「· 轮椅」等。
  - **rev4 队伍列表跟上上游 v4.0.18**：每行显示代码状态圆点 + 三个角色头像（主C大一号、主C名加粗），按主C分组（同主C挨着、换主C画分隔线）；
    搜索支持空格分词，中英文角色名与定位/场景（「轮椅」「矩阵」等）都可搜；工坊列表队伍列带头像、悬停显示配置卡片。
  - 单测新增 `test_workshop_coco_ww418.py` 11 项，工坊 32 项；插件 `ok_coco_battle` 新增 `test_upstream_v4_0_18_ui.py` 6 项，插件 173 项。
- 继续对齐上游 coco-ww v4.0.18（rev3/rev5）：自动打本页补上深塔/海墟读怪缓存进配队选项、海墟金色信物全名、轴格子右侧小字、问题提示图标、配队表按内容定高、后台自动同步工坊索引；
  工坊界面照上游重做——工坊弹窗 8 列（队伍/场景/定位/描述/作者/版本/修改时间/操作）+「只看当前队伍」/场景（含未标注）筛选、导出队伍卡片式（角色头像/号位/命座/武器/共效下拉 + 场景/定位按钮 + 说明与预览）、
  顶部存档下拉 +「拉取同队」、列表圆点区分自定义代码；工坊 32 项测试、插件 174 项测试。
- 继续对齐上游 coco-ww v4.0.18（rev6）：**自动打本开跑切前台**（镜像上游新版 `WWOneTimeTask`：深塔/矩阵/海墟开跑把游戏窗口切前台，已在最前不动、Windows 不让切日志提示，刷 4C 不切）；注册隐藏兼容壳 `FStartCombatTask`（旧队伍/工坊代码按类名读「按 F 开始战斗」设置，此前没注册退化成默认）；工坊补上游 51 张角色特性参考图（`working/assets/images/`，3.6MB）+ 头像兜底 `_get_char_head_image`；插件 172 文件、184 项测试，工坊 33 项测试。
- **软件内自动更新交互重做（2027-01-02 维护者认可方案）**：点「更新」并确认后主程序退出，弹出独立的「OKWW-GB 更新」窗口全程显示进度（准备 → 下载百分比/速度/来源 → 校验 → 替换文件 n/m → 启动），完成后用官方 `OKWW-GB 启动.cmd` 自动重新打开（保留 seed 轮换/影子对账，并把 `PYAPPIFY_RESTART_*` 传给新进程显示更新成功说明）；下载中可取消，失败自动回滚旧版本并留在窗口，可重试/查看日志目录/启动当前版本；应用/校验阶段禁止关闭窗口。
  - 新增 `working/stealthfw/updater_core.py`、`updater_gui.py`（Tk，标准库；状态/事件写 `.update/updater-*.json/jsonl`，`.update/lib/pyappify` 快照隔离，更新替换 `python/` 时不依赖 PySide6 或主程序代码）；`stealthfw` 23→25 个 py。
  - `pyappify/package_apply.py` 增加可选 progress 回调 / job `progress_file`（stopping/apply done·total/verify/rollback/failed/done 结果、rolled_back、`no_close_delay`）；`package_range.py` 的 ranged 下载增加 `progress(fetched,total)`（有总量后显示确定百分比）；`adapters.patch_update_flow` 接管 `UpdateCard.update_to_selected_version`（确认框 → `updater_core.prepare_update` → 退出；`updater_running` 防重复窗口）；`shadow._launcher_env` 保留 `PYAPPIFY_RESTART_DIR/APP_VERSION/STARTING/UPDATE_NOTE`；根 `OKWW-GB一键更新.cmd` 接同一窗口（`OKWW_GB_UPDATER_CONSOLE=1` 退回旧控制台）。
  - 测试：新增 `tools/tests/e2e_updater_window.py`（解压 share 包改旧版→本地 HTTP→真实 `prepare_update`/`--headless` 更新窗口→launcher 替身记录环境；覆盖正常、更新源不可达失败、急修 `--emergency` 三场景；断言进度事件阶段/overall 单调、文件/清单/app.json/用户数据、更新日志与临时包清理）；`test_stealthfw.py` 29→32 项（launcher 环境保留、启动器环境变量传递、请求/单实例锁），宿主 65→68；原四套 E2E 回归通过。
  - 口径说明：`OKWW-GB_v<版本>_update.zip` 是给更新器的**完整更新包**（不是增量包）；更新索引 `deltas: []` 表示没有预生成增量包；软件内“增量”是 `package_range` 用 HTTP Range 从 `_update.zip` 只取变化文件，服务器不支持 Range 或变化过多才回退下载整包。
- **关于页「相关项目」补两插件跟随的上游**（2027-01-02 rev8）：在 `ok_coco_battle` 之后新增 `coco-ww（上游）`（https://github.com/wk321425/coco-ww）与 `coco-ww-char-code（上游）`（https://github.com/wk321425/coco-ww-char-code）两条地址；`test_about_links.py` 预期列表同步（10 项，3 项测试）。
- 版本号 `v4.0.5.00`：`working/config.py`、`app.json`、`host_patches/files/config.py` + `manifest.json`、E2E 默认包名同步；NOTICE / README / PACKAGE / vs-upstream / release-notes/v4.0.5.00.md 同步。
- **审核通过（2027-01-02 02:54）**：维护者审核通过本轮；`ok_coco_battle` v3.0.7 与 `ok-team-workshop-GB` v1.4.0 已发 GitHub Release（tag `v3.0.7`→`dbfb122`、`v1.4.0`→`225c5be`）；OKWW-GB v4.0.5.00 按攒版政策只推源码 GitHub master，不 tag / 不发 Release / 不动镜像。

## v4.0.3.00 — 2026-12-30

**同步官方 ok-ww v4.0.3（自动主线任务 / 4C 首领头像选择 / 云游戏鼠标锁定与出错重启 / 手动标准融合）+ 内置 ok_coco_battle v3.0.6**

- 同步官方 ok-ww **v4.0.3**（`upgrade_from_zip.py --apply`：新增 71 / 变更 55 / 删除 411=仅未跟踪 `__pycache__`；提交 `46ca965`）：
  - **上游新功能（全部采纳）**：① 自动主线任务 `MainQuestTask`（`quest_*` 15 个模块 + `guide_targets.py` / `GuideTargetPicker.py` / `TargetEditor.py`；卡住时提示并交出控制权、脱困自动接管；`onetime_tasks` 在 DailyTask 之后新增）；② 简中客户端 4C 首领**头像图鉴选择**（`boss_picker.py` + `assets/templates/boss_picker_*` 42 张模板；重启保留、可从截图补录新 Boss；`Boss` 战斗配置随目标自动切换）；③ 简中客户端可按图标/名称**多选聚落、单选无音区**（`guide_targets.py`）；④ 云游戏**锁定鼠标模式** `Mouse Lock Mode`（默认 Fake Lock = 旧行为）；⑤ 云鸣潮刷 4C 传送时**出错可重启浏览器续刷**（`cloud_restart.py` + `Cloud Error Restarts`，默认 0 关闭）；⑥ 手动**标准融合**连续确认（`standard_fusion.py` / `MergeEchoTask`）；⑦ 选中声骸主属性后超时修复、批量强化不再清空共享截图目录、F2 周本/无音区定位与周常/ cultivation 读数修复、子会话已连接时重试失败修复等。
  - **6 条宿主补丁人工三方合并**（其余 13 条 `upgrade_from_zip` 自动重打；manifest 仍 19 条 = 18 上游文件 + GalGameTask 保留）：
    - `config.py`：并入上游 `Mouse Lock Mode` 默认/类型/说明与 `onetime_tasks` 新增 `MainQuestTask`；保留 GB Moonlight 串流组 / 浏览器串流配置页 / `global_configs` / `windows` 三分支 / 云游戏中文昵称 / About links / `GalGameTask` 保留 / `plugin=True`；
    - `ok/core/start_controller.py`：并入上游 `_start_child_session` 的 `AGENT_TIMEOUT_SECONDS` 修复；保留 GB `_may_launch_game` 自动启动游戏门禁；
    - `i18n/zh_CN/LC_MESSAGES/ok.po`·`ok.mo`：并入上游新增 100+ 条与 5 条文案修订，保留 GB 15 条（游戏未运行提示 / BossBook 文案 / 角色名等）；自写 GNU mo 编译器重建 **742 条**、gettext 回读校验 PASS；
    - `src/task/DailyTask.py`：并入上游 `post_init`（`guide.install_target_editor`）与 `game_lang` 判断（CultivationTask 按游戏语言而非界面语言）；保留 GB `farm_echo_task()` / `run_farm_echo_task()`（coco 战斗提供者接管后按类名兜底）；
    - `src/task/FarmEchoTask.py`（**冲突权衡**）：GB 自 v3.8.37.04 起是「按 Boss 名字下拉选（`BossBook`/`BookSelect`，修『限时提前开放』动态置顶导致按序号选错）+ 限时提前开放提示确认/直达副本 + 重新挑战点击复核重试」；上游 v4.0.3 重写了同一文件（4C 首领**头像图鉴**选择——按头像+标题模板逐行匹配、不受列表顺序影响、可补录新 Boss；`_wait_book_destination` 处理 `DIRECT_REALM/DIRECT_WORLD`；Fenrico 拾取；云重启；`_boss_profile` 自动切战斗配置）。**合并决策**：① 战歌重奏 / 讨伐强敌采纳**上游头像图鉴**为主选择方式（模板匹配比按序号稳、跟上游一致、少维护分叉），GB 旧配置 `Weekly Boss Name` / `Boss Challenge Name` 在 `post_init` **自动迁移**为头像图鉴编号（规范化名字对应，老用户选择不丢，键隐藏保留）；② **特异梦魇保留 GB 按名字选**（上游图鉴只覆盖战歌/讨伐，梦魇祓除无图鉴；`Special Nightmare Name` 下拉 + `click_book_target_by_name`，旧序号仍自动换算，外文客户端按序号兜底）；③ 保留 GB「重新挑战」点击复核重试（上游 v4.0.3 未含）；④ GB 旧「限时提前开放提示 / 直达副本」由上游 `_early_travel_confirm` + `_wait_book_destination` 取代（不再重复实现）；⑤ `Which Special Nightmare to Teleport` 等旧键隐藏保留（迁移/外文兜底用）。
  - **内置 `ok_coco_battle` 升 v3.0.6**（coco-ww v4.0.15：自动矩阵 S3 适配、深塔/矩阵/海墟 16:9 校验与挑战场地防误点「重新挑战」、刷 4C 世界流程首领副本内重开；上游「悬浮大地图」42 文件不镜像——维护者明确不合并；`assets/char_heads/circles/Baizhi.png` 入宿主头像，74→75 张；插件 8 模块 154 项）。
  - 文件口径：上游原文件改动 **18 个**（manifest 19 条 = 18 + GalGameTask 保留）；自有跟踪 **329 个**（自有新增/替换 254 + 头像 75）；上游文件缺失 0；`stealth/restore/` 14 文件按官方 v4.0.3 zip 原版 LF 归一重建。
- 版本号 `v4.0.3.00`：`working/config.py`、`app.json`、`host_patches/files/config.py` + `manifest.json`（6 条 base/patched sha 重算）、E2E 默认包名同步；NOTICE / README / PACKAGE / vs-upstream / release-notes/v4.0.3.00.md 同步。

## v4.0.2.03 — 2026-12-28

**刷 4C 声骸拾取：战斗中顺手拾取 + 按 F 后短等待（内置 ok_coco_battle v3.0.5）**

- 内置 `ok_coco_battle` 升 **v3.0.5**（167 文件不变；改动在桥接层 `coco_src/combat_tasks.py` 的 `FarmEchoTask`，不动 `src_mirror`）：
  - 背景：刷副本 4C 声骸（梦魇·赫卡忒 / 梦魇·凯尔匹）击败 BOSS 后约 3.5–7 秒自动刷新下一个 BOSS（3.8「连续挑战模式」重新挑战直接刷怪不读条），击杀后再走位找声骸的窗口很短（日志 11 轮里 4 轮 `walk_find_echo None`）；按 F 后还固定 `after_sleep=1` + 领奖弹窗轮询 1.5 秒（声骸吸收无领奖窗必等满）。
  - 修复（参考 WWA「边打边捡」思路 + 保留原版走路顺序）：① 战斗中顺手拾取——覆写 `on_combat_check()`，战斗检查时每 0.5 秒看一次屏幕有没有「吸收 / Absorb」F 文字提示（只认文字提示，不盲按 F），有才按 F 吸走并计数（日志 `farm echo picked during combat`），没捡的声骸留在原地、下一场战斗靠近了自然吸走，不跟刷新窗口硬抢；② `pick_f` / `pick_echo` 按 F 后 `after_sleep=0.2`、领奖弹窗只确认 `0.4s`（真弹出仍按原逻辑 ESC 关闭），单次按 F 后空等由约 2.5 秒压到 0.6 秒；③ 不覆写 `walk_find_echo`，保持镜像原版「先退 1 秒→再进 3 秒」，方向覆盖不退化。
  - 测试：`tests/test_combat_tasks.py` `EchoPickupSpeedTest` 13 项 → 37 项；插件 7 模块 135→**148 项全过**。
- 版本号 `v4.0.2.03`：`working/config.py`、`app.json`、`host_patches/files/config.py` + `manifest.json` `patched_sha1`（`1c755d68…`→`60d8f1d1…`）、E2E 默认包名同步；NOTICE/README/PACKAGE/vs-upstream/release-notes/v4.0.2.03.md 同步。
- 其余内容与 v4.0.2.02 相同（cube v1.2.5、云游戏文案修正、NOTICE 修正版、官方 ok-ww v4.0.2）。

## v4.0.2.02 — 2026-12-28

**内置「命运博弈」升 v1.2.5（含 v1.2.4 速度/识别增强）**

- 内置 `ok-cube-duel` 升 **v1.2.5**（上游 Ryshcyn，累计 v1.2.4 + v1.2.5；Release tag `v1.2.5` / commit `2d07ba2`，v1.2.4 tag / commit `dd27f98`）：
  - **v1.2.5 选骰高亮识别与策略修复**（感谢上游 #1 的现场分析与补丁）：① 点数菱形红框检测新增菱形掩码 `_badge_red_ratio`（过滤暖色木纹桌面 56×56 方形四角红色误报），修复未选中的中间灰框骰子被误判「已选红框」导致的漏点/反复补点卡死；② 绿色选中光圈采样窗收窄并下移至 `[0.504, 0.516]`，避开未选中的绿色 3D 骰子底边（约 0.502）被误判为已选中光圈，修复 1440p/1080p 多颗绿色骰子漏选卡住 0 分超时；③ 星痕方块（80893014）红框回退重算——含星痕 1 点的计划组合在实机亮红框时（误认或本回合万能次数已用完）自动按普通 1 点重新求解，避免死循环；`_is_iridescent_die` 排除列表同步排除星痕 ID。
  - **v1.2.4 速度优化**：区分云·鸣潮与 PC PostMessage 点击节奏（云·鸣潮首点恢复 20ms 按压 + 0.14s 间隔；PC PostMessage 保留 45ms 首点与 65ms 补点按压，`vision/actuator.py` `is_post_message`）；多骰连续点选去掉逐颗冗余 `refresh_frame()`，全部点完统一刷新 1 帧；选骰闭环校验新增 `include_dice_id=False` 跳过 3D 骰子神经网络与减益检测、首次校验命中后跳过重复的第二遍全盘扫描、结算倍率角标按回合/连击缓存避免每帧重复 OCR。
  - **v1.2.4 识别增强与诊断**：新增 `[场上识别]` 日志与右侧「信息」面板「本局骰子池」「场上识别」两栏（按盘面去重记录匹配模式、每颗骰子种类/高亮(√)/减益、双方 HP、回合分与结算倍率）；修复变彩方块 1 点朝上误认成橙红方块（`_is_iridescent_die` 红+青蓝双色云纹检测，21 张实机图零误报）；清洗特殊效果前缀 OCR 杂字（如 `44衡平·IV`→`衡平·IV`，`engine/weather_parser.py`）；补齐卡死报错日志与自动存图（连续 3 次「选骰安全拦截」/选骰无效或停留在 `animation_wait` 超 25 秒时 `log_error` 并保存 `logs/ok_cube_duel/diag_*.png`）。
  - 适配复做：删 `plugin_updater.py` 与 `install_updater_ui`、保留 MIT `LICENSE`、README 适配说明更新到 v1.2.5（内置 42 文件与工作区本地仓 `ok-cube-duel` 逐文件一致，基线 `8fa6b27` + 适配 `49b8882`）；默认关不变。
- 版本号 `v4.0.2.02`：`working/config.py`、`app.json`、`host_patches/files/config.py` + `manifest.json` `patched_sha1`（`e8baa43a…`→`1c755d68…`）、E2E 默认包名同步。
- 其余内容与 v4.0.2.01 相同（云游戏入口文案「云游戏(Win10/11 可用，需安装Chrome或Edge)」、包内 NOTICE 修正版、官方 ok-ww v4.0.2 同步、ok_coco_battle v3.0.4）。

## v4.0.2.01 — 2026-12-27

**修正：云游戏入口文案去掉「需要 Win11」；内置「命运博弈」升 v1.2.3；包内第三方声明更新**

- 云游戏设备名称由「云游戏(需要Win11并安装Chrome或Edge)」改为「云游戏(Win10/11 可用，需安装Chrome或Edge)」：浏览器云游戏通过本机 Chrome / Edge 运行、默认 WebRTC 抓帧（不依赖 WGC），Windows 10 与 Windows 11 均可使用；上游旧文案为遗留表述。改动在 `config.py` 的 `browser.nick`（宿主补丁副本 `tools/host_patches/files/config.py` 同步，`patched_sha1` `e080fc01…` → `e8baa43a…`）。
- 内置 `ok-cube-duel` 升 **v1.2.3**（上游 Ryshcyn，Release tag `v1.2.3` / commit `609c2b8`；PC 端 WGC + PostMessage 兼容性与选骰稳定性修复）：① `DICE_ROW_Y` 从上沿 0.45 校准到 3D 骰子几何中心 **0.462**，选骰按压时长由默认 20ms 提升至 **50ms**（补点重试 **65ms**），并在两次补点重试时于骰子内部微调纵坐标（**0.470→0.452**），降低 PC 端后台 PostMessage 偶发漏点概率；② 残局（<6 颗骰子）回合得分不再被误清零（仅整盘 ≥6 颗骰子的首掷才触发 `turn_score` 去重清零，`_joined_mid_turn` 兼容 `ANIMATION_WAIT`，防动画帧接管/中途重入误判）；③ 新点击已使本回合得分正常上涨且无红框无效态时，不再被正在淡出的旧「当前未选中任何得分组合」提示误拦（`score_rose_cleanly`）；④ 空选（0 颗选中）同样拦截盲目「结算」，`[选骰安全拦截]` 日志直接输出实测分与目标分。适配复做：删 `plugin_updater.py` 与 `install_updater_ui`、保留 MIT `LICENSE`、README 适配说明更新（内置 42 文件与工作区本地仓 `ok-cube-duel` 逐文件一致，基线 `a764ac3` + 适配 `0fe8f9b`）。
- 包内 `NOTICE.md` 更新为 2026-12-27 修正版（官方 v4.0.2 基线、内置 ok_coco_battle v3.0.4 / ok-cube-duel v1.2.3 / 云鸣潮视角锁 v1.0.0；v4.0.2.00 包内仍是旧版文本）。
- 版本号 `v4.0.2.01`：`working/config.py`、`app.json`、`host_patches/files/config.py`、E2E 默认包名同步。
- 其余内容与 v4.0.2.00 相同（官方 ok-ww v4.0.2 同步、ok_coco_battle v3.0.4；内置 ok_cube_duel 已由 v1.2.2 升到 v1.2.3）。

## v4.0.2.00 — 2026-12-27

**同步官方 ok-ww v4.0.2；内置「命运博弈」升 v1.2.2；内置 ok_coco_battle v3.0.4 复核同步**

- 同步官方 ok-ww **v4.0.2**（新增 0 / 变更 36；`upgrade_from_zip.py --apply`），官方更新：
  - 每日任务：两份及以上七日签到礼物待领取时逐份领取（#1974）；关闭先约电台领奖结算弹窗，不再把已领取奖励误报为跳过（#1972）；自动登录后继续检查月卡一分钟（#1936）；
  - 副本/材料：2560×1440 副本奖励图标识别更可靠，走不到奖励处会退出副本并限定次数内重试（#1938/#1668）；刷共鸣者材料简繁同名词不再误停（#1937）；剧情未到/区域提前开放提示自动确认（#1976）；声骸名分两行或长列表靠后也能找到（#1975）；
  - 战斗：低于 1080p 协奏满环识别不清修复，辅助角色正常触发延奏离场（#1971）；
  - 界面/组件：多账号配置弹窗文字挤压修复（#1979）；英文端声骸箱子识别「Valuables」背包标签（#1922）；ok-script 3.0.35（旧 VC++ 运行库启动闪退 #1948、显示缩放下子会话截图裁剪、代理系统账户子会话连不上、页面撑出主窗口）。
- 宿主补丁三方合并（19 条）：`config.py`（官方仅版本行，GB 段全保留，发行态 version `v4.0.2.00`，patched_sha1 `e080fc01…`）；`src/task/BaseCombatTask.py`（官方协奏环低分辨率缩放 `CON_REFERENCE_HEIGHT=63` + GB `switch_healer_enabled` 按类名兜底合并，`a4e77c25…`）；`src/task/DailyTask.py`（官方签到/电台/月卡 + GB `farm_echo_task`/`run_farm_echo_task` COCO 接管兜底合并，`2e521ea2…`）；其余 16 条自动重打并校验副本/哈希一致。
- `stealth/restore/` 14 文件按官方 v4.0.2 zip 原版 LF 归一重建（旧档停在 v3.8.37，逐文件比对零差异）。
- 内置 `ok-cube-duel` 升 **v1.2.2**（上游 Ryshcyn）：选骰闭环高亮校验修复假阴性死循环与得分重复累加、单槽收藏品开局不再重复点击 3 次、结算百分比减益场地真实斩杀结算修正；适配复做：删 `plugin_updater.py` 与 `install_updater_ui`、补 MIT `LICENSE`、README 适配说明（内置 42 文件与工作区本地仓 `ok-cube-duel` 逐文件一致，提交基线 `3014367` + 适配 `1362cbe`）。
- `ok_coco_battle` 复核：仍 **v3.0.4**（与 coco-ww v4.0.11 镜像一致：152/142，clean 107 / adapted 21 / 已知不镜像 24 / new 0 / mirror-only 0），本轮无需升版。
- 版本号：官方新基线 → 修订位归零 **v4.0.2.00**（`working/config.py` / `app.json` / `host_patches/files/config.py` / E2E 默认 zip 同步）。
- 清理（维护者 12-27 审核确认）：`归档/OKWW-GB_v4.0.1.13_本地旧构建/` 与 `ok_coco_battle/dist/ok_coco_battle-3.0.0.zip(+sha)` 已送回收站。
- 验证：单测 210（宿主 54 + 插件 135 + 工坊 21）全过；四套 E2E 全 PASS；`check_release_ready` 40/40；`compileall` / `check_runtime_deps` / `sync_framework --check` 通过。

## v4.0.1.16 — 2026-12-26

**「跑轴记录」默认关闭；修复工坊队伍代码打完还在攻击 / 打一半停手再打；悬浮按键框后台显示（内置 ok_coco_battle v3.0.4）**

- 内置 `ok_coco_battle` 升 **v3.0.4**（内置 167 文件与插件仓一致）：随上游 coco-ww v4.0.11 同步——悬浮按键框在游戏后台时也显示（排在盖住游戏的窗口下面，只比游戏高一层；最小化/其他虚拟桌面时不显示），跑轴复盘选项栏间距跟进；上游新增的「抽卡记录」页不属本插件范围，不镜像。
- **默认行为（发行包口径：这类开关默认一律关闭）**：随包「跑轴记录」触发任务改为**默认关闭**
  （上游默认开启；需要时在任务页手动开启，功能与记录目录不变）；另两个默认关开关
  （命运博弈自动对局、云鸣潮视角锁）保持默认关闭。
- **修复工坊队伍代码「打完之后还在攻击」「打的过程中有时停下来不打、等一会才打」**（群友反馈，
  定位在 ok_coco_battle 框架兜底，不改各队轴代码）：
  - 原因：工坊下载的队伍代码多数（81 套里 80 套）没有自己的「打完收手」检查，整段设
    `skip_combat_check=True` 让框架不再判脱战 → 怪清完、换波间隙仍继续按；深塔/矩阵/海墟里换波或
    计时读取抖动又会触发「脱战 → 强制继续战斗 → 重新锁怪开打」，表现成交替停手再打。
  - 修：`CombatCheck` / `BaseCombatTask` / `BaseChar` / `TowerTask` / `WastesTask` 加「场上没怪」兜底——
    宏运行或打本计时期间每 0.5 秒只读当前画面（血条 / 首领标识 / 锁定框；不抢帧、不按键），
    都不在且队伍 HUD 仍在时，连续 5 秒判「场上没怪」自动收手（日志「场上 X.Xs 看不到怪…宏收手」），
    不再空挥；深塔/矩阵/海墟保持战斗循环等下一波或结算页，下一波怪出现自动恢复
    （日志「场上又看到怪了, 宏恢复」）；大世界自动战斗 / 刷 4C 直接按脱战结束本轮；
    大招演出期间与读屏异常不误触发。
  - 新增插件单测 `tests/test_macro_enemy_guard.py` 24 项，另 `test_keybar.py` 跟进上游新增窗口层级 3 项 → 插件单测 108 → **135 项**（7 模块全过）。
- 其余功能、任务入口与原有配置同 v4.0.1.15。

## v4.0.1.15 — 2026-12-26

**新增两个内置插件：命运博弈自动对局（ok-cube-duel v1.2.1）、云鸣潮视角锁（ok-cloud-pointer-lock v1.0.0）**

- 内置 `working/ok_import/ok_cube_duel/`（上游 Ryshcyn/ok-cube-duel v1.2.1，MIT，42 文件）：
  「方块对决·命运博弈」自动对局托管 TriggerTask，任务默认关闭，在任务页自行开启。
- 内置 `working/ok_import/ok_cloud_pointer_lock/`（上游 Ryshcyn/ok-cloud-pointer-lock v1.0.0，MIT，4 文件）：
  云鸣潮「真实鼠标锁 / 假指针锁定」实时切换，**默认关闭**（上游默认开启）；关闭状态下注入的可逆桥接脚本
  初始即 `fake` 模式，与原版假指针锁定行为一致。
- 两个插件均已移除自更新（`plugin_updater.py` 与插件页「更新插件」按钮），不自行从 GitHub 下载并覆盖内置
  目录，更新一律随 OKWW-GB 整包下发；上游发行 zip 未附许可证，按上游仓库补入 MIT `LICENSE`。
- 关于页「相关项目」新增两个上游地址（`ok-cube-duel（上游）`、`ok-cloud-pointer-lock（上游）`）。
- 隔离宿主 E2E 新增断言：四个插件全部加载、新插件任务默认关闭、无自更新按钮与 `plugin_updater` 模块。
- 其余功能、任务入口与原有配置不变。

## v4.0.1.14 — 2026-12-26

**修复刷 4C 声骸「重新挑战」点击被吞后任务直接停止（内置 ok_coco_battle v3.0.2）**

- **问题（群友反馈，v4.0.1.10 实测）**：刷 4C 挂机 4 小时 12 分、477 场 / 258 声骸后任务面板报
  「重新挑战加载超时，已停止。」，游戏画面停在「提示 / 确认离开（重新挑战｜确认）」弹窗。日志实证：
  出事前 439 次「重新挑战」点击坐标全部是 OCR 按钮中心 (1288/1289, 1356)；03:51:40 那一次 OCR 框
  偏到 (1289, 1372)（按钮实测范围 941–1636 × 1304–1408，仍在按钮内，应为弹窗进场动画中的帧），
  点击没有生效；旧逻辑点完只做一次 `wait_in_team_and_world(120)` 盲等，不复核也不重试，120 秒后
  抛 `RealmRestartError` 把整夜任务停掉；
- **COCO 引擎刷 4C（v4.0.1.13+ 默认，内置 `ok_coco_battle` 升 v3.0.2）**：桥接层
  `coco_src/combat_tasks.py` 的 `FarmEchoTask.wait_click_feature` 拦截这次点「重新挑战」
  （`claim_cancel_button_hcenter_vcenter` + `relative_x=2`）：点后宽限 3 秒复核弹窗是否仍在，
  仍在（点击没生效）就重新 `find_one` 取按钮框再点，最多共 3 次；弹窗消失（加载开始）或回到队伍/大世界
  即交回镜像流程；不改 `src_mirror`（镜像只跟上游）；
- **宿主原生刷 4C（插件停用或旧版本）**：`src/task/FarmEchoTask.py` 的 `restart_in_realm` 同样加复核重试
  （`rechallenge_click_result`：loaded / dialog / 加载中，≤3 次、总 120 秒封顶）；另在 ESC 后
  `settle_time=0.5` 等弹窗按钮框稳定再点，避免点到进场动画里的半帧；弹窗一直不消失报
  「未能确认『重新挑战』按钮，已停止。」（`Could not verify the Rechallenge button. Stopped.`），
  加载一直不完成才报「重新挑战加载超时，已停止。」；登记 host_patches（`FarmEchoTask.py` patched_sha1 重算）；
- 新增宿主单测 `tools/tests/test_farm_echo_restart.py` 6 项（正常 / 首次点击被吞后重点且换新框 /
  连续被吞最多 3 次 / 加载超时 / 世界界面 / 弹窗已开无 ESC）；插件 `tests/test_combat_tasks.py` 19 → 24 项
  （点击生效不重点 / 被吞重点且取新框 / 最多共 3 次 / 加载中不重点 / 只在重新挑战点击时触发）；
- 内置 `ok_coco_battle` **v3.0.2**、`ok-team-workshop-GB` **v1.3.1** 随包内置；
- **跑轴复盘「⋯」菜单新增「删除本局…」（内置 `ok_coco_battle` v3.0.2 增补）**：把当前选中的这一局
  （`.jsonl` + 整局画面 `.media/.media.idx` + 游戏日志 `.game.json`，有录屏对时连 `.video.json`）移到
  **回收站**；带确认、只删这一局、正在记录中的局不让删；导入的反馈包删掉最后一局时整个包一起回收；
  新测插件 `tests/test_run_cleanup.py` 8 项；不改 `src_mirror`；
- **修复首页关「悬浮按键框」后设置页「游戏」仍显示开着（要到重启才变，群友/维护者实机反馈）**：两处读写同一个
  Basic Options 键、游戏内也确实关了，但宿主设置页控件只在建页时读一次 config（`Config.__setitem__` 不通知控件）→
  页面显示旧值。修在内置 `ok_coco_battle` v3.0.2 增补：`coco_src/keybar_settings.py` 在首页 toggle / 位置按钮写完后，
  找到已建好的设置页里「悬浮按键框」「按键框位置」对应控件 `update_value()` 并补发 `value_changed`（子项显隐同步刷新），
  设置页尚未建过则跳过；新测插件 `tests/test_keybar_settings_sync.py` 5 项；不改 `src_mirror`；
- **工坊「队伍创意工坊」弹窗宽度修复（工坊 v1.3.1，群友反馈界面太窄）**：宿主 `Dialog._fit()` 在 `open()` 时按
  `self._width` 重设面板宽度，`WorkshopDialog` 原先只 `panel.setFixedWidth(1100)` 会被重置回默认 440
  （截图里只剩 队伍/描述/作者 三列 + 横向滚动条）。改为 `TranslatedDialog(parent, width=...)` 把宽度交给
  `Dialog.__init__`：工坊弹窗 1100 宽六列（队伍/描述/作者/版本/修改时间/操作，对齐 OK-WW 版），导出 520 /
  导入 560 / 队伍信息 560 / 配置详情 560 同法修正，三按钮确认框改设 `box._width`；新增
  `tests/test_workshop_dialog_width.py` 3 项；
- **关于页口径（本批需求）**：`config.py` `links` 改为本项目——`github` → `https://github.com/Moore-king/OKWW-GB`、
  去掉 `discord`、加 `qq_group` → `https://qm.qq.com/q/k7bwyq5zpe`（按钮「QQ群」；`faq` 不变）；新增宿主补丁
  `ok/ui/qt/about/AboutTab.py`（host_patches 第 15 条）：「相关项目」只保留 `ok-script`、
  `ok-script 应用模板` 与鸣潮相关项目 `ok-ww（原版）`(ok-oldking/ok-wuthering-waves)、`ok_coco_battle`、
  `ok-team-workshop-GB`、`okwwgb-plugin-guide`，移除其它游戏；
- 插件 `ok_coco_battle` README 补上游原版链接 `https://github.com/wk321425/coco-ww`；
- **修复自动拾取开启后被自动关掉（群友 16:05 日志包，v4.0.1.14 实测）**：任务页连弹
  `AttributeError: 'NoneType' object has no attribute 'check_abyss_start'`、自动拾取开关被关。根因：v4.0.1.13 起
  自动战斗由 ok_coco_battle 的 coco 任务接管（战斗提供者把宿主原生 `AutoCombatTask` 原地换成
  `coco_src.combat_tasks.AutoCombatTask`，类对象不同），`src/task/AutoPickTask.py` 的
  `get_task_by_class(AutoCombatTask)` 返回 None 后直接调 `combat.check_abyss_start(...)`，触发器抛异常被
  `TaskExecutor` `task.disable()`。修：`AutoPickTask.combat_task()` 按类找不到时用
  `executor.get_task_by_class_name('AutoCombatTask')` 兜底，`_check_abyss_start(combat, has_f)` 在 None 时返回
  False（不再抛）；`src/task/BaseCombatTask.py` `switch_healer_enabled` 同一处按类查 `AutoCombatTask` 也加类名兜底
  （否则宿主任务读不到「Switch to Healer before and after Combat」）；两文件新登记 host_patches（第 16/17 条）；新增 `tools/tests/test_autopick_combat_lookup.py` 5 项；
- **修复悬浮按键框等插件设置在重启后被重置（维护者反馈两处开关不一致）**：插件把「悬浮按键框/按键框位置」加进
  宿主 Basic Options，但宿主启动先建 Config（default 只有宿主键），`verify_config` 把不在 default 里的插件键
  删掉并覆盖文件，插件加载后又按默认值（关/上方）注册回去 → 每次重启被重置。修：`ok/util/GlobalConfig.py`
  `register_basic_options` 建 Config 前 `_keep_saved_plugin_basic_options()` 把已保存但不在宿主默认里的键按保存值
  并进默认（先标 hidden 占位，插件 `add_settings` 加载后覆盖成正式分组/说明/下拉）；隔离宿主探针实测首页卡片与
  设置页读同一个 Basic Options 对象、互相同步（改值 2 秒内卡片刷新、点卡片写盘）；新增
  `tools/tests/test_basic_options_persist.py` 4 项；
- **修复每日任务附加「传送并刷 4C 声骸」在 coco 接管后报错**：`src/task/DailyTask.py` 的
  `get_task_by_class(宿主 FarmEchoTask)` 在战斗提供者把宿主刷 4C 换成 `coco_src.combat_tasks.FarmEchoTask` 后
  返回 None → `.config.get(...)` / `run_task_by_class` 抛 AttributeError。新增 `farm_echo_task()`（按类找不到时
  `executor.get_task_by_class_name('FarmEchoTask')` 兜底）与 `run_farm_echo_task()`（用解析到的实例运行，`info`
  共享/还原同 `run_task_by_class`），`validate_additional_tasks` 对 None 容错；登记 host_patches 第 18 条
  （manifest 共 **19 条** = 18 上游文件 + GalGameTask 保留）；新增 `tools/tests/test_daily_farm_echo_lookup.py` 6 项；
- **打包口径**：`build_share_zip.py` 对 share 包里默认配置 `configs/Basic Options.json` 只写干净空对象 `{}`（宿主读入时按
  GlobalConfig/插件默认值补齐）——开发机跑过的个人设置（快捷键、悬浮按键框/位置、插件键）不再被随 share 包带出
  （实证：开发机测试后 `按键框位置=下方` 进了包，隔离宿主 E2E 默认值断言失败并抓到）；
- 其余无改动。

## v4.0.1.13 — 2026-12-26

**自动战斗 / 刷 4C 声骸统一改用 COCO 战斗引擎（内置 ok_coco_battle v3.0.1）**

- 宿主新增**战斗提供者扩展点**（`ok/core/plugins.py` `register_combat_provider` / `get_combat_providers`，
  通用契约，不 import 任何插件代码）+ `ok/core/task_manager.py` `_sync_combat_provider()`：
  插件注册 provider 后，宿主原生 `src.task.AutoCombatTask`(trigger) / `src.task.FarmEchoTask`(onetime)
  在执行器列表里**原地换成**插件的 coco 引擎任务（类名同名，`-t 任务名` 与任务页序号不变）；
  插件停用/卸载自动还原原生任务；已登记 host_patches（manifest 15 条，含任务页 `tasks_page.py` 去重分组页签）；
- 内置 `ok_coco_battle` **v3.0.1**：`coco_src/combat_tasks.py` 包装类（配置存独立的
  `CocoAutoCombatTask.json` / `CocoFarmEchoTask.json`，首次从宿主旧配置迁移类型兼容键，旧文件不动）；
  战斗层缺模块明确报错不再静默回退宿主 `src`；`HomeTab` 严格解析 coco 任务不再按类名回退宿主；
- 内置 `ok-team-workshop-GB` **v1.3.0**：工坊保留浏览/导入/编辑/校验/状态切换，队伍代码只由 coco 引擎加载
  （不再向宿主 `BaseCombatTask.load_chars` 注入导入队伍代码）；**导入前 COCO 引擎预检**——
  用 coco 引擎加载器试加载 3 个角色代码（`src`→`coco_src` 改写 + 类名/`BaseChar` 继承校验），
  缺角色/缺模块/语法/类名/继承错当场列出并确认，另用 AST **静态检查宏里 `self.<属性/方法>` 是否在类内或基类存在**
  （旧宏调用已改名/删除基类成员这类 `AttributeError` 不用等实战才暴露；动态属性按已定义、只确认不阻断；
  `ok_coco_battle` 未加载时跳过）；
- **任务页排版整理**：`TasksPage`（host_patches 第 15 条）对插件任务页（`ImportedTaskTab`）不再列 `group_name`
  分组页签——导入任务都带 `group_name == 插件名`，原来在「全部/手动/触发任务」后还会多出一个与页签标题
  重复的「COCO 战斗与打本 3」；且 `_layout_sections` 对插件任务页按内容高度收紧分区（原来手动/触发区都
  拉伸填满整列，只剩 1~2 条任务时下面空一大片；主任务页维持原布局）；刷 4C 设置页**隐藏三个旧序号项**
  （`Which Weekly Boss/Boss Challenge/Special Nightmare to Teleport`，`config_type[key]={'hidden': True}`），
  选 Boss 走名字下拉，键仍保留给旧配置换算/外文客户端兜底；
- **上游同步与宿主契约**：插件新增 `tools/sync_upstream.py`（coco-ww `src`→镜像同步预检：clean/new/adapted/mirror-only）、
  `tests/test_host_contract.py` 5 项、`docs/上游同步与宿主适配.md`（三条更新线 SOP + 契约面 + 发版闸门）；
- **修复：换引擎后刷 4C「限时提前开放」处理丢失**（群友实测：点讨伐强敌「海维夏」直接挑战后界面一直停在
  素材获取首领列表页，`team_start_challenge` 10 秒超时报「传送到首领失败」）。宿主 v4.0.1.11 已修过，
  但 coco 镜像 v2.0.10 没有该逻辑，换引擎会回归；本次在插件桥接层补回：剧情确认提示识别并点确认、
  讨伐强敌确认后直达副本不再点等级页/开启挑战、列表页还开着时不误判地图/队伍特征（不改 `src_mirror`）；
- 测试：插件 `tests/test_combat_tasks.py` 19 项（+2 旧序号项隐藏/保留）+ `test_host_contract.py` 5 项 +
  `test_sync_upstream.py` 5 项 + `test_keybar.py` 61 项 + 工坊 `tests/test_team_precheck.py` 18 项 +
  `test_stealthfw.py` 29 项全过；隔离宿主 E2E 新增 provider 接管/旧配置迁移/名称别名/停用还原/启用再替换/
  任务页无重复分组页签/旧序号项隐藏断言。

## v4.0.1.12 — 2026-12-25

**悬浮按键框设置补进设置页「游戏」+ 内置 ok_coco_battle v2.8.0**

- `ok_coco_battle` v2.8.0（内置副本 163 文件同步）：对齐原版 coco-ww 的 keybar 设置入口——插件加载时由
  `coco_src.register_keybar_basic_settings()` 在宿主已创建的 `Basic Options` 上调用上游 `add_settings`，
  设置页「游戏」分组出现「悬浮按键框」开关（说明「战斗时在游戏画面上显示当前角色这一段按哪些键」）与
  「按键框位置」下拉（上方/下方；`sub_configs` 开关打开才显示），值存宿主 `configs/Basic Options.json`；
  **不改宿主 `config.py` 文件、不静态登记**（插件停用/未加载时不注册）；
- 首页「自动战斗」卡片 toggle / 位置按钮与设置页同源读写 Basic Options；`_PluginKeyBarConfig` 读 Basic Options；
  旧 `configs/HomeTab.json` 的 `Keybar Show`/`Keybar Place` 首次加载一次性迁移（旧键自动丢弃）；
- 测试：`tests/test_keybar.py` 61 项全过（新增注册元数据/幂等保留用户值/无宿主配置安全 3 项）；
  隔离宿主 E2E 改断言 Basic Options 落盘 + 设置项元数据 + 真实 SettingsPage 含两控件；
- 版本 v4.0.1.12：config.py / files 副本 / app.json / E2E 默认包名 / README / NOTICE / PACKAGE / 总账 / release-notes；
  manifest config `patched_sha1` 重算（`1a362af6…`）。

## v4.0.1.11 — 2026-12-25

**刷 4C 声骸：修复「限时提前开放」首领传送卡住 + 设置页旧序号项加兼容说明**

- **「限时提前开放」首领（如战歌重奏「沙多里斯（划定时代之锚）」、讨伐强敌「刻托」）点「直接挑战」后卡住**
  （`src/task/FarmEchoTask.py` + `src/task/BookSelect.py`）：
  - 点「直接挑战」会先弹「提前到达目标位置可能影响剧情体验，是否确认前往？」；原逻辑在默认阈值 0.8 下
    把弹窗/列表页误认成地图或队伍界面（`fast_travel_custom` 0.874、`remove_custom` 0.875、
    `gray_teleport` 0.836、`team_start_challenge` 0.843 均 ≥0.8），随后空等 `wait_in_team_and_world`
    120 秒，异常后 `handle_claim_button` 又把弹窗左「取消」当领奖弹窗按 ESC 重试；
  - 新增 `_early_travel_confirm`：核对左「取消」按钮模板 + OCR 完整提示文案（去空白/标点后比对）
    + 左「取消」右「确认」各一个，点确认前重读一帧再核对，不盲点其它弹窗；
  - 新增 `wait_book_destination`：先判剧情提示→点确认→继续等目标界面；讨伐强敌确认后可能直接加载进副本
    （跳过地图/编队，如刻托），允许等 120 秒并识别 `in_team + in_realm` 返回 `DIRECT_REALM`，直接进入
    战斗/拾取/重开流程；周本确认后仍走原有选级 / 单人挑战 / 编队流程；
  - 列表还开着时用 `boss_proceed` 模板（阈值 0.9）挡住列表页/弹窗误匹配，目标界面特征阈值提到 0.88；
  - `BookSelect._click_hit` 优先调用 `task.wait_book_destination`，`teleport_to_configured_boss`
    识别 `DIRECT_REALM` 直接返回 True；新增日志文案「提前开放提示：已确认前往，正在前往首领」；
- 三个旧版序号配置项（`传送到第几个周常 Boss / Boss 挑战 / 特异梦魇`）下方说明改为：
  「旧版兼容项：仅在未选 Boss 名时生效（旧配置迁移 / 外文客户端用）；中文客户端按上方 Boss 名选择即可，无需修改」；
- 同步 `i18n/zh_CN/LC_MESSAGES/ok.po` 并重编 `ok.mo`（713 条，含此前 po 已有但未编入 mo 的 2 条）；
- `host_patches/manifest.json` 的 FarmEchoTask/ok.po/ok.mo 三条 patched_sha1 重算（config.py 版本行同前）。
- 同步工具加固（仅仓库侧，`tools/` 不进发行包）：`tools/upgrade_from_zip.py` 新增 `OURS_ONLY_SUBPATHS`——
  原有 `PROTECTED_SUBPATHS` 只挡「官方没有就删」，重铺（copytree/copy2）仍会被官方同名文件**静默覆盖**；
  自带文件 `src/task/BossBook.py`、`src/task/BookSelect.py` 现在预览阶段告警、apply 阶段保留本项目版本
  并打印保留清单，待人工比对后再决定是否合并（假根目录 apply 全链路实测 7 项 PASS）。
- 文档口径校正（2026-12-25 晚，重建本地 .11 包时同步进包）：README / 首次使用 / NOTICE / CONTRIBUTING /
  PACKAGE / MAINTENANCE / GIT-LOG 对齐现状——基线 ok-ww v4.0.1、预检 **19 项**（自检 19 项）、
  python 运行时约 712 MB / 压缩包约 318 MB、命名语义（影子路径/宿主名按安装路径固定，seed 只轮换
  窗口标题/互斥体/临时前缀）、不再自动加 Defender 排除项、更新源下拉框实际选项；NOTICE 重写为
  v4.0.1 基线的修改记录（13 上游补丁 + 3 自带文件 + 两插件 v1.2.7 / v2.7.0）；
- 工具侧：`tools/stealth_selfcheck.py` 的 `naming.rotation` 断言按 2026-12-24 命名语义修正
  （安装稳定字段不随 seed 变、seed 字段全变；`--skip-host` 23 项全 PASS）；`tools/check_release_ready.py`
  增「文档口径一致（预检项数/基线版本）」检查（39 → 40 项）。

## v4.0.1.10 — 2026-12-25

**侧栏折叠宽度调整 + 自动打本切页提速 + 工坊三源联动（内置插件 ok_coco_battle v2.7.0）**

- **左侧导航栏折叠宽度 78 → 48**（host_patches 第 6 条 `ok/ui/qt/kit/navigation.py`）：18px 图标左右各留
  15px 完全居中（12-24 先收至 64，12-25 反馈仍宽再收至 48）；折叠档 `NavItem` 左右边距对称
  `ICON_LEFT=5`、间距 0，隐藏折叠档滚动条（滚轮仍可滚动）避免占宽把图标挤偏/裁切；角标叠加图标右上角；
  展开仍 216px，展开档图标 x=15，过渡动画不变；
- **自动打本深塔/矩阵/海墟切换卡顿**（插件 `EndgameTab.py` + `src_mirror/src/endgame/*`）：
  - 方案 LRU 缓存（16 条，键 = 玩法 + 选项 + 角色库 JSON + 目录 id）、同方案对象去重、
    整表重建期间 `setUpdatesEnabled(False)`、`PickCombo` 直接继承 `QComboBox`、
    新增 `LazyCombo`（首次打开弹层才建 `QListView`/主题）；
  - `planner`：`member_profile` 缓存、`_fits/_spend` 与 `best_packing` 的 `bound`/`search`
    三成员内联快速路径；`tower_buffs.floor_gain`/`wastes_tokens.token_gain`/`preference` 缓存；
    `characters.team_modes` 跳过非双形态角色；
  - 离屏实测：切页签 0.72~0.83s → 0.05~0.27s（命中缓存 0.05~0.09s）；矩阵/海墟方案生成
    0.73~0.83s / 0.77s → 0.26s / 0.19s；
- **工坊三源并集与联动**（插件 `char/Workshop.py` 重写 + `axis_catalog.py`/`team_code.py`）：
  - 索引三源并发并集（主源 `wk321425/coco-ww-char-code` + `derek3411888` + `yamadafz`，主源优先），
    实测 97 条（原单源 80 条）；镜像前缀 + 仓库变体 + jsDelivr 并发下载、域名白名单、
    旧域名 `okwwcharcode.ok-script.com` 重写、12h 本地缓存（`cache/char/workshop_net/`）；
  - 「刷新工坊索引」强制刷新并写 `cache/endgame/workshop_codes.json`；「下载要用的轴」改
    `download_workshop_entries(workers=2)` 并发下载、原顺序串行写存档库；
  - 新增 `local_catalog_stamp()`（工坊缓存戳 + custom_teams/custom_team_variants 两层目录摘要），
    `EndgameTab.showEvent` 发现变化静默重读目录并重算；
- **内置插件**：同步 ok_coco_battle v2.7.0（内置 163 文件与插件仓逐文件一致）+ ok-team-workshop-GB v1.2.7
  （工坊导入下载地址兜底修复：旧服务器 `okwwcharcode.ok-script.com` 映射到主源 raw 完整仓库路径，
  同时试 `rawUrl`/`downloadUrl`/主源 `codes/<文件名>`，与自动打本下载策略一致；11 文件逐文件一致）；
- **更新索引说明改公开措辞**：`build_share_zip.changelog_notes` 优先取 `docs/release-notes/<版本>.md`
  （缺失才回退 CHANGELOG），并在 `check_release_ready.py` 新增「更新索引说明无内部词」检查（38 → 39 项）——
  此前更新索引 `notes` 直接截 CHANGELOG 开发向小节（含 `host_patches`/`stealthfw` 等词）随公开索引下发；
- 测试：`test_stealthfw.py` 29 项、`test_keybar.py` 58 项、四套 E2E 全过（见 DEVLOG）。

## v4.0.1.09 — 2026-12-24

**内置插件 ok_coco_battle v2.6.1：宿主交互修复 + 安娜头像补齐 + 改动总账**

- **修复首页自动战斗卡片 / 刷 4C 页签在 OKWW-GB 上不显示**（连带导致 keybar 开关看不到）：
  插件 `HomeTab._task()` 原来只用 `get_task_by_class` 按类对象匹配；宿主任务注册在
  `src.task.AutoCombatTask` / `src.task.FarmEchoTask`，镜像/兜底导入的 `coco_src.task.*`
  类模块名不同匹配失败 → 整张卡片被隐藏；现按类对象取不到时按类名回退（`get_task_by_class_name`
  + 任务列表类名），自动战斗卡片与刷 4C 页签恢复正常，keybar 开关随卡片显示；
- **去掉首页与宿主全局运行栏重复的「启动 F9」与连接状态胶囊**：两者都调同一个
  `run_bar.toggle_executor`（无逻辑冲突，纯重复 UI）；检测到宿主有 `run_bar` 时隐藏首页
  `run_button` / `status_chip`；
- **角色头像补齐**：宿主 `working/assets/char_heads/Anna.png` 缺失（安娜显示灰块），从原版
  coco-ww 同源补入；头像目录现 74 张 png（含 cards/variants 子目录）；
- **改动总账**：插件新增 `docs/适配改动总账.md`（相对原版 coco-ww v2.0.10 的全部适配改动：
  命名空间/角色/战斗/录制/keybar/UI/资源/测试）；本文件 `docs/OKWWGB-vs-upstream.md` 同步
  v4.0.1.04→.09 记录与计数；
- 测试：隔离宿主 E2E 增加断言「AutoCombat/FarmEcho 任务可找到、自动战斗卡片与 keybar 开关可见、
  首页重复启动按钮/状态胶囊已隐藏」；其余全套 E2E + 29 项单测 + 58 项 keybar 测试全过；
  内置插件 157 文件与插件仓 v2.6.1（提交 `d375c5c`）一致。

## v4.0.1.08 — 2026-12-24

**内置插件 ok_coco_battle v2.6.0：悬浮按键框（keybar）移植**

- 移植上游 coco-ww v2.0.10 的 `src/keybar/` 5 个文件到插件镜像 `src_mirror/src/keybar/`
  （导入改写为 `coco_src`；`bar/flow/row/watch/__init__`）：打本/自动战斗/手打时在游戏画面上
  显示当前角色这一段按了哪些键、长按几秒、接下来按什么；窗口点得穿、不抢焦点，只在游戏前台显示；
- 插件首页「自动战斗」卡片底部新增「悬浮按键框」开关（默认关）与「按键框位置：上方/下方」
  按钮（打开后才显示），状态存插件自己的 `configs/HomeTab.json`，不动宿主 `Basic Options`/`config.py`；
- 生命周期：`HomeTab.showEvent` 首次创建 `KeyBar`，插件停用/卸载/应用退出时 `HomeTab.dispose()`
  释放窗口并卸载 watch 钩子；异常只记日志不影响主页；`win_guard` 浮窗白名单已覆盖该窗口
  （Qt `WindowTransparentForInput` + 透明输入样式）；
- 钩子只挂 `coco_src` 引擎（`CombatCheck`/`BaseWWTask`/输入方法/SendInput），宿主自带
  自动战斗/刷 4C 不显示（与 AxisRecorderTask 范围一致），与跑轴记录共存；
- 测试：插件仓移植上游 `tests/test_keybar.py` 58 项全过；隔离宿主 E2E 增加 keybar 断言
  （创建、配置写入/读取、位置切换、停用释放、启用重建）；其余 E2E 全过；内置插件 157 文件与插件仓一致。

## v4.0.1.07 — 2026-12-24

**行为层低风险优化（第一批：等待双侧有界抖动 + 流程停顿 + 输入间隔 + 本地观测）**

- **等待双侧有界抖动**（`stealthfw/rhythm.py` + `adapters.patch_task_wait_jitter`）：
  中档（2~5s）与超长档（≥5s，纯流程间隔）改为 50% 小幅提前 / 50% 重尾延后——
  提前上限 3% / 6%（且不低于原时长 50%），延后沿用 Beta(1.2,4) 分布 30% / 35%；
  **短档（0.5~2s）与微档（0.05~0.5s，战斗内技能间隔/转身缓冲）保持只加不减、绝不提前**；
  新配置 `behavior.task_wait_medium_early`（默认 0.03）、`behavior.task_wait_long_early`（默认 0.06），
  0=关闭提前；`debug_mode` 仍保持精确；
- **非战斗流程偶发停顿**：中/超长档等待有 6% 概率追加 100~700ms 停顿
  （`behavior.pause_prob` / `behavior.pause_ms`）；每 25 次流程等待追加一次 400~1200ms
  长停顿（`behavior.rest_every` / `behavior.rest_ms`）；短/微档（战斗）不受影响；
- **输入同毫秒保护**：`input.min_gap_ms`（默认 1ms）保证相邻输入消息不落在同一毫秒，
  修掉随机延迟抽到极小值时两键同毫秒的统计特征；
- **行为观测**：新增 `stealthfw/behavior_stats.py`，每会话把等待分档、提前/延后次数、
  停顿次数、任务切换顺序、等待间隔/输入间隔（count/mean/median/p95/max）写入
  `logs/behavior_stats.jsonl`（保留最近 200 条；`behavior.stats_enabled=false` 可关），
  只读观测、不参与决策；
- **未做（刻意保守）**：不在关键动作（传送/开战/消耗体力）注入错点；不扰动鼠标移动轨迹
  （拖拽精度优先）；随机化任务子步骤顺序与失败重试退避需按任务改写，留待后续按观测数据决定；
- **验证**：`test_stealthfw.py` 由 21 项增至 29 项全过（长/中档双侧分布上下界、短/微档绝不提前、
  0 配置全关、停顿只落中/超长档、周期长停顿、适配器 debug 精确、统计落盘/同会话去重/上限裁剪、
  输入最小间隔）；`sync_framework --check` 一致。

## v4.0.1.06 — 2026-12-24

**全量回归验证轮 + 注释/文档口径修正（无功能改动）**

- 修正「限时提前开放」机制注释与文档（`BossBook.py`、`BookSelect.py`、`FarmEchoTask.py`、
  插件镜像 `BossBook.py`、CHANGELOG/DEVLOG/改动总账）：该机制会把新/复刻角色材料首领
  从原地区置顶到最前（同一时刻只出现一处），解锁传送点或卡池结束后移回原地区默认顺序；
  代码逻辑不变（同名多行兜底保留）；
- `ok_coco_battle` 插件 v2.5.1（仅注释修正，内置副本同步）；改动总账中的过时计数同步
  （po/mo 710 条、stealthfw 21 个 py、更新清单 7559 条、内置插件 152 文件）；
- 新增端到端测试 `tools/tests/e2e_upgrade_old_release.py`：从归档的 v3.8.37.03 旧包出发，
  走真实旧版更新器分别验证「增量（Range）」「全量兜底」两条路径升级到当前最新版，
  并把升级后目录树与最新 share 包解压树逐文件比对——程序文件全部逐字节一致、旧文件无残留，
  仅用户数据/状态文件（app.json 状态字段、configs、stealth.json、.update 日志）保留原样；
- 修复隔离宿主/停用持久化 E2E 在 offscreen Qt 退出时被环境级 DLL detach 崩溃误报的问题
  （测试探针改用 TerminateProcess 结束进程，保留真实退出码）。

## v4.0.1.05 — 2026-12-24

**P1 中期优化（6-9）+ 插件停用开关重启生效修复**

- **插件停用重启生效**：`TaskManager.load_imported_tasks` 跳过 `plugin_enabled()` 为 False 的插件
  （此前只在插件管理页点停用时卸载，重启后又被加载）；`ok/core/task_manager.py` 登记 host_patches
  （14 条，副本同步）。
- **P1-6 启动进程链收敛**：`OKWW-GB 启动.cmd` 不再单起一次 `python -c import seed_rotator`；
  seed 轮换 + 影子修复/清扫/日志清理合并为一次 Python 准备进程（新增 `stealthfw/launch_prep.py`）；
  `启动.cmd`/`Run-OkWW.cmd` 通过环境变量把入口交给系统外壳（命令行不再出现安装路径/stealth 目录名），
  自检启动也改用 base64 `-c` + 环境变量传参；直接双击/脚本入口与参数保持兼容。
- **P1-7 自检诚实度与新增检查**：输出明确「检查范围：仅用户态可枚举项；内核/驱动/内存/行为层不在
  检查范围」，格式文案改为 user-mode 口径；新增 `shadow_mode`（Lib/app 链接或 copy）、`shadow_count`
  （僵尸影子数/上限 2）、`logs`（数量/体积）、`defender_exclusions`（总数/影子路径数，非管理员标
  unverified）、`process_chain`（父进程链残留安装路径/stealthfw/seed_rotator）、`window_class`（自身
  顶层窗口标题/类名残留）；JSON 增加 `scope.verified/not_verified`。
- **P1-8 插件浮窗白名单**：`win_guard.register_overlay/unregister_overlay` 显式登记 + `WS_EX_TRANSPARENT`
  （Qt WindowTransparentForInput）自动豁免；周期巡检跳过这些窗口，不再误改样式/截屏排除/标题，
  供后续 keybar 等插件浮窗使用。
- **P1-9 停用串流模块懒加载**：`adapters.py` 不再顶层 import `moonlight_stream`/`browser_stream`（约
  2200 行）；启用注释里的补丁时才按需导入，卸载仅在模块已加载时撤销；减少启动 import 成本与静态
  扫描面。
- **验证**：21 项 stealthfw 回归测试（新增 logs/win_guard 白名单/懒加载用例）通过；隔离宿主 E2E
  （含停用插件重启不加载）与本地 HTTP 更新 E2E 通过。

## v4.0.1.04 — 2026-12-24

**运行框架 P0 可靠性与痕迹收敛（第一批 1-5；不改输入行为、不碰内核/驱动）**

- **不再每次启动添加 Defender 排除项**：删除「每次启动把随机影子目录加进 Defender 排除项」逻辑；
  管理员首次启动仅清理一次历史遗留的影子路径排除项并写标记，之后启动不再查询/修改排除列表；
- **影子与日志命名收敛**：影子目录、宿主 exe/加载器、日志基名、窗口类/线程前缀按安装路径稳定
  （不再每启一次换一个 AppData 目录/日志文件），仅窗口标题、互斥体、临时前缀随 seed 轮换；
  启动时清理历史随机命名日志，日志固定名称交给宿主自带的 7 天轮转；新增影子数量统计与上限告警；
- **禁止静默大复制兜底**：目录链接建不出来时，Lib（约 690MB）/app（约 125MB）直接报错并写入
  安装根 `stealth_build.log`（含体量与排查提示），不再静默 copytree 出约 800MB 影子；
  仅 DLLs/Scripts/tcl 三个小目录允许 ≤64MB 的降级复制；启动器每次输出都落盘 `stealth_build.log`；
- **痕迹清理缩小到精确路径**：Recent / UserAssist 只在命中本程序工作目录、影子目录或已知
  启动器/解释器精确路径时才处理；安装目录下文档、其他快捷方式、普通用户记录不再误伤；
  UserAssist 注册表清理默认关闭（`artifacts.scrub_userassist=true` 才开启）；
- **自动化回归测试**：新增 18 项 `unittest`（`tools/tests/test_stealthfw.py`）：命名稳定/轮换面、
  僵尸影子识别与清理、大目录拒绝复制/小目录限额、精确匹配与 Recent 误伤、顺序/日志清理、
  自检输出、环境变量清洗、宿主 adapters 目标存在性；
- **前后对比（本机）**：`run.ps1 -NoLaunch` 全流程 4.63s → 3.64s；`repair` 0.47~0.52s → 0.23~0.29s；
  AppData 中本项目影子 5 个（含历史残留）→ 1 个稳定目录；Defender 排除项 1 → 1（无影子项，
  不再增长）；`working/logs` 95 个 / 7.8MB → 5 个 / 1.3MB；自检 12 项通过项不变，
  `stealth_installed` 明细新增日志清理计数，启动器成功文案改为「用户态检测面预检通过
  （内核/内存/行为层不在检查范围）」。

## v4.0.1.03 — 2026-12-24

**内置插件适配与交互修复（ok_coco_battle v2.5.0 + ok-team-workshop-GB v1.2.6）**

- **两插件共用的队伍代码修复**：ok_coco_battle 加载 `configs/custom_teams` 队伍代码时
  把 `src.` 导入改写为 `coco_src.`，修复导入型队伍代码继承宿主 BaseChar 导致继承校验失败、
  全部回退内置代码的问题；内置代码比较/摘要/写出统一回退 `src` 写法，工坊、宿主与
  原版 coco-ww 导出的队伍代码互通；补齐镜像 16 个角色文件（59 个角色全部继承 coco
  BaseChar），宿主 5 个实际队伍逐成员加载通过；
- **ok_coco_battle HomeTab「队伍代码」按钮**：定位 ok-team-workshop-GB 页面，未启用工坊时
  明确提示；工坊 `vendor/CustomCharLoader.py` 切代码模式清理过期 `builtin_copies`；
- **跑轴记录接入**：manifest 注册触发任务 `coco_src.recorder.AxisRecorder`（「跑轴记录」，
  默认开启同上游），记录 coco 打本 + 手打模式到 `logs/axis_runs`，实机宿主布局安装/卸载
  验证通过；范围不含宿主自带自动战斗/刷 4C（避免 patch 宿主战斗类）；
- **矩阵全自动分析 UI 补齐**：「总分到」「每队最多重打」「估计多拿 X 分也重打」「椰果轴凹 N 次」；
- **角色同步**：镜像 Anna（完整双打法）与 YangYangSp（声骸修复），Anna 的 3 个特征模板放入
  插件 `assets/templates/` 并按 `ok_coco_battle/` 命名空间引用（宿主 `Labels.py` 零改动）；
- 插件仓推送：ok_coco_battle v2.5.0、ok-team-workshop-GB v1.2.6；内置副本逐文件一致
  （ok_coco_battle 152 文件、ok_team_workshop 11 文件）。

## v4.0.1.02 — 2026-12-24

**修复：队伍工坊新角色名称显示英文/拼音**

- 现象：工坊「全部角色」筛选与队伍名里 Anna / Lily / Qingxiao / Suoming 显示英文，
  其余角色正常显示中文；原版 coco-ww 显示中文是因为它的翻译表带这几个角色，而
  OKWW-GB 宿主翻译表（来自官方 ok-ww）缺 4 条；
- 修复：内置工坊插件升级 **v1.2.5**，`translate_ui` 的 zh_CN / zh_TW 回退表补官方
  译名：**安娜 / 莉莉 / 清宵 / 锁暝**（繁中「鎖暝」）；角色筛选、队伍名、提示文案统一；
  `ok.po / ok.mo` 同步补 4 条译文（706→710 条，gettext 回读通过），宿主自身也一致；
- 同步插件仓：内置副本与 ok-team-workshop-GB v1.2.5 逐文件一致（11 文件）；
  数据源核对仍为 coco-ww-char-code 主源实时拉取（12 小时缓存），实测已到 56 队 / 80 码。

## v4.0.1.01 — 2026-12-24

**修复：旧影子删到一半变成"僵尸目录"永远不被清扫（群友反馈 C 盘越来越满）**

- 根因：旧版清扫中途失败（或历史版本先删了 owner.txt / 加载器 .py / app 联接）会
  留下半残影子；旧识别条件要求 owner.txt / app.json / 顶层 .py 至少有一个，还要
  app 联接存在——这些目录全不满足，于是永远被清扫跳过，每次启动换 seed 就多留一个
  （正常约 7MB；若 junction 建不出来退化复制模式，单个可达约 800MB）；
- 修复（`stealthfw/shadow.py`，部署源已同步）：
  - 影子目录名格式（8 位 hex / `.stale-*`，含套娃）+ `python312.dll` 即认定为影子
    候选，半残僵尸也能被找到；归属仍由 owner.txt / 路径线索 / 结构指纹判定，coco 的
    活影子（owner 不同）照旧不动；
  - `.stale-*` 改名目录即使丢了 owner.txt 也进入候选，由 `_belongs_to_us` 裁定；
  - `_remove_shadow` 改为 **owner.txt 最后一个删**（其余文件/联接先清完，最后删
    owner 再 rmdir），任何一步失败都保留归属锚点，不再制造新的无主僵尸；
  - 单个 shadow 父目录扫描失败不再中断整轮清扫；app 联接已断/不存在的孤儿也按结构
    指纹认领；
- 验证：本机实际残留 3 个旧僵尸（两个 `.stale` + 一个半残目录）清扫 dry-run 全部
  命中；隔离合成用例（正常影子 / 半残僵尸 / 无主 `.stale` / coco 影子 / 无关目录）
  实删通过，coco 影子与无关目录未受影响。

## v4.0.1.00 — 2026-12-24

**上游同步 ok-ww v3.8.37→v4.0.1**（3.8.38/3.8.39/4.0.0/4.0.1 累计）：

- 官方变更：自动战斗支持安娜（Anna）；登录时等待游戏更新完成并在游戏重启后接续登录；
  每日任务检查签到赠礼/领取邮件附件（新增「领取版本奖励」开关，默认开）；云游戏隐藏系统光标、
  重置视角原地点击中键；WGC 重启崩溃修复；日常任务领取先约电台奖励确认弹窗；F2 副本刷无铭
  探索者重开确认/首领出现校验；云游戏 CDP/截图等；识别模板与原生组件更新；
- 官方 v3.8.39 移除了 3.8 GalGame 与拉海洛方块任务；**按维护者 2026-12-24 要求保留
  `src/task/GalGameTask.py`**（转入 PROTECTED_SUBPATHS 保护，config 仍注册 GalGameTask；
  拉海洛方块随官方移除），并沿用其排程兜底补丁；
- 补丁冲突处理（tools/host_patches/manifest.json）：config.py/package_range.py/ok.po/ok.mo
  三方合并并重编 mo（gettext 回读通过）；宿主补丁清单现 13 条（新增 FarmEchoTask 修复条目）；
  移除加密发行专用的 OnnxYolo8Detect/OpenVinoYolo8Detect/EditTaskTab 三条补丁（恢复官方版），
  task_manager.py 去加密容器 digest 回退；GalGameTask 转保护文件保留。

**取消发行包加密，恢复正常明文打包（维护者 2026-12-24 定案）**：

- 不再使用 OKENC2 容器/`_enc_boot.pyc`；`build_share_zip.py` 产物即正式 `*_share.zip`，
  不再经过 `build_encrypted_candidate.py`；更新清单/索引同轮由明文包生成；
- `check_release_ready.py` 改为明文口径：去掉容器/引导必需检查，新增「无加密容器/引导残留」
  反向检查；`.pyc` 泄漏检查恢复严格（无 _enc_boot 例外）；
- `build_share_zip.py` 更新清单重新纳入 `working/ok_import/`（内置插件随整包更新，
  仅排除插件自己的 settings.json），`release_pipeline.py`（本地私有）改为明文构建+探针冒烟；
- 工作流程 §18 标记废止（后续如需重启加密另议）；私有加密工具保留本地不参与构建；
- 发行物拆成两个（同一份代码/清单，自动更新不再受用户数据文件干扰）：
  `OKWW-GB_v<版本>_share.zip` 手动新装/覆盖用（带默认配置，保持原样）；
  `OKWW-GB_v<版本>_update.zip` 软件内自动更新/整包兜底用（只含清单声明文件+根级/stealth，
  不含 app.json、configs、working/stealth.json、插件 settings.json）。更新索引 `full` 指向
  update 包；`publish_release.py`/`sync_mirrors.py` 同步上传两个包。原因：pyappify 全量
  applier 会拒绝清单外 app 文件（v3.8.37.03 用户走全量兜底曾必失败），增量（ranged）路径
  实测可升级，但整包兜底必须也可靠；`settings.json` 也不再把旧版已废弃的工坊开关文件
  带进新包（旧清单有→更新时删除，与新装一致）。

**修复群友反馈：刷 4C 声骸「传送至首领」错位 / 失败（v3.8.37.03 实测）**：

- 现象：列表首个按钮序号与配置序号错位（选第 7 个点到第 8 个炉芯机骸）；选第 5/6 个报
  「滚动后仍找不到前往挑战按钮」→「传送到首领失败」；
- 机制：游戏每版会把新/复刻角色的材料首领从原地区移到列表最上面的「限时提前开放」分组
  （按钮为「直接挑战」，同一时刻只出现一处）；玩家去该副本解锁传送点或卡池结束后，该分组
  消失，首领移回原地区默认顺序——列表行数/顺序随账号状态动态变化；
- 根因：旧 `BaseWWTask.click_on_book_target` 按写死的 total_number=20 和固定 4 行间距
  计算滚动位置/校验，遇到「限时提前开放」/地区分组标题整体偏移，`_first_scroll_target`
  校验失败抛错、fallback 点可见最后一个按钮；
- 修复：新增 `src/task/BossBook.py` + `src/task/BookSelect.py`，优先**按 Boss 名字**查找
  点击（OCR 模糊容 1 错字；同名多行时兜底取可点的、最像的、靠上的；滚动条翻页/回顶重扫；
  分组标题自动跳过；新名字自动记录）；`src/task/FarmEchoTask.py` 改为
  `Weekly/Boss Challenge/Special Nightmare Name` 下拉选择，旧序号配置首次运行按默认顺序
  自动换算成名字（界面隐藏旧键；外文客户端仍按实际可点行数兜底）；po/mo 补 8 条文案；
  host_patches 登记 + 文件保护；
- 验证：py_compile / 导入冒烟 / 模拟同名多行兜底+名称匹配+序号迁移单元测试（见 DEVLOG）。

**内置插件 ok_coco_battle 更新至 v2.4.0**（插件仓同步 coco-ww v2.0.6→v2.0.10，
带宿主适配）：镜像更新 29 文件 + builtin_code_history.json；FarmEchoTask 上游改按名字选 Boss；
新增安娜识别/灰头像防误认等（宿主同名自动战斗/刷 4C 任务由宿主提供，插件只注册深塔/矩阵/海墟）。


## v3.8.37.03 — 2026-12-21

**旧影子删不掉的真正根因修复**（真机复现定位；18 秒等待重删与改名排队都是被根因逼出来的兜底）：

- 根因：旧版影子里的运行时 DLL（`python312.dll` / `vcruntime140.dll`）是**硬链接到安装目录 python 的同一个文件对象**；每次启动跑 `seed_rotator` / `repair` 的清理进程用的正是安装目录的 `python.exe`，它自己把这两个 DLL 作为映像映射着。Windows 拒绝对「已映射映像」的文件执行删除（哪怕删的只是影子里的硬链接别名）→ `os.unlink` 永远 `PermissionError(13)` → 18 秒重试全撞同一堵墙，只能改名排队。Restart Manager 报的「占用者 Python(pid=…)」其实就是清理进程自己（RM 会在调用者身上打开句柄再报出来），不是退出不干净的残留进程；
- 修复一：新影子运行时 DLL 改用**独立副本**（不再硬链接），各影子与安装目录互不共享文件对象，普通删除即可。旧影子不需要重建——下面的兜底直接清得掉；
- 修复二：单文件删除失败兜底改用 Windows POSIX 语义删除（`FILE_DISPOSITION_POSIX_SEMANTICS`，立即摘目录项、忽略只读属性，Win10 1709+）；目录兜底 `rmtree` 逐项同样兜底，只读 `cache/openvino/*.blob` 或被映射的旧 DLL 不再让整个影子卡死；
- 修复三：Restart Manager 占用者列表滤掉调用进程自身与系统伪进程（pid ≤ 4 / 空名小 pid），日志不再把清理进程自己列成「占用者」。

## v3.8.37.02 — 2026-12-21

**旧影子删除"撞杀软扫描窗口"修复**（真机实证 + 当场复现定位）：

- 病根定位：宿主刚被杀的瞬间，Windows Defender 实时防护会立即抢扫刚释放的 exe/dll，这一几秒窗口内整个旧影子删不掉；几分钟后同一目录**毫无占用、当场可删**（本轮直接在本机复现：两个"排队等重启"的残留当场零占用删除成功）。旧逻辑"失败一次立刻改名排队"正好撞在窗口上，表现为旧影子反复"排队等重启"越积越多；源码版不撞此窗口是因为旧影子都是冷的；
- 清扫链新增**渐进等待重删**（3s/6s/9s，约 18 秒窗口）：重试成功当场删掉，不再盲目排队；正常启动零等待；
- 新增 **Restart Manager 占用者实名鉴定**：psutil 探不到的纯句柄占用（杀软/索引服务）直接在启动日志报出进程名+pid+服务名，不再猜"浏览器残留/杀软"。

## v3.8.37.01 — 2026-12-21

**真机两处修复**（维护者 17:38 实测 v3.8.37.00 加密包反馈）：

- **插件页 "No module named 'HomeTab'"**：插件模块间是裸 import（DashboardTab 的
  `from HomeTab import ACCENT, Avatar` 等），明文形态靠"插件目录 append 进 sys.path"
  解析；加密容器磁盘没有 .py，PathFinder 必然失败。容器 finder 新增 sys.path 兜底：
  按序把落在加密树内的 sys.path 目录映射回容器内前缀查表（语义与明文 sys.path 一致，
  多插件同名模块不串位）。
- **旧影子"排队等重启"误导**：改名腾位的目录每次启动软件都会被再次识别并重试删除
  （不是只能等系统重启）；系统重启删除只是句柄始终放不掉时的兜底。相关文案/日志改为
  明确两层语义；清扫日志补"cwd 查询被拒的嫌疑进程"列表；清杀链新增"命令行引用影子
  路径"的归属判定（抓浏览器 crashpad 子进程等握着句柄的残留），并修正挪开前的日志
  不再预支"改名也失败"的说法。

## v3.8.37.00 — 2026-12-21

**上游同步：ok-ww v3.8.36 → v3.8.37**（修订位归零）。上游变更（详见包内 CHANGELOG.zh-CN.md）：

- 新增云游戏浏览器窗口自适应（cloud_window.py，按工具栏/边框自动调整一次窗口）；
- 浏览器模式每日任务核对先约电台标题与等级，避免把经验进度当等级跳过领奖；
- 刷共鸣者材料读不到奖励详情时返回培养目标页核对库存，无法确认增量则停止挑战。

**本项目变更**：

- 宿主补丁登记表修复：昨日登记的 3 条加密补丁（OnnxYolo8Detect/OpenVinoYolo8Detect/
  task_manager 的 _enc_boot 回退）漏建 files/ 副本且误用仓根相对路径——本轮补建、
  路径修正为 working 相对、task_manager 双条目并入单条目（消除重打互相覆盖隐患）；
  EditTaskTab/GalGameTask 两条当日补丁补登记（manifest 15→16 条）；
- 上游对 config.py 仅改版本行（全差 5 块逐块定性证实）：Moonlight 段、浏览器串流段、
  global_configs、plugin:True、windows 三元分支全部原样保留，版本 v3.8.37.00；
- stealth/restore/ 原版备份按官方 v3.8.37 zip 全量重建（14 文件 CRLF→LF 归一、逐文件
  与 zip 比对一致）；
- GalGame 月初排程兜底、影子清扫套娃链修复、加密容器源码文本 blob 等既有补丁全部
  经三方合并移植到 v3.8.37 之上（零冲突，merged vs 上游 pristine 差异=仅补丁行）。

## v3.8.36.00 — 2026-12-20

**上游同步：ok-ww v3.8.31 → v3.8.36**（修订位归零）。上游 5 个版本的变更全部并入（详见包内 CHANGELOG.zh-CN.md）：

- 云游戏启动按浏览器页面尺寸检查分辨率；PC 端启动前先检查已有游戏进程/窗口（重启宽限）；
- 云游戏设置新增「启用云游戏」开关（关闭后设备列表不再显示浏览器，重启生效）；
- 浏览器云游戏模式下每日任务改从终端打开先约电台，无法确认页面时跳过领奖；
- 声骸强化新增可选第二组有效词条；批量修改声骸主属性精确区分暴击/暴击伤害；
- 梦魇巢穴限制重复进入次数；培养材料挑战定位修正；繁体中文自动登录识别；
- 多语言文案与识别模型、原生组件更新。

**浏览器串流（云玩加）适配层默认停用**（维护者 2026-12-20 决定，代码保留待未来维护，处理方式与 Moonlight 适配层相同）：软件页"浏览器串流(云玩加)"配置组保留并标注停用，下拉接管逻辑与启动链路补丁不再生效，上游原生"云游戏"入口恢复为默认形态。技术背景与历史说明见 docs/browser-streaming.md（已加停用注）。

**本项目变更**：
- 宿主补丁 4 条移植到 v3.8.36 新版之上（config.py / start_controller.py / ok.po / ok.mo），移植均通过基线重建 sha1 吻合 + 双向 diff 零丢失验证；ok.mo 由 po 重新编译（gettext 回读校验 PASS）；
- 「自动启动游戏」门禁已移植到上游重启宽限重构版之上；
- **内置插件 ok_coco_battle 升级 v2.2.0**（同步上游 coco-ww v2.0.4 引擎：矩阵词条/深塔增益/深塔挑队模型三个新模块进镜像；战斗核心合并上游补锁与结算页自动停手机制，插件实机适配全部保留）。
- 上游同步工具修复：受保护资源目录重铺时不再报错（dirs_exist_ok）；首页背景图加入同步保护名单。
- **修复存量缺口：`stealth/restore/` 原版备份自 v3.8.25 时代从未随上游同步更新**（历轮同步只更新 working/），本版已用 v3.8.36 官方原版重建全部 14 个文件（"只还原框架"功能此前会把 v3.8.20 的旧文件铺回去，与新版严重失配）。

## v3.8.31.59 — 2026-12-19

**改进：串流诊断升级为双形态（浏览器串流 + Moonlight）**（维护者提问"诊断对 moonlight 还有用不"后升级）。

原 `串流诊断.cmd` 五个段全是 Moonlight 专用，浏览器串流（云玩加）形态下只会报"没有找到 moonlight 窗口"，对排障没有帮助。现脚本先判定当前形态，浏览器串流形态下跑专属段：

- **[B1] 配置与链接**：共享链接脱敏展示（scheme://host/path，token 参数不落结果文件）、链接来源（GUI 配置页 / stealth.json）、按配置文件保存时间推算链接填入距今时长——超过 1 小时直接提示"多半已过期，回主机重新生成"（云玩加链接有效期最长 1 小时，这是最常见的坑）；
- **[B2] 链接主机连通性**：TCP 443 只连不通内容（不消耗链接、不触发会话），不可达时提示查网络/代理/主机端服务；
- **[B3] 串流浏览器进程**：只认命令行带 cache+playwright 标记的实例（用户自己开的浏览器不算），报 exe/版本号（VS_FIXEDFILEINFO）/工作目录/启动时间；
- **[B4] playwright 缓存目录**：WORKING 与安装根两处 cache/playwright 的文件数、占用、锁文件状态；
- **[B5] 窗口 vs 屏幕**：串流浏览器顶层窗口边界与屏幕工作区比较（超屏提示需 .57+ 自适应），并按当前配置分辨率预判 .57 的等比缩小结果。

Moonlight 五段原样保留，回退双机形态时照常可用；结果文件收尾按形态提示该发哪些文件。本机真机验证两种形态全路径输出正常。

## v3.8.31.58 — 2026-12-19

**修复：旧影子删除失败在部分机器上仍会出现（.57 后续，维护者 VM 实测反馈）**。

.57 只覆盖了一类占用：浏览器进程把工作目录留在旧影子里。实测仍有删不掉的
情况，这轮把清扫改成三层兜底：

1. **清杀范围扩大**：除带本项目标记的浏览器外，凡工作目录落在旧影子内、且
   能确认归属的进程——本项目自己的进程（exe 在安装根下）或浏览器内核——
   都定点结束；身份确认不了的进程、explorer/杀软/索引服务一律不碰；
2. **改名腾位**：仍删不掉的（句柄类占用，如杀软扫描/索引服务握着文件），
   改名挪到一边（Windows 下"改名"几乎总能成功而"删除"不行），旧影子从此
   不挡道，并登记重启时由系统自动删除；下次启动清扫仍能认出改名后的目录
   继续重试；
3. **占用者诊断直出**：最终仍失败时，日志写明是"工作目录占用"还是"句柄
   占用"，启动器控制台直接可见，不再无从判断。

启动器输出同步修正：有删除失败条目时不再同时打印误导性的"没有旧影子"。

## v3.8.31.57 — 2026-12-19

**改进两项（维护者实测反馈）**：

1. **串流窗口自适应屏幕**：浏览器串流窗口之前按 1920x1080 打开，在 1080p
   屏幕上连标题栏、任务栏一起算就超出屏幕，四边被截断。现在启动时自动按
   屏幕可用区域等比缩小，串流页面整窗可见；画面抓取来自主机端视频流，
   不受本机窗口缩小影响。
2. **旧影子清理自愈**：再次启动时若上一次会话遗留的浏览器进程还占着旧影子
   目录，清理会先定点结束那些进程（只认带本项目标记的浏览器实例，你自己
   开的浏览器不受影响）再重删；实在删不掉时，日志会写明是哪个进程占着，
   不再只留一句"删除未成功"。

## v3.8.31.56 — 2026-12-19

**修复：浏览器串流页面启动后约 10 秒自动消失、报"无法启动游戏"**（维护者实测）。

根因：上游框架启动浏览器后，要求 10 秒内按"页面标题"找到浏览器原生窗口，
找不到就整个关掉浏览器报错。这个要求是给老抓帧方式（WGC）用的——浏览器串流
(WebRTC) 的画面直接从页面里抽、键鼠走 CDP 纯页面坐标，根本不需要窗口。
在部分机器（窗口尺寸/分辨率匹配不上）上这成了必然失败：页面弹出来→约 10 秒
后自动消失→报"无法启动游戏"。

修复后：webrtc 模式下找不到窗口不再是错误——页面保留、抓帧照常；只有浏览器
本身没起来才报错，且报错信息给出具体排查指引（查看 logs）。

顺带修复：

- 下拉项名称固定为"浏览器串流(云玩加)"——之前配置链接后会被上游自带的
  "云游戏(需要Win11并安装Chrome或Edge)"顶掉，看起来像设备被换成了别的；
- 云玩加加入会话后页面地址会跳变，之前会被误判成"残留旧页"反复重新导航；
  现在按域名判定，会话内跳变不再误判，换新链接（1 小时过期后重新生成）
  点启动仍会精确切到新页面。

## v3.8.31.55 — 2026-12-19

## v3.8.31.55 — 2026-12-19

**修复：浏览器串流对"残留旧页面"的处理**（维护者要求全链路核对时发现）。

上游框架判断浏览器"已连接"只看页面是否开着，不看开的是什么页。如果之前
一次启动在 Edge 里留下过别的页面（比如云鸣潮页），软件会误以为"已经在串流"，
跳过启动流程——填什么链接、怎么重启都不会纠正，抓帧永远对着旧页面。

修复后：启动时会检查页面地址与串流链接是否一致——不一致就自动导航到串流页
（顺带支持**换链接**：1 小时有效期过期后重新生成的链接，填进去点启动即可
切到新页面，不用手动关浏览器）。已在正确串流页上时不受影响，不会打断正常
挂机。未配置链接时行为与上游完全一致。

## v3.8.31.54 — 2026-12-19

## v3.8.31.54 — 2026-12-19

**修复：填了共享链接后点"启动鸣潮"打开的是云鸣潮**（维护者实测，严重）。

根因：云玩加链接的重定向只在软件**启动时**执行一次——启动时链接还没填，
`config['browser']` 里留的是上游云鸣潮地址；之后在设置页填的链接只被启动
检查看到（所以不报"未配置"），真正打开页面用的还是启动时那份旧配置。

修复：点"启动鸣潮"时**先重新执行一次重定向**再发起启动——GUI 链接
**保存即生效，无需重启软件**。同时更新启动指引文案与
docs/browser-streaming.md（不再要求"填完重启"）。回归测试三场景
（启动时空链接→指引；填链接不重启直接启动→导航到云玩加；重启→apply
重定向正常）全部通过。

## v3.8.31.53 — 2026-12-19

## v3.8.31.53 — 2026-12-19

**修正：云玩加共享链接的配置说明按实际产品规则改写**（维护者指正，此前把
"链接有效期"和"分享持续时间"两个概念搞混了）：

- 控制权限三档：仅观看 / **协作控制** / 直接控制——选"协作控制"（"直接控制"
  也可，"仅观看"无法控制主机）；
- **链接有效期最长只有 1 小时**（没有"无限制"选项）——生成链接后尽快填入软件
  并启动；过期（如软件重启需重连）回主机重新生成一个再填；
- **分享持续时间**才是会话时长——选"无限制"可长期挂机。

改动范围：设置页描述与字段帮助、未配置链接时的启动指引文案、
docs/browser-streaming.md、README。功能零改动。

## v3.8.31.52 — 2026-12-19

**修复：v3.8.31.51 的"浏览器串流(云玩加)"设置页实际不会出现**——.51 新增了
ConfigOption 配置组，但漏把它加进 config.py 的 `global_configs` 注册列表，
框架只注册该列表里的配置项生成 GUI 设置页，导致维护者实测"找不到在哪填链接"
（下拉里能看到"浏览器串流(云玩加)（未配置链接）"，界面上却没有配置页）。
.52 把 `browser_stream_config_option` 补进 `global_configs`，设置页恢复可见，
用法与 .51 发行说明描述一致。补丁层 files/config.py 副本、manifest
patched_sha1 同步刷新。其余零改动。

## v3.8.31.51 — 2026-12-19

**浏览器串流（云玩加）适配层（新增 stealthfw/browser_stream.py）**：主机跑鸣潮 +
云玩加（被控端，虚拟显示器 2 铺满游戏），本机（虚拟机）跑 okwwgb，经框架原生
browser 设备收流——CDP 合成键鼠（**不需要前台**，Moonlight 时代"必须前台"的死结
解除）+ WebRTC 直接抽取页面视频帧（窗口被遮挡/最小化也能抓，不依赖 WGC）。

- 配置：软件设置页"浏览器串流(云玩加)"填共享链接（控制权限选"协作控制"、
  分享持续时间选"无限制"；链接有效期最长 1 小时，过期回主机重新生成再填）
  后重启即启用；高级用户可改 `stealth.json` 的 `browser_stream.url`（GUI 优先）。
  `config.py` 的 browser 组是**运行时原地重定向**。
- **GUI 配置页**（维护者要求：不能让用户手改配置文件）：config.py 新增
  ConfigOption 组"浏览器串流(云玩加)"（show_at_tab），字段"云玩加共享链接"+
  "页面加载超时(秒)"，框架自动持久化到 `configs/浏览器串流(云玩加).json`；
  链接读取 GUI 配置页优先、`stealth.json` 的 `browser_stream.url` 兜底。
- **选中后的方式面板**：connection.py browser 分支的截图/交互选项由生硬的
  "Browser Capture"/"BrowserInteraction" 改为"浏览器串流抓帧(WebRTC) - 直抽
  串流页面视频帧, 窗口遮挡/最小化不影响, Win10 可用"与"浏览器串流键鼠(CDP) -
  合成事件直达浏览器页面, 不占用前台"（维护者要求：说过的截图/交互方式要
  在界面上看得见）；两文件均已登记 host_patches。
- **下拉常驻**（维护者要求）：browser 设备不再依赖 WGC/链接配置，"浏览器串流(云玩加)"
  始终出现在游戏窗口下拉；未填链接显示"（未配置链接）"，点启动给出配置指引。
  原上游"云游戏"网页版入口由本功能接管（云玩加链接未配置时无法走原网页版）。
- 两个 Win10 虚拟机适配补丁（webrtc 模式不依赖 WGC，绕开原版
  `windows_graphics_available` 门禁；wgc 模式保持原语义）：
  ① `update_browser_device` 无 WGC 时也把 browser 设备放进下拉；
  ② `start_browser` 不再因 WGC 不可用直接抛异常。
- 串流输入时序加固（Moonlight 同款经验）：CDP 按压 >= 40ms 跨过至少一帧串流；
  按住的键进释放看护线程（暂停/断线/退出时释放，防止主机上粘键）。
- 框架自带 `fake_pointer_lock`：页面请求 pointer lock 时伪造授权成功，窗口
  不必在 OS 前台。
- 卸载对称恢复（config 快照还原 + 三处补丁还原）。
- 验证：内置运行时 26/26 PASS（配置重定向/GUI 配置页优先级+超时接线/四个补丁安装
  与卸载/常驻下拉未配置态/启动指引/真机端到端——真实拉起 Edge、CDP 抓帧 720p、
  键鼠交互、干净关闭）；真机实测链路见 docs/browser-streaming.md。

**Moonlight 串流层（虚拟机成果合并，2026-12-19）**【未完善，补丁默认停用——
维护者 2026-12-19 决定：适配未跑通（能截图但问题多），代码保留等人开发；
补丁组（find_hwnd/下拉切换/Pynput 加固/Win10 WGC 强开）已从 apply() 注释停用，
以下能力待启用后生效，重新启用方法见 adapters.py】：

- 前台守护：10 秒内丢前台 3 次 / 持续 15 秒不在前台 → 自动暂停任务并提示
  "是谁抢走了前台"（`moonlight` 配置组，可关）；
- `key_trace`：每次发按键存一帧到 screenshots/keytrace（排障用，默认关）；
- 日志降噪：`not clickable` / 窗口尺寸变化 / `too many` 限流；
- 串流窗 1080p 1:1 定位（小屏自动降 720p）并锁定尺寸；Moonlight 重启后句柄
  自动重定位；okwwgb 主窗可选"运行时最小化"。

## v3.8.31.50 — 2026-12-18

**Win10 强开 WGC 截图（实验性，维护者要求）**：原版把 WGC 可用性绑在 build 20348
（无边框门槛），但 WGC API 从 19041 就有；Win10 19044 被误挡。隐蔽层新增
`capture.force_wgc_win10`（默认开）：19041~20347 之间让可用性探测通过、
关闭无边框请求（Win10 不支持）。同时 `capture.moonlight_force_bitblt` 默认 false，
选中 moonlight 时不再强制 BitBlt，让 WGC 优先真正生效。两个开关都可关回退原行为。
本机 Win10 19044 验证：COM 探测通过、WGC 保留在候选、borderless=off、卸载对称恢复。
注意：这是实验性改动，不保证解决截图/识别问题，需真机验证。

**Moonlight 串流适配：下拉点选即时切换**（普通模式零改动）：

- **游戏窗口下拉里直接列出 Moonlight**，点选即切，无需开关、无需重启（维护者指定交互）：
  - 窗口按进程 exe 认（`moonlight-qt.exe` 安装版 / `Moonlight.exe` 便携版），
    不依赖 "DESKTOP-xxx - Moonlight" 这种标题，别人机器上换主机名也能识别；
  - 修复 `find_hwnd` 包装位置：上一版只换了 `DeviceManager.find_hwnd` 这个导入名，
    截图真正调用的 `HwndWindow.find_hwnd` 没被拦住——点选后仍截鸣潮。现在在
    `ok.util.window.find_hwnd` 定义处包装并同步重绑两个调用方；
  - 点选瞬间同时把交互从 PostMessage 切到 Pynput（上一版只改显示值，实际发送
    类没变），切回游戏窗口时自动恢复原交互；
  - 刷新稳定：moonlight 设备身份归并为固定 `pc_moonlight`，游戏窗口在下拉里常驻，
    可来回切换；卸载时三处补丁与 `find_hwnd` 对称恢复；
  - Moonlight 项始终在下拉里：没开串流时显示"Moonlight（未运行）"（与游戏未启动
    一样是断开项），先点 Moonlight 再开串流会自动接上，不用再点第二次；游戏没开时
    也保留断开的游戏项，随时能切回；
  - 解决前台死结：用户点 okwwgb 的"开始运行任务"按钮后 Moonlight 会失去前台，
    上游 Pynput 默认此时直接跳过输入。现在选中 Moonlight 时打开 `keep_on_top`，
    每次输入前自动把串流窗置回前台（框架自带 bring_to_front，含 Alt 键技巧），
    按键才经 Moonlight 转发到主机；切回游戏自动关掉，不抢前台。
  - 拟人化补丁兼容性核实：P1 坐标抖动 / P2 MOVE 轨迹 / P3 按下时长都在
    `input_guard.post_message()` 里，只作用于 PostMessage 路径——Pynput 不走它，
    既不会干扰 Moonlight 按键转发，也不对串流输入生效；P4/task_wait 只加等待。
- **串流输入加固改为随选中状态生效**（借鉴 OKWW-DualPC 双机实测经验，
  stealthfw/moonlight_stream.py）：
  - 选中 moonlight 时点击/按键按下时长放宽到 ≥40ms（10ms 的窗口消息时序在串流
    链路会丢点击），并启用按键释放看护（断线/暂停/退出释放所有按住键）；
  - 选中 moonlight 时截图固定为 **BitBlt_RenderFull**（屏幕像素复制，绕开 WGC 在
    Win10（原版门槛 build>=20348，Win10 直接不可用），不走 WGC_HDR），输入固定为
    **Pynput 前台真实键鼠**；切回游戏窗口时两者都自动恢复原设置；
  - 选中游戏窗口时保持上游原 10ms 时序与原捕获方式、零行为变化；不再需要开串流开关。
- 验证：真实 Portable Moonlight 进程 + 真实应用初始化六项全过（下拉列出 / 标题改成
  不含 Moonlight 仍识别 / 点选即切截图+交互 / 连续刷新稳定 / 切回游戏恢复 / 卸载对称）。
- 注意事项：串流时请勿开启 "Launch with DX11"（会污染 moonlight 命令行）；
  Moonlight 串流窗口须保持前台。旧开关（Moonlight Streaming）仍可让软件启动时
  就进串流模式，但日常不需要开。

## v3.8.31.07 — 2026-12-17

**内置默认首页背景**：

- 首页背景图内置一张默认图（约 0.9 MB，随包分发）——新装用户首页不再
  是空白占位，开箱即有完整观感；
- 用户仍可在首页自行上传自定义背景图（自定义优先于默认图），"恢复默认
  背景"按钮回到内置图；
- 加载链：自定义图 → 内置默认图 → 纯色；图片按本模块位置定位（源码与
  字节码形态行为一致）。

## v3.8.31.06 — 2026-12-17

**拟人化全覆盖 + 幅度放宽**（维护者授权"过程慢就慢点，有结果就行"）：

- **微等待拟人化**：0.05~0.5 秒的短等待（技能间隔、转身缓冲——战斗中出现
  最频繁）加入 0~10% 抖动——最后一块空白，至此所有等待全部拟人化；
- **短等待幅度**：0.5~2 秒从 8% 提升到 **25%**（与中档对齐）；
- **中档幅度**：2~5 秒从 25% 提升到 **30%**；
- 超长档（≥5 秒，35%）不变；
- **点击/按键间隙**：随机延迟上限 24ms → **32ms**；**按下时长附加**：
  0~20ms → **0~25ms**；坐标散布 ±3px 保持（UI 小按钮命中区，保守）；
- **限时内容说明**：Beta 重尾分布"多数只加 5%"，整体 DPS 影响约 3.5%，
  深塔等限时余量内；若实测某限时本打不满，把 `stealth.json` 里
  `behavior.task_wait_max_extra` 从 0.30 调回 0.15 即可收敛（纯配置）。

## v3.8.31.05 — 2026-12-17

## v3.8.31.05 — 2026-12-17

**任务衔接等待分三档**（v3.8.31.03 短等待分层的延续，权衡原则：不影响任务
执行与自动战斗）：

- **超长等待（≥5 秒，如领奖励 → 打本的间隔）**：随机幅度 25% → **35%**——
  战斗内几乎不存在 ≥5 秒的等待（连招间隔 0.5~2 秒级），此档不影响自动战斗
  节奏；`behavior.task_wait_long_min / task_wait_long_extra` 可调（0 = 关）；
- **2~5 秒、0.5~2 秒**：维持 v3.8.31.03 的 25% / 8% 不变；
- **输入间隙**：随机延迟上限 16ms → 24ms（人手噪声级，战斗无感，统计分布
  更宽）；`input.jitter_ms` 可调。

## v3.8.31.04 — 2026-12-17

## v3.8.31.04 — 2026-12-17

**修复一个隐藏死循环**（coco 侧同款移植时被验证暴露，两项目同修）：

- 在"关闭系统调用直发"的配置（或系统调用存根未就绪）下，输入注入的兜底
  路径会无限递归——兜底调用的正是已被替换的入口函数自身；
- 兜底改为绕开该入口直接投递，递归断根。默认配置（系统调用直发开启）不受
  影响；本修复让关闭该配置的用户也能正常使用。

## v3.8.31.03 — 2026-12-17

## v3.8.31.03 — 2026-12-17

**输入特征拟人化三件套**（v3.8.31.01 任务等待随机化的延续，维护者 2026-12-17
拍板 P1+P2+P3；全部 stealthfw 层，零宿主文件改动）：

- **P1 点击坐标散布**：同一任务的重复点击不再像素级精确重复——鼠标按下消息
  加 ±3px 三角分布偏移（中心密、边缘稀，最像人手落点），抬起复用同一偏移
  （按下与抬起几乎同点，无滑步特征）；拖拽轨迹（MOVE）保持精确，落点偏差
  对大命中区无害。`input.coordinate_jitter_px` 可调（0 = 关闭）；
- **P2 分布形态拟人化**：三处随机从**均匀分布**换成对数正态/Beta 重尾——
  均匀分布本身可被统计检验识别；输入间隙、采集抖动、任务等待的形态改为
  "多数偏小、偶尔偏大"，配置含义（区间/上限）不变；
- **P3 按下时长方差**：鼠标 down 与 up 之间附加 0~20ms 对数正态延迟（原
  down_time 固定 10~50ms，方差=0 是特征）；附加量上限小，对长按比例影响
  可忽略。`behavior.click_up_extra_ms` 可调（[0, 0] = 关闭）；
- **P4 短等待第二档**：0.5~2 秒的衔接等待加 0~8% 极小抖动（0.5 秒最多多
  40 毫秒，在人类操作误差之内），打散短等待固定值的统计聚集；0.5 秒以下
  微等待不碰。随机化只加不减，不会出现"界面没出来就往下识别"。
  `behavior.task_wait_short_extra` 可调（0 = 关闭）；
- **边界**：SendInput 前台路径、鼠标移动轨迹（后台模式本就无轨迹）不在
  覆盖范围——模式级边界，不碰。

## v3.8.31.02 — 2026-12-16

## v3.8.31.02 — 2026-12-16

**修复自动打本页头像全灰**（v3.8.31.00/.01 回归）：

- 根因：上游 v3.8.31 整体删除了 `assets/char_heads/`（其原生界面不再使用），
  同步时整目录重铺把它带走了——内置插件 ok_coco_battle 的编队/自动打本页
  仍依赖这批头像，于是全部显示为灰色占位块；
- 已从同源插件数据恢复 73 个头像文件（61 主头像 + 12 皮肤变体）；
- 同步工具新增 **PROTECTED_SUBPATHS** 保护机制（`assets/char_heads/` 前缀
  永不删除，预览与实际删除两处都拦截），今后上游再删也不受影响；
- 说明：char_heads 按既定设计不进 git（随 Release 附件 coco_data 分发），
  本次恢复源为 coco-ww-GB 同源插件数据。

## v3.8.31.01 — 2026-12-16

**行为随机化 + 自检扩展**（隐蔽层薄弱点盘点的落地项；零宿主文件改动）：

- **任务等待随机化**：新增 stealthfw 层 `task_wait_jitter`——所有任务的衔接
  等待汇于 `TaskExecutor.sleep`，固定节拍的等待本身是可识别特征。对 ≥2s 的
  等待只加不减放大 0~25%（功能性等待不会被缩短，任务逻辑无硬性上限风险）；
  debug 模式保持精确；幅度/阈值由 stealth.json `behavior.*` 可调（0 = 关闭）。
  与既有的输入侧 human_delay、采集节拍 capture_jitter 组成三层节奏随机化；
  **零宿主文件改动**（纯 stealthfw 包装，上游升级不丢）。
- **自检扩展（E 组·层状态）**：`stealth_selfcheck.py` 从 4 组检查扩到 23 项——
  新增 adapters.apply 真实执行后逐层断言（input/logger/mutex_owner/settings_cleanup/
  analytics/capture_jitter/task_wait_jitter/dc_cleanup/window_sweep 无 failed，
  确定性层精确状态），补齐 window/input/capture/artifacts 各层的检查面。
  注意：**必须用内置运行时跑**（E 组依赖内置运行时才有的库）。
- 修复 CI 连红根因：部署源 stealth/files 与运行时副本对齐（sync_framework，
  v3.8.30.27 起漏跑，详见 v3.8.31.00 资产勘误）。

## v3.8.31.00 — 2026-12-16

**上游同步 ok-ww v3.8.31**（upgrade_from_zip.py 全量同步 + 宿主补丁三方合并移植；
修订位按规则归零）：

- 上游变更随包生效：新增纯 Python WGC 采集实现（ok/capture/windows/python_wgc.py）、
  云游戏模式（Cloud Game / 兼容模式 / 画面分辨率，zh 翻译已并入）、ntfy 通知渠道、
  「Resize Game Window To」窗口尺寸设置、pyappify 更新器强化（validate_identity
  身份校验 / RecoveryRequired 恢复流程 / 便携版启动器同步 / 更严格的清单校验）；
- 本项目全部宿主改动经三方合并保留（10 条目，登记表 sha31 口径全核对）：
  插件启停（plugins/task_manager/PluginTab）、侧栏加宽、自动启动游戏门禁
  （start_controller，移植到上游 resize 新功能版之上）、发行包默认自动启动游戏
  （GlobalConfig）、zh 文案（po/mo，含云游戏新增条目，686 条回读校验 PASS）；
- 【修复】pyappify 更新机制补丁（package_apply/package_range：两级顶层、root_files
  随更、app.json 版本推进、增量含根级条目）本次同步时发现被上游覆盖——建表
  （v3.8.30.21）之前的改动漏登记。已三方合并移植回新版并**补登记** host_patches；
- 【修复】upgrade_from_zip.py 的 sha 比较增加 CRLF→LF 归一（上游 zip 恒 CRLF、
  git 恒 LF，不归一会把行尾差异误判成"官方改动"）；
- 运行时依赖实测：websockets/dulwich/truststore/starlette/uvicorn 均已带齐
  （check_runtime_deps.py 清单扩充）；
- 兼容性说明：WGC 可用性仍按上游 20348 门限判定（Win10 19044 自动回退
  BitBlt_RenderFull），上游新增的 python_wgc 行为以真机为准。

## v3.8.30.27 — 2026-12-16

**设置页清理 + 自动启动游戏语义修正**（维护者 2026-12-16 逐项确认；宿主改动已登记
host_patches，更新机制/隐蔽层接口/用户数据处理零改动）：

- 删除依附官方启动器（Studio Console）的死设置：okwwgb 唯一入口是
  「OKWW-GB 启动.cmd」，没有启动器进程，「应用启动器」整组（自动启动 Studio
  Console / 自动更新 / 打开启动器 / 启动后关闭启动器）全部无效果，一并隐藏；
- 隐藏「创建开始菜单/桌面快捷方式」两个开关：okwwgb 从不创建快捷方式，开关
  默认开启纯误导；需要快捷方式就右键 启动.cmd → 发送到 → 桌面快捷方式；
- 「自动启动游戏」门禁：关闭时点「启动鸣潮(F9)」不再代启游戏，提示「游戏未运行，
  请先手动启动游戏」；开启时保持原行为（app 启动时自动开游戏 + 点按钮代启）。
  任务运行中重启游戏、模拟器/云游戏流程不受影响（四场景运行时验证全过）；
- zh 文案（gettext 链路）：开关语义改为「自动启动游戏」、新增上述提示语。设置页
  标签仍走上游 .qm 翻译管线，旧文案暂保留（已知遗留，纯显示问题不影响功能）。

## v3.8.30.26 — 2026-12-15

**内置插件 ok_coco_battle 升级 v2.1.0**（引擎能力对齐 coco-ww v2.0.3，只补缺口不覆盖，
插件既有实机改进全部保留）：

- 「自动打本」页新增「打法」下拉：按配队表 / 全自动分析，深塔/矩阵/海墟每个本各存各的，
  改打法即重排配队表（全自动分析时配队表显示程序要怎么排），开始按钮悬停说明随打法换；
- 新增引擎模块：矩阵战斗模拟（matrix_model）、增幅回路识别（matrix_cards）、
  队伍伤害画像（damage_profile）、跑轴游戏日志（gamelog）、轴文件名校正表（axis_overrides.json）；
- 持宏队伍的启动轴门对齐手动的「F 之后等待」语义；
- 插件宿主文件零改动，本次未动更新机制/隐蔽层/用户数据处理（git diff 实证）。

## v3.8.30.25 — 2026-12-15

**单启动器 + 每次启动自动换身份**（按维护者要求重做 .24 的双启动器方案）：

- 包根**有且只有一个启动器**「OKWW-GB 启动.cmd」：删掉 .24 新增的
  「换seed启动器.cmd」；seed_rotator.py 保留为被主启动器调用的模块
  （不可双击），仍在 root_files 登记，随更新分发到存量用户。
- **默认每次启动都换身份**：双击唯一的启动器 = 关上次宿主 → 清扫全部旧影子
  → 写全新 32hex seed → stealth\run.ps1 用新 seed 重建影子并启动。
  一次启动 = 一套全新中性身份（影子目录/进程名/窗口身份全换）。
- `-Restore` 分支不换 seed（卸框架时身份无关）；其余参数（`-SkipCheck`/`-Yes`/
  `-NoLaunch`）原样透传给 run.ps1。
- 本次是对 v3.8.30.24 交互设计的修正，未改动隐蔽层/更新机制/用户数据处理。

## v3.8.30.24 — 2026-12-15

**换seed启动器（新，一次启动 = 一套全新身份）**：

- 包根新增「换seed启动器.cmd」+ seed_rotator.py（root_files 已登记，随更新
  分发到所有用户）：每次双击它启动，先关上次影子宿主 → 清扫全部旧影子 →
  写入全新随机 seed → 走正常启动器重建影子。seed 一换，影子目录、宿主
  进程名、加载器名、窗口标题/类名等整套中性身份全部更换；
- **旧影子删干净**：清扫复用 stealthfw.cleanup_others——结构识别不依赖
  seed（旧 seed 影子照删）+ owner.txt hex 锚点（与 coco-ww-GB 共存互不
  误删）+ junction 只删链接不删目标 + in-use 占用保护；覆盖
  shadow_parents() 全部位置池；启动器 repair 再扫一遍兜底；
- 关进程优先 psutil 按 exe 完整路径精确匹配，不误杀恰好同名的其他软件；
- 测试/排障参数：`换seed启动器.cmd --no-launch` 只换 seed 不启动；
- 日常双击「OKWW-GB 启动.cmd」身份保持稳定；想要每次启动换身份的，
  把「换seed启动器.cmd」设为常用入口即可。

## v3.8.30.23 — 2026-12-15

**进程身份与窗口信息第二轮强化**（图标 / 痕迹 / 群体特征打散）：

- **图标全套中性化（新）**：宿主 exe 的图标资源（RT_GROUP_ICON / RT_ICON）
  整体换成系统 conhost 的图标组——Explorer / 任务管理器 / Alt+Tab 不再出现
  Python 双蛇徽标；Qt 窗口图标在写入源头包装为进程内绘制的通用中性图标
  （无任何产品标识）。与 verres 版本资源同一套 UpdateResource 机制；
- **崩溃痕迹堵口（新）**：每次启动清理 %LOCALAPPDATA%\CrashDumps 与 WER
  ReportArchive / ReportQueue 中属于本宿主的 dump 与报告（内嵌完整模块
  路径表，只动确定属于本宿主的条目，别的崩溃记录不碰）；
- **owner.txt 去明文**：影子归属标记改为 hex 编码（防跨项目互删的锚点
  保留：同项目新旧影子都认得，历史明文格式继续兼容，coco 影子互不误删）；
- **群体特征打散**：窗口中性名池从 8 个扩到 **108 个**（通用工具风，
  不含系统应用名/品牌名）；影子目录位置池从 5 个扩到 **12 个**
  （LOCALAPPDATA 7 + APPDATA 5，全部用户级正常位置），每次安装由 seed
  派生唯一组合，跨安装组合空间上千种；旧影子清理扫描覆盖全池，位置
  迁移自动完成（换位置启动一次启动器即生效）；
- **selfcheck 新增 icon 检查项**（宿主 exe 图标组与 conhost 指纹比对，
  共 13 项；图标替换在下次双击启动器时完成，更新当天该项可能仍显示
  旧状态，重启一次启动器即收敛）。

- **升级路径修复**：.22 已做过版本中性化的宿主，本次启动自动补齐图标替换
  （原逻辑版本匹配即短路，图标轮不到处理）；宿主正在运行时图标事务延迟到
  下次干净启动自愈，自检该项记 pending 不再触发启动询问。

注意：中性化/迁移都在下次双击启动器时自动完成，无需手动操作。

## v3.8.30.22 — 2026-12-14

**stealthfw 隐蔽层强化**（审计驱动，泄漏面收敛 + 杀软误删对冲）：

- **宿主 exe 中性化（新）**：影子宿主 ConsoleHost.exe 从 pythonw 硬链接改为
  独立拷贝 + 版本资源重写（VS_VERSIONINFO 按 MSDN 层级解析后重建），身份
  换成系统 conhost——任务管理器进程名不再显示 "Python"，版本资源里的版本号
  字样一并消失。代价：文件哈希与官方 pythonw 不再一致，用 Defender 排除项
  对冲（见下）；构建器经 OS 解析器读回校验 + 真实运行验证；
- **窗口标题版本号收敛**：标题含产品关键词**或版本号**（如
  `Recorder v3.8.30.21 China`）一律换中性名。三层防线：Qt 源头拦截
  （QWidget.setWindowTitle / QWindow.setTitle 包装，根治应用随时重设标题
  巡检追不上的竞态）→ 后台巡检每轮复核 → 单窗口加固兜底；普通对话框
  标题不受影响；
- **Defender 排除项程序化**：启动脚本每次启动（提权）自动把影子目录加入
  Defender 排除项（幂等、失败不阻断启动）；第三方杀软无法也不应自动配置；
- **自检健壮性**：巡检依赖的 win32 导入失败不再静默（静默=主窗口标题裸奔），
  改标题动作留 INFO 日志；提权启动下 selfcheck 12 项全过；
- 文档同步：STEALTH.md 与实现对齐（ConsoleHost / Programs 中性目录 /
  startup.py / owner.txt、window_title 行、ConsoleHost.lnk）。

注意：**软件内更新到本版后，宿主 exe 中性化在下次双击启动器时自动完成**
（影子目录不随更新走，启动时的 repair 会补齐）；Defender 排除项走新启动
脚本，存量用户经软件内更新拿不到——建议手动把 `%LOCALAPPDATA%\Programs`
下的影子 hex 目录加进 Defender 排除项，或整包重装。

## v3.8.30.02 — 2026-12-13

- 软件内更新卡片**只展示版本更新内容**：下载与校验说明不再混进更新日志（Release 页保持完整）；
- README「更新机制」小节重写（自动更新已支持的现状 + 更新后影子的真实情况）；
- Release 页补上 `okww-gb-win32-update.json`（自动更新索引）与 `.sha256`（校验文件）的用途说明。

其余与 v3.8.30.01 相同。

## v3.8.30.21 — 2026-12-14

- **ok_coco_battle 适配修复**（v3.8.30.20 内置后频繁报错的两个根因）：
  1. EndgameTab.py 续行符后跟空行导致 SyntaxError（2141 行），插件无法加载；
  2. 插件任务 `No module named ... src` 加载失败——原 coco_finder meta_path 开关
     在宿主启动后拿不到 `src.*`（已缓存进内存），先天跑不通。现改为 **coco_src
     私有命名空间**：插件代码统一走 coco_src.*（coco 引擎优先、宿主原版兜底），
     manifest 任务与页签为同一类对象，宿主文件零改动；
- **队伍工坊插件 1.2.4**：移除 1.2.3 的工坊内部开关（页签顶部按钮/停用卡片/
  settings.json 开关，需重启生效的设计被否决）；插件启停统一走宿主插件管理页；
- **宿主插件管理页新增 启用/停用 开关**：每个插件卡片即时启停（无需重启、
  不删文件），开关状态存 configs/plugin_switches.json（用户数据，不进更新清单），
  原"删除插件"按钮保留；
- 左侧导航栏图标档加宽 60→78px（用户反馈过窄，图标仍居中）；
- 角色头像（assets/char_heads）与首页背景缺图的说明：这两项随 Release 附件
  coco_data 分发（v3.8.30.20 起约定），本地直接从原版 coco-ww 复制即可；
- 其余与 v3.8.30.20 相同。

## v3.8.30.20 — 2026-12-14

- **首个社区贡献插件内置**：ok_coco_battle（@xiancil）——COCO 战斗引擎桥接，
  深塔/矩阵/海墟自动打本走 coco 引擎，首页/详细面板/跑轴复盘三个功能页签；
  准则不变：宿主文件零改动（引擎以运行时命名空间开关方式加载，插件目录
  settings.json 的 coco_enabled 字段控制，默认关闭=ok 原版）；
- 队伍数据（configs/custom_teams、assets/char_heads）为可选附加数据，
  见 Release 附件 coco_data_1.0.0.zip（团队数据归 @xiancil 维护）；
- 其余与 v3.8.30.19 相同。

## v3.8.30.19 — 2026-12-14

- **队伍工坊插件 1.2.3：新增工坊开关**——插件目录 settings.json 的
  `workshop_enabled` 字段（默认开启）。关闭时兼容层不挂载全局注入钩子、
  页签只渲染开关卡片、队伍数据不加载——宿主保持原版行为；启用态页签
  提供"停用工坊"按钮，停用态提供"启用"按钮，改完重启生效；
- 其余与 v3.8.30.18 相同。

## v3.8.30.18 — 2026-12-14

- **启动自愈加固**：zip 通道改为三源竞速（GitHub/CNB/AtomGit 依次尝试，每源
  120 秒超时+重试，任一源成功即用）——任一网络环境下都能完成目录自愈；
  索引不可达时退回本地清单对账（补缺失文件）；
- 自愈结果写入日志（ok-script.log 搜 "heal done" 可查）。

其余与 v3.8.30.17 相同。

## v3.8.30.17 — 2026-12-14

- **修复错位副本清理误伤**：清理按文件名匹配，把 `ok-ww\STEALTH.md`（发行包
  合法文件）当作 `stealth\STEALTH.md` 的错位副本误删了（.16 实测：升级后
  `ok-ww\` 只剩 `data\`）。现改为按**完整相对路径**匹配；
- `ok-ww\STEALTH.md` 纳入 root_files 对账：被误删的用户升级后自动补回，
  以后随更新保持一致。

其余与 v3.8.30.16 相同。

## v3.8.30.17 — 2026-12-14

- **修复错位副本清理误伤**：清理按文件名匹配，把 `ok-ww\STEALTH.md`（发行包
  合法文件）当作 `stealth\STEALTH.md` 的错位副本误删了（.16 实测：升级后
  `ok-ww\` 只剩 `data\`）。现改为按**完整相对路径**匹配；
- `ok-ww\STEALTH.md` 纳入 root_files 对账：被误删的用户升级后自动补回，
  以后随更新保持一致。

其余与 v3.8.30.16 相同。

## v3.8.30.16 — 2026-12-14

- **修复增量构建器的根级条目映射**：根级/stealth 条目被映射到 `OKWW-GB\ok-ww\`
  下（找不到即回退整包下载）——14 升 15 时增量因此白白退回 300MB 整包。修正后
  根级/stealth 变更走增量（只下变化字节），不再整包重下。

其余与 v3.8.30.15 相同。

## v3.8.30.15 — 2026-12-14

**启动时安装根自愈（本版核心）：无论你从哪个旧版升级，第一次启动 .15 后，
安装目录会被自动修到与最新发行包完全一致**——根级文件、一键更新器、首次使用、
隐蔽层 stealth 全部对齐，`ok-ww\` 里的错位副本自动清除。

原理：自愈代码随 app 文件走（软件内更新必达），app 启动 5 秒后在后台执行——
读最新发行清单 → 本地 sha 逐文件比对 → 陈旧/缺失的直接从最新发行包按字节
范围拉取（sha 校验后才写入）→ 清理错位副本。不动用户数据。

其余与 v3.8.30.14 相同（目录对齐修复集见 .14）。

## v3.8.30.14 — 2026-12-14

**自动更新目录对齐发行包（验收标准：升级后目录所有内容与发行包一致）**

- **修复根级文件错写一级的 bug**：更新流程传入的 app 目录带尾反斜杠时，安装根
  被少算一级，根级文件（启动器/一键更新器/文档）被错写进 `ok-ww\`——群友实测
  11 升 13 目录残留 6 份错位副本即此原因（.13 修复的"根级对账"在错位目录上也
  因此失效）；
- **错位副本自动清理**：启动器启动时按清单名单清除 `ok-ww\` 里的错位副本
  （升级后双击一次启动器即自动清干净）；
- **stealth 目录纳入对账**：清单 root_files 扩展到 `stealth\` 全部 69 个文件
  （含 files/），整包更新全量对齐、增量更新按差异同步——升级后隐蔽层文件
  也与发行包完全一致；
- **增量更新并入根级/stealth 差异**：此前增量路径完全不携带根级与 stealth
  变更（又一处"增量与全量不一致"），已修。

其余与 v3.8.30.13 相同。

## v3.8.30.13 — 2026-12-14

- 预检收敛后黑窗**停留 6 秒**展示结果再自动关（与 coco-ww-GB 一致，不再一闪而过）；
- 启动自动检查的延迟从 15 秒压缩到 **8 秒**（弹窗来得更快，仍避开 UI 语言加载时序）。

其余与 v3.8.30.12 相同。

## v3.8.30.12 — 2026-12-14

- **修复：正常启动后黑色窗口不自动关闭**。上一版把自动关窗加在了
  `stealth\Run-OkWW.cmd`——但 stealth 目录不随软件内更新走，已装用户拿到的
  还是旧脚本；而且真正的 pause 在「OKWW-GB 启动.cmd」自己身上。现在启动器
  改为：检测全部收敛（RC=0）**自动关窗**；失败/暴露才留窗供排查。启动器是
  根级同步文件，本次更新后立即生效。

其余与 v3.8.30.11 相同。

## v3.8.30.11 — 2026-12-14

- **隐蔽层控制台窗口自动关闭**：预检全部收敛（没有稳定特征暴露）时不再停留
  "按任意键继续"，与 coco-ww-GB 行为一致；检测到暴露或失败时仍保留窗口供排查；
- **根级文件对账自愈**：v3.8.30.09 及更早的更新器不认识清单 root_files，
  .08→.10 软件内更新会漏掉全部根级文件（群友实测：没有一键更新器）。现在
  启动器每次启动对账：sha 不匹配/缺失的根级文件自动从镜像重新拉取（行尾
  归一后校验，只对账清单登记的文件，其余一概不碰、绝不误删）；
- 已更新到 .10 的用户：**双击一次启动器**即可补齐根级文件。

其余与 v3.8.30.10 相同。

## v3.8.30.10 — 2026-12-13

- **根级文件随软件内更新同步**（修群友 .06→.08 缺救急更新器的类问题）：清单新增
  `root_files` 登记（启动器/一键更新器/首次使用/CHANGELOG/NOTICE/LICENSE），
  更新应用时校验 sha256 并原子写入安装根——以后新包增删改根级文件，软件内更新
  都会正确同步；
- 救急更新器改名：`OKWW-GB 救急更新.cmd` → **`OKWW-GB一键更新.cmd`**（旧名文件
  在下次启动时自动清理）；
- 首次使用.txt 更新指引同步改名。

其余与 v3.8.30.09 相同。

## v3.8.30.09 — 2026-12-13

- **启动自动检查更新（延迟 15 秒，不再彻底禁用）**：发现新版本 → toast 提示带
  **「去更新」按钮**（点击跳到「关于」页）；没有新版本 → toast「已是最新版本」；
- 构建排除工具日志（_ghzip_backfill.log 曾混入 .07/.08 发行包；软件内更新用户
  未受影响——它不在更新清单里，只有手动覆盖整包的目录会带上，双击一次启动器
  会自动清掉）。

其余与 v3.8.30.08 相同。

## v3.8.30.08 — 2026-12-13

- **首次使用.txt 的「怎么更新到新版」整节重写**：此前仍写"本包不会自动更新"——
  早已过时（v3.8.28.11 起支持软件内一键更新）。现在按实际行为写清：软件内一键
  更新（推荐）→ 手动两法（原地覆盖/新目录）→ 救急更新器（包根）；
- 「以后每次启动」节补 `stealth\Run-OkWW.cmd` 与 `stealth\restore\` 的说明
  （部署/预检原始入口、-Restore 还原官方原样的用途），不再让人对着陌生文件猜；
- README 新增「队伍工坊插件」独立小节（插件仓库 ok-team-workshop-GB、多源并集、
  随发行包内置更新的口径）。

其余与 v3.8.30.07 相同。

## v3.8.30.07 — 2026-12-13

- **救急更新器挪到包根并改名**：`ok-ww\update.cmd` → 包根「OKWW-GB 救急更新.cmd」
  ——藏在 ok-ww 目录里没人知道，包根一眼可见（主程序打不开时双击它，支持选
  更新渠道）；
- README 补上工坊插件独立仓库（ok-team-workshop-GB）的链接与说明。

其余与 v3.8.30.06 相同。

## v3.8.30.06 — 2026-12-13

- **修复：CNB/AtomGit 源的增量更新报错**「update package has no data/apps/<name>/
  pyappify-package.json」——增量机制按清单 diff 构建，路径判定只认官方一级顶层
  （本包是 OKWW-GB/ok-ww/ 两级），导致增量永远失败、回退整包慢下载。已放宽到
  两级顶层，CNB 实测增量 2 请求 / 2.1MB 构建成功（v3.8.30.05 用户国内源更新慢
  的根因就是它）；
- **修复：点「检查更新」报错 libshiboken already deleted**（检查测试版本复选框
  被销毁后官方代码仍引用——改为只隐藏不销毁）；
- 队伍工坊插件 1.2.2：修复首次点击工坊不弹窗（Signal 回主线程）、加载提示中文化、
  **移除「更新插件」独立入口**（插件随发行包内置更新，不再单独更新）。

其余与 v3.8.30.05 相同。

## v3.8.30.05 — 2026-12-13

**修复：点「队伍工坊」界面卡死/未响应**（v3.8.30.04 实测）。工坊插件 1.2.0 的
三源合并写成了串行循环、又在主线程同步执行——主线程被堵 3 倍网络时间。现在
（插件 1.2.1）：

- 三个索引源**并发**请求，总耗时 ≈ 单源（实测 9.7 秒合并 88 条，快照独有队伍全部在）；
- 「工坊」按钮**后台线程加载**：点击立即提示，取完自动弹窗，期间界面完全可响应；
- 合并结果写 12 小时缓存，缓存期内毫秒级直出。

其余与 v3.8.30.04 相同。

## v3.8.30.04 — 2026-12-13

- **队伍工坊插件升级 1.1.4 → 1.2.0**（新仓库 Moore-king/ok-team-workshop-GB）：
  数据源改为**多源并集**——coco-ww-char-code（coco-ww 官方工坊数据源，持续更新，
  51 队/72 码）为主源，旧社区快照（54 队/82 码，含 4 个 coco 没有的队伍）为备源，
  按队伍与代码文件名并集合并，谁都不丢；上游 coco-ww-char-code 更新新队伍后，
  工坊 12 小时缓存刷新内自动收到；
- **版本对账自愈**：启动器每次启动把 app.json 的版本号对齐到 config.py——
  在 .30.00~.02 期间软件内更新过、重启后版本徽标退回旧版的安装，双击一次
  启动器即自愈（配合 .30.03 的更新器修复，双保险）。

其余与 v3.8.30.03 相同。工坊插件独立仓库的更新由插件内「更新插件」负责。

## v3.8.30.03 — 2026-12-13

**修复：软件内更新成功后重启，版本徽标退回旧版**（v3.8.30.00 实测）。原因：更新器
只替换文件，没人把 `app.json` 的 `current_version` 推进到新版本——影子版本线与界面
版本徽标都以它为准，于是"更新完成 → 重启 → 显示旧版本"。现在更新应用成功后立刻把
app.json 推进到新版本（同时清掉残留的更新状态）。已在 .30.00/.01/.02 且看到版本
退回的用户：再软件内更新一次到本版即自愈。

- 「关于」页更新卡片移除「检查测试版本」复选框（本包不发布预发布版）。

其余与 v3.8.30.02 相同。

## v3.8.30.01 — 2026-12-13

- 「关于」页更新卡片新增**更新源下拉框**（自动 / GitHub / 国内镜像），WWA 式，
  选择写进配置、重启仍生效（自动 = GitHub → CNB → AtomGit 顺序尝试）；
- README 的更新表述与对比表更正为当前行为（v3.8.28.11 起已支持软件内一键更新）。

其余与 v3.8.30.00 相同。

## v3.8.30.00 — 2026-12-13

**同步上游 v3.8.29 / v3.8.30**（应用代码同步到官方最新，隐蔽层与工坊补丁全部保留）。

上游更新内容：
- v3.8.30：ok-script 升级到 3.0.27b2 —— Windows 子会话里游戏不再每半秒被拉到前台，
  只在任务真正点击/按键时才到前台，等待触发或观察屏幕时可以正常使用 OK-WW 自己的窗口；
- v3.8.29：周本/拟奏挑战选择在指南书列表首次滚动后会先确认目标行再点击（不再误点第五行）；
  直播兑换码每个码之间等 3 秒（第二三个码不再连发）；多账号日常任务在子会话里不再
  找自己桌面上的签到窗口（切账号后不再中断；列表点击失败时改用方向键选择账号）。

本项目本版附带：
- 修复影子运行时更新卡片不出现（v3.8.28.11 已发，本版延续）；
- 包根剔除官方裸启动器 `ok-ww.cmd`，救急更新器 `ok-ww\update.cmd` 修复路径错误
  并新增更新源选择菜单（GitHub / CN 镜像 / 自动）；
- 交流 QQ 群 1132126687。

## v3.8.28.11 — 2026-12-13

**修复：影子运行时里「应用更新」卡片不出现**。v3.8.28.10 的 zip 安装用户
（本应能在「关于」页一键更新）实际看不到更新入口：更新器定位安装目录按
宿主可执行文件的位置推断，而影子运行时的宿主是 ConsoleHost.exe、影子目录
里没有 python/，被误判成“开发目录”整块关闭。现在穿透 `app` 联接定位真实
安装目录，并把它交给更新器内部所有调用（版本列表/下载/应用全部可用）。
已在 .10 且看不到更新入口的用户：更新到本版后入口即恢复。

- **包根只保留唯一启动器**：剔除官方裸启动器 `ok-ww.cmd`——它不带隐蔽层
  直接启动应用，双击等于绕过整个隐蔽层。
- 新增救急更新器 `ok-ww\update.cmd`（在 ok-ww 目录内，不在包根）：主程序
  坏了打不开时双击它直接更新。
- 交流 QQ 群 1132126687（README / 首次使用）。
- 更新源里的 AtomGit 地址随用户名统一改为 Moore-king。

其余功能与 v3.8.28.10 完全相同。

## v3.8.28.10 — 2026-12-13

**新增软件内自动更新**（zip 安装的用户从此不用再手动换包）。

- 「关于」页出现「应用更新」卡片：点检查更新 → 下载 → 应用重启，全程软件内完成。
  日常更新走增量下载（只取变化的几 MB），源依次尝试 GitHub → CNB（腾讯）→ AtomGit，
  连不上会自动换下一个。
- 更新源就是本仓库：包内代码、隐蔽层补丁、工坊插件都在更新清单里，更新只会把它们
  换成这里发布的新版，不会被上游内容冲掉。
- 用户数据绝不参与更新：你的 `stealth.json`（机器专属伪装名）、`configs` 个人设置、
  日志都不在清单里，更新器碰不到。
- 安全栏：只认两位修订位的正式版本；每个文件下载后校验 sha256；程序运行中拒绝更新；
  更新完成后保留上一版的回滚信息。
- 从 git 源码仓库运行的开发环境**不会**出现更新卡片（更新器在开发机上被禁用，
  避免把工作树切到别的 tag）。
- 包根仍然只有「OKWW-GB 启动.cmd」一个双击入口，没有新增任何可执行文件。

## v3.8.28.09 — 2026-12-12

**关掉「应用更新」的残留入口**。此前版本只断了"启动时自动检查"，"关于"页的更新卡片
（检查更新 / 检查测试版本 / 版本下拉）还在：只要有人从 git 仓库运行（包括源码目录），
点一下就会真的联网拉版本列表、甚至能把运行中的工作树切到别的 tag；在 zip 安装的机器上
它则指向官方上游仓库，更新会把 `config.py` 的本地改动冲掉、工坊直接不加载。

现在三处全断（与 coco-ww-GB 同方案，均为运行时替换，退出即失效）：

1. 启动自动检查置空（原有）；
2. `UpdateCard.check_for_updates` 置空——任何路径的检查都不联网；
3. `pyappify.get_version_list` 置 None——"关于"页不再创建「应用更新」整块卡片。

更新方式不变：只手动下载整包。其余功能与 v3.8.28.08 完全相同。

## v3.8.28.08 — 2026-12-12

**文档与文案修正版，功能与 v3.8.28.07 完全相同**（游戏逻辑、隐蔽层、影子清理均零改动）。

- `cleanup` 手动命令的帮助说明写清了实际语义：默认删「孤儿 + 指向当前安装的旧替身」，
  `--force-orphans` 连认不出归属的孤儿也删（此前写成“只清孤儿”，不准确）。
- 启动器排障提示更正：“影子要占约 700MB” 改为“链接布局几乎不占空间；只有链接建不出来
  退化成真复制时才需要约 700MB”。
- 版本号排序说明更正：单位数修订位时是 `.10` 排到 `.9` 前面（此前写反）。

已在 v3.8.28.07 之上的无需更新，本版只为拿到与仓库文档完全一致的包。

---

## v3.8.28.07 — 2026-12-12

**修好“清旧影子从来没生效过”**，并把版本号改成固定两位修订位（`.00`～`.99`）。

- 之前的 v3.8.28.1～.6 声称能自动清旧影子，但识别条件写死成“`startup.py` + `app.json` +
  `python312.dll` 三者同时存在”，而加载器名按 seed 是六选一的，coco 的影子更从来没有
  `app.json`——结果**任何情况下都认不出影子，一个也删不掉**。现已改成与 seed 无关的结构判断。
- 每次双击启动器：删掉除当前外所有本项目旧影子，旧包还在也删；旧版本下次启动会重建。
- 包里**去掉了打包机的 `seed`**：你第一次启动会生成只属于你这台机器的一套伪装名和影子目录，
  不会带上我的；想沿用原来那套名字，把旧包 `working\stealth.json` 复制到新包同位置再启动即可。
- 只清 OKWW-GB 的；coco-ww-GB 不动；**正在运行的影子会跳过**，并在输出里如实列成
  `cleanup_skipped_running` / `cleanup_failed`，不再假装清干净了。
- 老包改过名（如 `MCWW_v3.8.25.0`）也能认：没有 `owner.txt` 时按路径特征 + 版本线判断；
  两者都对不上、且它指向的安装已经不存在时，再按影子结构指纹认领，确保最早期版本的
  残留影子在换成新包后第一次启动就被清掉。
- 版本号规则：上游发新版 → `.00` 归零；本项目改动 → 递增 `.01`、`.02`……上限 `.99`。
  规则只有一份（`tools/version_rule.py`），CI 会卡住非两位修订位的写法。
- 发版纪律：升级脚本不再自动打 tag；发布脚本要求原样输入 tag 才发，且拒绝非两位修订位的 tag。
- 文档统一：删除“只删孤儿/旧替身”“旧包还在会保留”等过时说法，修掉 README 里自相矛盾的
  版本号与清理说明。

> v3.8.28.1～.6 的“清理旧影子”实际无效，这几个版本只有 v3.8.28.0 的官方同步是真实内容。

---

## v3.8.28.6 — 2026-12-12

把“清旧影子”改成启动器默认行为，不再需要手动命令。

**行为**

- 每次双击 `OKWW-GB 启动.cmd`：建好当前影子后，**删掉除当前外所有本项目旧影子**。
- 旧包目录还在也会删；旧版本下次启动会按自己的 seed 重建影子，不影响使用。
- 只清 OKWW-GB 自己的；coco-ww-GB 的一律不动；正在运行的旧影子因文件占用自动跳过。
- 覆盖安装、解压到新目录，两种更新方式都生效。

**修复**

- 复制型影子（`app` 是真实目录、读不出目标）不再跳过；只要归属明确且不是当前影子就删。

---

## v3.8.28.5 — 2026-12-12

修复自动清理对“复制型影子”的漏判。这是旧影子一直清不掉的真正原因。

**原因**：影子的 `app` 在某些机器上是直接复制（mklink 失败时降级），不是目录联接；
`.2` 读不出它指向哪里，就当成“无法判断”跳过。即使 `owner.txt` 写明是 OKWW-GB、
安装目录已经删了，也不会清。

**修复**：目标读不出来时，只要能确认是本项目（owner，或老影子按版本线 v3.8.x），
且不是当前影子，就删除。正在运行的影子会因宿主 exe 被占用而失败退出，不会删一半。
指向仍在安装的影子仍然保留。

**注意**：自动清理只在启动器启动时执行。删掉旧包目录后，要再启动一次才会清；
不想等就用 `cleanup --purge-others`。

---

## v3.8.28.4 — 2026-12-12

新增“手动清掉除当前外所有旧影子”的命令。游戏逻辑未改。

自动清理只删孤儿和当前安装的旧替身；如果旧版本安装目录还在，它们的影子是“活的”，
会被保留（方便回退），所以看起来“一个都没删”。现在可以显式清：

```
cd ok-ww\data\apps\ok-ww\working
..\python\python.exe -m stealthfw cleanup --purge-others --dry-run   # 先看列表
..\python\python.exe -m stealthfw cleanup --purge-others            # 再删
```

只处理本项目影子；当前影子和其他项目（coco-ww-GB）一律不动；正在运行的会跳过。
旧包下次启动会按自己的 seed 重建自己的影子。

---

## v3.8.28.3 — 2026-12-12

修复“旧包改名成 MCWW 后，旧影子识别不到、一直不删”的问题。游戏逻辑未改。

**原因**：旧影子没有 `owner.txt`，老版本按 `app` 指向的路径里是否含 `OKWW-GB` 判断；
旧包目录叫 `MCWW_v3.8.25.0` 时判断失败，被当成“别的项目”跳过。

**修复**：老影子再按它 `app.json` 里的 `current_version` 版本线辨认（OKWW 是 `v3.x`，
coco-ww-GB 是 `v2.x`）；仍判断不了就继续保留。手动清理新增 `--force-orphans`，
可强制删除所有孤儿（只限孤儿，不动仍在安装的影子）。

---

## v3.8.28.2 — 2026-12-12

补齐影子清理的两个盲区：原地覆盖安装、与 coco-ww-GB 共存。游戏逻辑未改。

**修复**

- **原地覆盖后旧影子不消失**：覆盖安装时路径没变，旧影子不会被当成“孤儿”。现在同时识别
  “`app` 指向当前安装、但不是当前 seed”的**旧替身**，下次启动清掉。删除前先删宿主 exe 等
  文件，正在运行时会失败并原样退出，不会留下半残目录。
- **两个项目可能互删影子**：每个影子目录新增 `owner.txt` 记录所属项目（OKWW-GB /
  coco-ww-GB）。清理只处理 owner 匹配的；老影子没有 owner 时，按 `app` 指向的路径里是否含
  本项目名判断，判断不了就跳过，宁可留着也不误删。

**没改**：指向仍在安装的影子仍然一律不动；seed、启动方式、游戏功能不变。

---

## v3.8.28.1 — 2026-12-12

处理“换包后旧影子永久残留”的问题。游戏逻辑、工坊、配置未改。

**行为变化**

- 启动器每次启动、在核对/修复当前影子之后，会**自动清理孤儿影子**：只删除结构完整
  （`startup.py`、`app.json`、`python312.dll`）且 `app` 联接指向的安装**已经不存在**的目录。
- 指向仍在的安装的影子**一律不动**：旧包还没删、或两个版本并存时，各自的影子继续有效。
- 新增手动命令：`python -m stealthfw cleanup`（加 `--dry-run` 只列出不删）。

**为什么不做“自动抢旧影子”**

新包里的 `stealth.json` 是去 seed 的，本来会生成新影子。可以扫描旧安装并偷它的 seed 复用
同一个影子，但两个版本可能同时在用，抢链接会让先启动的那个指向错目录。因此选择：
默认各用各的影子、旧安装删掉后由清理逻辑收走；想沿用原名/原影子，复制旧
`working\stealth.json` 即可（同 seed 会落到同一路径，启动器自动改指）。

**验证**

- 合成“孤儿影子 / 活影子 / 当前影子”三种情况：只删孤儿，活影子与当前影子保留。
- `cleanup --dry-run` 在本机输出空列表（当前只有一个在用的影子）。
- 隐蔽层自检、启动与关闭复验同 v3.8.28.0。

---

## v3.8.28.0 — 2026-12-12

同步官方 ok-ww **v3.8.28**，修订位归零。游戏逻辑与识别模型保持官方原样，隐蔽层、工坊、用户配置未动。

**官方这次改了什么**

- 新增任务「4.0 前瞻兑换码」：在 2026-12-14 00:00（UTC+8）前显示，自动兑换
  `NEWFEDERATION`、`CHAPTEROFTHEYEAR`、`MECHREADY` 并领取邮件奖励；按账号 UID 记录，
  多账号日常每人执行一次。
- 更新 ok-script 至 3.0.27b1；云游戏改为通过 DevTools 协议直接控制本机 Chrome/Edge，
  不再安装 Playwright 与 Node.js 运行时。
- 安装包精简：OpenCV / OpenVINO 改为只含所需模块的版本。
- 拉海洛方块：奖励弹窗存在时最多再点 4 次关闭。

**本包同步内容**

- 应用代码：新增 4 个文件、变更 42 个文件，并清理 302 个官方包里没有的 `__pycache__`；
  `ok-ww.cmd` 同步到官方新版。
- `config.py` 重新打上 `plugin=True`、去掉 `mirrorchyan_rid`，`version` 归到 `v3.8.28.0`；
  `app.json` 保持 `MANUAL_UPDATE`、`current_version` 同步为 `v3.8.28.0`。
- 官方包根新增 `ok-ww-updater.cmd` / `pyappify-package.json`，本包**刻意不带**：它们会激活
  pyappify 的整包更新链路，覆盖 `config.py` 的本地改动。
- 运行时：`python312.dll` 与官方一致，未替换 python 目录；仅从官方包补入
  `websockets 17.4`（云游戏 DevTools 任务需要，原运行时缺这个库）。
- 隐蔽层双份（运行时 + 部署源）一致；`stealth.json`、工坊、`configs`、`ok_import` 未动。

**验证**

- CI 同等检查：编译通过、`sync_framework --check` 一致、`config.py` 与 `app.json` 版本相同且
  格式为 `v3.8.28.0`、仓库未跟踪运行时/日志/配置、必需文件齐全。
- 隐蔽层自检 11/12（唯一 `elevated` 未提权，按设计为红）。
- 实启动：窗口标题 `Recorder v3.8.28.0 China`，日志 `runtime init v3.8.28.0`，
  新任务已注册，无更新检查记录，无 ERROR/Traceback；关闭窗口 1 秒内正常退出。

---

## v3.8.26.2 — 2026-12-11

文档修订：补齐 v3.8.26.1 漏改的一处，游戏逻辑、隐蔽层与工坊代码均未改动。

**改了什么**

- `docs/DEVLOG.md` 顶部的「当前启动流程」说明里仍写「检测面预检（11 项）」，
  与上轮统一的 12 项不一致；这处是**当前状态描述**（紧跟「当前集成版本」），
  不是带日期的历史记录，故改为 12 项。DEVLOG 其余带日期的 11 项记录按当时事实保留。

**验证**：三块功能完整性体检全部通过 —— 原版 3 个 core 改动逐条对上官方 v3.8.26
release notes；隐蔽层自检 11/12（唯一 `elevated` 红因未提权）；工坊兼容层
`vendored/attached/wrapped` 三态生效、配队 ACL 正常；发行包 SHA256 校验通过。

## v3.8.26.1 — 2026-12-11

文档修订 + 一处死代码清理，游戏逻辑与隐蔽层代码均未改动，`stealthfw` 一行未动。

**改了什么**

- **预检项数改正**：`selfcheck.py` 实测输出 **12 项**（`shadow_ready` 是后来加的），
  但 README、首次使用、PACKAGE、stealth/README 一直写 11 项。全部改为 12；
  开发记录（DEVLOG/GIT-LOG）属历史快照，按当时事实保留不动。
- **卸载说明重写**（首次使用.txt 第七节）：分「临时还原 / 彻底卸载 / 只删影子」三种情况，
  给出影子运行时的确切定位方法（`%LOCALAPPDATA%` 下 5 个父目录名之一 + 8 位十六进制子目录），
  说明它只是目录联接、删了会自动重建。
- **README 首页清理**：维护者升级/发版命令移到 `docs/MAINTENANCE.md`，首页不再展示。
- **修正官方差别表**：官方 ok-ww 一直提供打包好的 setup 与 zip（均自带运行时），
  原文写成「安装器 / 自行配置 Python」不准确。
- **DEVLOG 头部版本**：`v3.8.25.8` → `v3.8.26.1`。
- **NOTICE**：`watchdog.py` 不再标「新增」，说明卡死看门狗已于 v3.8.25.1 移除。
- **run.ps1**：删掉 `elseif (-not $ready)` 死分支（该情况上面已 `exit 4`）。

**验证**：`sync_framework.py --check` 一致；`config.py` 与 `app.json` 版本一致；
复验 12 项预检（仅 `elevated` 在未提权时为红）。

## v3.8.26.0 — 2026-12-11

上游基线升级：ok-ww **v3.8.25 → v3.8.26**，修订位归零。这是本项目第一次跟着官方发版走。

**官方这一版到底改了什么（逐文件核对过，不是照抄更新日志）**

代码只有 3 个文件：

| 文件 | 改动 | 影响谁 |
|---|---|---|
| `ok/device/DeviceManager.py` | 关闭时只注销**由 ok-ww 自己启动**的 Windows 子会话；别的程序（例如 OK-Manager）起的子会话、以及里面跑的游戏，不再被一起结束 | 用云游戏 / 子会话的人 |
| `ok/ui/qt/child_session/child_session_tab.py` | 启动子会话时打一个"是我起的"标记，配合上一条 | 同上 |
| `ok/ui/qt/kit/tabs.py` | 标签栏放不下时用省略号截断、鼠标悬停显示全名，不再把字硬切掉 | 界面观感（英文界面任务筛选标签） |

其余变化都是文档与素材：六份 CHANGELOG、`README.md`（改推荐用 OK-Manager 管理）、新增 `readme/demo.webp` 与 `demo_en.webp` 两张演示图；官方称 `ok-script` 升到 3.0.26（仓库里是 vendored 源码，没有单独的版本号可以本地核对）。

**对本项目的影响**

- 隐蔽层的注入点一个都没挪：`ok.util.win32_window`、日志页、自动更新检查、OpenVINO 遥测、工坊护栏全部照旧，**stealthfw 一行未改**；
- 队伍工坊 1.1.4 未动，日志里 `compatibility` 仍是 `vendored / attached / wrapped`；
- `config.py` 重新打上 `plugin=True`、去掉 `mirrorchyan_rid`，`version` 归到 `v3.8.26.0`；`app.json` 保持 `MANUAL_UPDATE`；
- 升级过程删掉的 299 个文件全是 `__pycache__/*.pyc`（本地编译缓存），没有一个是源码。

**并入完整性（逐文件 sha1 核对官方包，不是看目录）**

官方 `ok-ww/` 下 7344 个文件：7307 个与本机逐字节相同。差的两类都在下面写清楚了：

- `ok-ww.cmd` 以前一直没被升级脚本覆盖，里面还写着 `PYAPPIFY_APP_VERSION=v3.8.23`。
  这次用官方原样覆盖，并把"包根启动脚本"加进升级脚本的同步清单；
- `ok-ww-updater.cmd` 与 `data/apps/ok-ww/pyappify-package.json` **刻意不带**：
  pyappify 认的就是后者，带上等于激活整包更新，跑一次就把 `config.py` 的 `plugin=True` 冲掉。
  现在这两个名字以 `ROOT_SKIP` 常量的形式写在升级脚本里，不再靠"漏"来实现；
- 另有 31 个 `python/Scripts/*.exe` 与 `*.dist-info/RECORD` 体积相同、字节不同：
  差异只在追加 zip 负载的条目时间戳，拆出来比 `__main__.py` 内容完全一致。

**验证**

11 项预检只 `elevated` 红（未提权时按设计如此）；实启动窗口标题 `Recorder v3.8.26.0 China`，
日志 `ok:runtime init v3.8.26.0`，除历史遗留的三个 `custom_teams` 目录权限告警外无 ERROR/Traceback。

## v3.8.25.8 — 2026-12-11

**修一个会让人彻底打不开程序的 bug**：整包改名或搬家后（例如 `D:\MCWW` → `D:\OKWW-GB`），
双击启动器会停在「检查影子运行时」，打印一行 `mklink` 乱码然后 `exit code 1`。
删 `stealth_shadow.txt`、删 `%LOCALAPPDATA%` 里的影子目录都救不回来。

原因是三个问题叠在一起：影子目录里留着指向旧路径的**断链 junction**（`os.path.isdir()`
对断链返回 False，于是代码以为没有旧链接、直接 mklink，撞上 WinError 183）；mklink 的
中文报错被按 UTF-8 解码失败，错误文本变成空白；PowerShell 把 python 的 stderr 当终止性
错误，脚本在兜底逻辑之前就退出了。三个都修了，详见 [docs/DEVLOG.md](docs/DEVLOG.md)。

- **启动器每次启动都会核对影子运行时**：链接断了或指向搬家前的旧路径时当场改指。
  不再需要用户手动去 `%LOCALAPPDATA%` 删目录
- 新增 `python -m stealthfw repair`：只核对/修复影子链接，不重新安装各层；启动器改用它。
  链接都对时它什么都不做（增量约 1 秒）
- 影子「就绪」的判断改为核对**实际指向当前这份安装**，避免搬到新路径后静默拉起旧副本
- 复制模式（mklink 建不出来时）会留一份来源标记，不会每次启动重抄 700 MB
- mklink 的错误信息按控制台代码页解码，失败时能看到中文原文而不是空白
- 启动器彻底失败时打印 4 条排查顺序（杀软 / 中文路径 / 磁盘空间 / 手改过影子目录）并 `exit 4`
- 删除重复的第二套影子构建器 `shadow_copybuild.py`，以及临时补丁安装器
  `apply_fix.ps1` / `安装补丁.cmd`（启动器现在自己会修，不再需要单独装补丁）
- 新增 `tools\sync_framework.py`：把 `stealth\files`（补装用的部署源）与运行中的
  `working\stealthfw` 强制对齐，CI 用 `--check` 卡住漂移。此前部署源已停更：
  缺 `watchdog.py`、`shadow.py` 还是 12-05 的老版本、`stealth.json` 里还留着作者的 seed
  （补装等于装回旧代码，且所有人共用一套伪装名）
- 文档：`README.txt` 改名 `docs/DEVLOG.md`，不再随发行包分发；修正 README 里
  「12 项预检」（实际 11 项）和影子目录位置的错误写法
- 新增 `tools\publish_release.py`：发布说明取 CHANGELOG 对应小节，资产上传后以接口复核；
  README 的维护者流程补上打包 / 打标签 / 发 Release 的完整顺序

## v3.8.25.7 — 2026-12-11

- 修复 README 上的渲染错误：`10~20 秒` 的波浪号在 GitHub 被吞掉，显示成“1020 秒”；
  全部改为短横线（`10–20`）
- 清理旧名残留：PR 模板、CONTRIBUTING、`apply_fix.ps1` 示例路径、升级脚本提示与提交身份
- 升级脚本不再写死 `MCWW <mcww@local>` 身份，改用仓库 git 配置
- 删除失效的 `tools/patch_workshop_mirror.py`（硬编码原作者路径，插件已内置 WorkshopNet）

## v3.8.25.6 — 2026-12-11

- 修复关闭时偶发多等：`bitblt_utils.try_delete_dc` 的 `DeleteDC()` 放进 daemon 线程，
  最多等 0.5 秒，卡住就放弃（原来会一直阻塞到看门狗强杀）
- README 移除“已知问题”段：这类技术限制属于开发文档，改为 `docs/KNOWN-ISSUES.md`
- `stealth.json` 的 seed 保持为空，本地生成的 seed 不再提交

## v3.8.25.5 — 2026-12-10

统一命名，不改变运行逻辑。

- 启动器 `MCWW 启动.cmd` 改名为 `OKWW-GB 启动.cmd`；发行包改名为 `OKWW-GB_v<版本>_share.zip`；
  压缩包内顶层目录同步改为 `OKWW-GB`
- 环境变量 `MCWW_*` 改为 `OKWWGB_*`（`apply_fix.ps1`、`stealth/run.ps1` 同步）
- 升级/打包脚本的备份目录前缀、帮助文本、文档中的路径示例全部对齐
- README 重写为项目主页版本：这是什么、下载与使用、与官方差别、版本规则、已知问题、参与方式

## v3.8.25.4 — 2026-12-10

代码清理与文档一致性，不改变运行行为。

- `stealthfw/watchdog.py`：删除移除看门狗后遗留的 `ctypes` / `faulthandler` 导入；护栏线程
  最多尝试 60 次（约 2 分钟）后自行退出，插件未加载时不再常驻
- 删除队伍的临时目录名改用毫秒时间戳，避免同一秒内重复删除同名目录时撞名
- 文档：统一版本号；说明 `MCWW` 是发行包代号（仓库名为 OKWW-GB）；标注原作者仓库；
  `tools/dump_hang.py` 补充“摘链后 py-spy 认不出进程”的前提说明

## v3.8.25.3 — 2026-12-10

- 许可证文件由 `LICENSE-AGPL-3.0.txt` 改名为 `LICENSE`，便于 GitHub 识别协议
- 首次公开发布：https://github.com/Moore-king/OKWW-GB

## v3.8.25.2 — 2026-12-10

只补授权与文档，不动任何运行逻辑。

- 新增 `LICENSE`：AGPL-3.0 原文（取自工坊插件的 LICENSE.txt，661 行，未改一字）
- 新增 `NOTICE.md`：组件来源与许可证、逐项修改记录、源码提供方式、免责声明
- 说明：本包整体按 AGPL-3.0 分发（内含 ok-ww 与工坊两个 AGPL 组件）

## v3.8.25.1 — 2026-12-10

只做减法，不改任何游戏行为。

- **移除卡死看门狗**：`IsHungAppWindow` + `faulthandler` 那套从未成功捕获（窗口卡死时
  Python 线程同时停住；外部 py-spy 又因 `unlink_modules` 认不出进程）。同时删掉
  `stealth.json` 的 `diagnostics` 整段配置。
- 护栏线程保留但简化：只负责在插件加载后安装两个运行时保护，装完即退出，不再常驻。
- 保留的运行时保护：安全删队伍（实测有效）、任务运行中不替换角色对象。
- 版本号进入 `.1`：说明这是“官方版本不变、本项目改动”的场景。

## v3.8.25.0 — 2026-12-10

首个带完整编号的版本。上游基线 **ok-ww v3.8.25**。

**上游带来的（官方 CHANGELOG）**

- ok-script 3.0.24：RDP 会话下跳过显卡驱动后处理检查并改为异步；修复切换窗口类时 WGC 截图回退的竞态
- 日常任务：重新登录后若仍在副本内，先退出副本再开日常
- 技能冷却 OCR：数字过暗时回退暗色阈值重识别，并修复回退时跨槽位误判

**本项目修复**

| 问题 | 修法 | 位置 |
|---|---|---|
| 删除队伍后界面卡死（F9 暂停后必现） | 删队伍改成同盘 `os.replace` 秒移到 `.trash`，后台线程再删；接口不再等文件系统 | `stealthfw/watchdog.py`（运行时挂到插件） |
| 日志页永远显示“等待 ok-script.log” | 日志页默认路径指向 stealthfw 改过的真实日志名 | `stealthfw/adapters.py` |
| 关闭程序卡 3 秒后被强杀 | OpenVINO GA4 遥测用无超时 `urlopen`，置空其发送函数 | `stealthfw/adapters.py` |
| 中文界面变英文 / About 弹 StandaloneUpdateError | 关掉主窗口启动时的自动更新检查；`configs/ui_config.json` 指定 zh_CN | `stealthfw/adapters.py` + 配置 |
| 桌面/开始菜单反复出现 `AppService*.lnk` | 程序内开关关闭 + 运行时短路 `pyappify.create_shortcut` | `stealthfw/adapters.py` + 配置 |
| 3.8.23 起低权限进程探测静默失效 | `get_exe_by_hwnd` 已搬到 `ok.util.win32_window`，补丁改挂新模块 | `stealthfw/adapters.py` |
| ~~卡死现场无从取证~~ | ~~新增 `IsHungAppWindow` 看门狗~~ —— **v3.8.25.1 已移除**：窗口卡死时该线程一起停住，从未抓到过现场，py-spy 又因摘链认不出进程 | — |
| 任务运行中删/存队伍会替换活角色对象 | 运行中跳过替换，下次开始任务生效 | `stealthfw/watchdog.py` |

**版本与工程**

- 引入 `v<官方版本>.<修订位>` 版本体系，`config.py`、`app.json`、`stealth_launch.cmd`、`ok-ww.cmd` 统一
- `D:\MCWW` 建 git 仓库（本地无远程），tag `v3.8.25.0`；`.gitattributes` 统一换行符
- 升级工具改为「检测到 `.git` 就 commit + tag」，不再生成 83 MB 目录备份
- 分享包改为白名单打包，剔除 `tools/`、`.gitignore`、调试转储等与运行无关的内容
- 新增本日志、`docs/GIT-LOG.md`、`docs/PACKAGE.md`，重写 `首次使用.txt`

---

## 历史（v3.8.25 之前，按时间）

这一时期还没有正式编号，版本号直接跟随官方。

### 2026-12-09 · v3.8.20 → v3.8.23

- 只替换官方程序文件，保留 stealthfw / 工坊 / configs
- 重打 `config.py`：`plugin=True`、去掉新版加的 `mirrorchyan_rid`
- 适配 3.8.23：`get_exe_by_hwnd` 换了模块；新增“关闭启动时自动更新检查”补丁
- 新增 `configs/ui_config.json`（zh_CN）：3.8.23 改为跟随系统语言，本机是英文
- 验证：788 个官方文件里 787 个字节一致，唯一差异是 `config.py`

### 2026-12-09 22:12 · v3.8.23 → v3.8.24

- 官方仅 12 个文件变化，`ok/` 与 python 运行时未动
- 修复升级工具两个 bug：备份被无权限目录打断、忘记复制新包 `app.json` 导致版本号不跳

### 2026-12-10 13:10 · 日志与退出修复

- 日志页跟随改名后的日志文件
- 置空 OpenVINO 遥测发送函数（退出卡死）

### 2026-12-10 14:45 · 删除队伍卡死

- 安全删除（`os.replace` → `.trash` → 后台 rmtree）
- 新增 `tools/dump_hang.py/.cmd` 卡死取证工具（py-spy）

### 2026-12-10 15:05 · v3.8.24 → v3.8.25

- 官方 14 个文件变化（ok-script 3.0.24、WGC 竞态、OCR 暗色回退等）
- 校验 stealthfw 全部注入点，无失效

### 2026-12-10 17:52 · 撤回

- 撤回“切换队伍卡顿”的全部尝试（插件高亮阈值、慢操作计时、事件循环监控）
- 结论：卡顿在编辑器重绘层，不在可安全修复范围内
