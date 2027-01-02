# NOTICE — OKWW-GB 的来源、修改与授权

本整合包（下称“本包”）不是独立作品，由下列组件组合而成。分发本包时，请连同本文件与
`LICENSE` 一并保留。

## 一、组成与版权

| 组件 | 来源 | 许可证 | 说明 |
|---|---|---|---|
| ok-ww 本体 | https://github.com/ok-oldking/ok-wuthering-waves | AGPL-3.0 | 基线版本 v4.0.7 |
| stealth 隐蔽层 | https://github.com/luisy686/OKWW-GB（原作者仓库） | 原作者未声明许可证 | 影子运行时、进程/窗口/输入/痕迹处理（本项目持续维护） |
| 队伍工坊插件 | https://github.com/Moore-king/ok-team-workshop-GB（基于 Ryshcyn/ok-team-workshop 1.1.4） | AGPL-3.0 | 随包版本 1.4.1（无自更新入口） |
| ok_coco_battle 插件 | https://github.com/Moore-king/ok_coco_battle（基于 xiancil/ok_coco_battle 1.1.0） | AGPL-3.0 | 随包版本 3.0.8（coco_src 命名空间） |
| ok-cube-duel 插件 | https://github.com/Ryshcyn/ok-cube-duel | MIT | 随包版本 1.2.6（适配版：移除插件自更新；OKWW-GB 规则补丁 rev1；与官方方块对决任务互斥） |
| ok-cloud-pointer-lock 插件 | https://github.com/Ryshcyn/ok-cloud-pointer-lock | MIT | 随包版本 1.0.0（适配版：移除插件自更新、默认关闭） |
| ok-darts 插件 | https://github.com/Ryshcyn/ok-darts | MIT | 随包版本 1.0.3（适配版：云鸣潮后台移动改为公开鼠标接口、默认关闭） |
| 本项目的集成与修复 | https://github.com/Moore-king/OKWW-GB | AGPL-3.0 | 集成、已登记的上游文件补丁、运行时补丁、配置与文档 |

因整体包含 AGPL-3.0 代码，**本包整体按 AGPL-3.0 分发**。`python/` 目录是 CPython 运行时，
按 PSF 许可证分发，不属于本项目的 AGPL 范围。内置的 ok-cube-duel / ok-cloud-pointer-lock / ok-darts 为 MIT 许可（Copyright (c) 2026 Ryshcyn），随包保留各自 `LICENSE`。

相对官方 ok-ww v4.0.7 的改动分三层：①已登记的上游文件补丁（22 个文件；另有 1 条保留记录 GalGameTask.py，manifest 共 23 条，逐条列于仓库
`docs/OKWWGB-vs-upstream.md` 与 `tools/host_patches/manifest.json`，升级脚本自动重打；
含刷 4C 首领传送修复 `src/task/FarmEchoTask.py` / `src/task/BookSelect.py`（按 Boss 名选择、
「限时提前开放」提示确认与直达副本）、版本行与插件开关、插件停用过滤、侧栏宽度等）；
②本项目自带/替换文件（`BossBook.py`、`BookSelect.py`、`GalGameTask.py`、`stealthfw/`
隐蔽层、启动器与文档）；③内置插件（工坊 1.4.1、ok_coco_battle 3.0.8、ok-cube-duel 1.2.6 规则补丁 rev1、ok-cloud-pointer-lock 1.0.0、ok-darts 1.0.3；均不含自更新入口，只随整包更新）。
识别模型与其余游戏逻辑保持上游原样。

## 二、修改记录（相对官方 ok-ww v4.0.7）

改动时间：2026-12-09 至 2027-01-02。完整逐文件清单与哈希见仓库
`docs/OKWWGB-vs-upstream.md`、`tools/host_patches/manifest.json`；版本历史见 `CHANGELOG.md`。

1. 已登记的上游文件补丁（22 个文件，`tools/host_patches/` 升级自动重打）：
   - `config.py`：`'plugin': True`、删除 `'mirrorchyan_rid'`、版本号 `v4.0.7.NN`、设置页/配置组适配；
   - `i18n/zh_CN/LC_MESSAGES/ok.po` / `ok.mo`：中文化（872 条含 header，含 GB 自有提示与插件页/侧边栏文案）；
   - `ok/core/plugins.py`、`ok/ui/qt/plugins/PluginTab.py`：插件启停开关与配置持久化、战斗提供者注册表；插件页＝左侧插件列表 + 右侧操作条（停用/启用、从侧边栏收起/显示、打开独立页面、取消待生效、删除；不内嵌设置详情、不含任何更新检查或更新入口——插件只随整包更新）、手动侧边栏收纳（默认全部保留侧边栏，`configs/plugin_nav.json`）；
   - `ok/core/task_manager.py`：已停用插件重启后不再加载、战斗提供者任务替换/还原；
   - `ok/ui/qt/tasks/tasks_page.py`：插件任务页不列重复的插件名分组页签；
   - `ok/ui/qt/kit/navigation.py`：左侧导航栏折叠宽度 48px 居中；栏目右键移动（上移/下移/移动到分组/重置布局，`configs/nav_layout.json`）、空分组自动隐藏；
   - `ok/ui/qt/MainWindow.py`、`ok/ui/qt/plugins/imported_tabs.py`：侧边栏「原版运行 / 插件运行」分组与布局记忆、插件页面归入插件运行分组；
   - `ok/core/start_controller.py`、`ok/util/GlobalConfig.py`：自动启动游戏门禁与默认值；
   - `pyappify/package_apply.py`、`pyappify/package_range.py`：更新器适配多层外壳/根级文件、
     向独立更新窗口报告阶段/文件进度与失败回滚结果、增量下载进度回调；
   - `ok/ui/qt/shell/connection.py`：浏览器串流设备选项中文标签；
   - `src/task/FarmEchoTask.py`、`src/task/GalGameTask.py`：按 Boss 名选择与「限时提前开放」
     提示确认/直达副本修复、游戏后任务保留；
   - `src/task/AutoPickTask.py`、`src/task/BaseCombatTask.py`、`src/task/DailyTask.py`：coco 战斗任务接管后，
     按类查 `AutoCombatTask` / `FarmEchoTask` 取不到时按类名兜底（自动拾取不再被自动关闭、每日任务附加刷 4C 可用）；
   - `ok/util/GlobalConfig.py`：启动建 Basic Options 时保留已保存的插件键（悬浮按键框/位置等重启不再被重置）；
   - `ok/ui/qt/about/AboutTab.py`、`config.py` 等：关于页链接与相关项目（括号标注：官方原版 / 本项目插件 / 插件上游 / 工坊上游 / 第三方插件 / 插件开发指南）、版本行等。
2. 本项目自带/替换文件：`src/task/BossBook.py`、`src/task/BookSelect.py`（按名字选 Boss）、
   `working/stealthfw/`（隐蔽层与独立更新窗口，25 个 py，运行时修补进程/窗口/输入/痕迹）、
   包根启动器/一键更新器/文档、`pyappify-package.json`（打包时生成）。
3. 内置插件：`ok_import/ok_team_workshop/`（v1.4.1 rev2，16 文件，已移除自更新模块；vendor/ 内含 coco-ww v4.0.19 的
   CustomCharLoader/TeamDetails/TeamVariants/MacroKit/team_details_i18n 与 builtin_code_history，AGPL-3.0）、
   `ok_import/ok_coco_battle/`（v3.0.8，176 文件），与各自独立仓库逐文件一致（工坊与 coco 插件同源上游 coco-ww v4.0.19：
   定位「刷4C」/场景 code_scenes、队伍配置 details/定位、存档库 custom_team_variants）；工坊角色特性参考图 51 张（`working/assets/images/`，源自 coco-ww）；
   第三方内置插件（上游 Ryshcyn，MIT 许可，随包保留各自 `LICENSE`，适配版移除插件自更新）：
   `ok_import/ok_cube_duel/`（ok-cube-duel v1.2.6 = 上游 v1.2.5 + OKWW-GB 规则补丁 rev1，42 文件，命运博弈战斗内自动对局，默认关；与官方原生「方块对决·命运博弈」任务互斥——开启一个自动停用另一个；插件页描述注明二选一的分工）、
   `ok_import/ok_cloud_pointer_lock/`（ok-cloud-pointer-lock v1.0.0，4 文件，云鸣潮视角锁，默认关）、
   `ok_import/ok_darts/`（ok-darts v1.0.3，8 文件，飞镖台·旧伊甸自动对局，默认关）。
4. `app.json`：`update_method` 与版本号同步；更新源指向本仓库与 CNB / AtomGit 镜像。
5. 运行时：`python/` 为 CPython 3.12 + 依赖库（按官方 v4.0.7 补齐所需库）；不含 pip 的
   `distlib/t32.exe`、`w32.exe`（Defender 长期误报，运行时不使用）。

除上述文件外，其余 ok-ww 文件为官方 v4.0.7 原件。隐蔽层机制（identity / input / window /
artifacts / capture / proc）在本项目内继续维护，最新改动见 CHANGELOG。

## 三、对应源码

- **源码随包提供**：ok-ww 与队伍工坊插件均为 Python 源文件（`.py`），属 AGPL 定义的首选
  修改形式，可直接阅读与修改；本项目的新增部分（补丁、脚本、文档）同样以源码形式随包提供。
- 完整的版本历史与逐次改动见 `CHANGELOG.md` 与 `docs/GIT-LOG.md`。
- 公开仓库地址：https://github.com/Moore-king/OKWW-GB

## 四、免责

本包为非官方整合版，与 ok-ww 作者、stealth 层作者、队伍工坊插件作者均无隶属关系，未获其
背书。使用自动化工具可能违反游戏服务条款并导致账号处罚，风险自负。本包按“现状”提供，
不附带任何明示或暗示的担保。
