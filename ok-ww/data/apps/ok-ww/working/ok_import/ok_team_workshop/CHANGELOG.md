## 1.4.0 — 2027-01-01
- **对齐 coco-ww v4.0.18 队伍数据模型（适配 ok_coco_battle v3.0.7 / OKWW-GB v4.0.5.00）**：工坊的数据主源
  `coco-ww-char-code` 的条目已带 `style`（定位）/`scenes`（场景）/`details`（成员配置），coco-ww 的代码页也
  改了数据格式；工坊这一版把数据层和界面整体跟上：
  - **内置加载器升级到 coco-ww v4.0.18**：替换 `vendor/CustomCharLoader.py`（团队 `details` 校验/导出、
    共享模块 `MacroKit` 导出内联 / 导入折叠、`builtin_copies` 新语义、`axis_switched_off` 等），新增
    `vendor/TeamDetails.py`（场景/定位/成员卡/说明拼装，宿主没有 `src.endgame.characters` 时用内置常量）、
    `vendor/TeamVariants.py`（同一队多份代码的存档库 `configs/custom_team_variants`）、`vendor/MacroKit.py`
    （coco-ww v4.0.18 原件，内联/折叠逐字可比）、`vendor/builtin_code_history.json`（上游摘要 + OKWW-GB
    宿主内置角色摘要）、`vendor/team_details_i18n.py`（队伍配置文案五语言词条）。`TeamCodeCompat` 现在把
    `src.char.TeamDetails` / `CustomCharLoader` / `TeamVariants` 一起装上（宿主没有时用内置副本），
    并校验加载器确实是 v4.0.18 版（缺 `inline_shared_modules` 等直接报错，不静默跑到旧版）。
  - **导入改为存档语义**：`import_archive_as_active`——导入前先把本队原有代码收进 `custom_team_variants`
    存档库（不再直接覆盖丢失），随时可从新加的「存档」下拉换回；删除队伍同时 `forget_active` 清掉生效
    标记，不留悬空存档状态。
  - **新增「存档」下拉 + 删除存档**：编辑区上方显示本队所有存档（第一项是生效中的那份），选一份即切换
    （当前代码先自动收进存档）；删除存档按钮勾选非生效存档批量删除（生效中的删不到）。
  - **导出对话框新增「队伍配置」**：场景（矩阵/深塔/海墟/刷4C/通用）、定位（椰果/进阶/轮椅/海墟上半）、
    三张角色卡（号位、命座、武器：不限/专武/其他+武器名、精炼、共效；漂泊者选形态）和「位置不限」；
    校验后写进 `team.json` 的 `details`，并按 `TeamDetails.compose_description` 拼一份说明写进
    `description`（旧版 coco-ww、工坊网页、自动打本说明解析仍可读）；本队 `team.json` 已有 `details`
    时预填。读取宿主 `team.json` 时保留 `details` 等未识别键，切内置/导入代码不丢定位。
  - **工坊列表与详情用上新字段**：列表新增「定位」列（读 `details.style` 或索引条目上的 `style`；旧条目
    留空），悬停显示场景；搜索支持定位/场景（如「轮椅」「wheelchair」「矩阵」）；双击详情、导入确认、
    队伍信息显示 `details` 富文本卡片（场景/定位/三张角色卡/共效/说明）；`team_details_i18n.py` 词条并入
    `translate_ui` 兜底（中繁日韩西五套）。
  - 导入确认提示改为「导入会替换本队当前的本地代码；原来的代码会先存进存档。」
- **弹窗不再超出屏幕（2027-01-01 23:22 / 23:41 两次维护者反馈）**：
  - `TranslatedDialog(scroll_body=True)` 把内容型弹窗（配置详情 / 导入 / 队伍信息 / 导出 / 删除存档 / 建队）
    的**整个正文**放进整页滚动区：标题和按钮固定，`_fit()` 按窗口可用高度（且不超过窗口高度 78%）
    动态限高并出竖向滚动条——内容再长、窗口再矮，弹窗都不会超出窗口把下半截和按钮一起截掉。
  - 修掉**双击工坊行的「配置详情」弹窗**（23:41 反馈「整个配置详情很长，根本看不到下面的」）：此前只给
    导入/队伍信息/导出做了局部滚动，配置详情仍把字段+整张配置卡+说明框直接摊进面板，长配置撑出屏幕且
    没有滚动条。现在字段/配置卡/说明统一在整页滚动区里可滚，底部按钮始终看得见。
  - 配置卡片不再套内层小滚动框（避免内外两层滚动条），有配置卡时不再重复显示同一份说明文本框（旧包
    没有 details 才显示 220/260px 内部滚动说明框）；导出表单同样整页滚动，不再用固定 620px 上限。
  - 探针实测（932px 长配置内容）：1080p 面板 842 高（上限 78% 窗口，可滚）、720p 561 高、620p 483 高、
    480p 374 高，各尺寸面板底边均在窗口内、按钮可点、滚动条可滚到底；导入/队伍信息/导出/删除存档/建队
    同法限高。
- **工坊筛选/搜索**：工坊弹窗第二行新增「定位」「场景」筛选下拉（可与角色/搜索组合，全部/椰果/进阶/轮椅/
  海墟上半；矩阵/深塔/海墟/刷4C/通用）；「队伍工坊」左侧队伍列表上方加搜索框（队名/角色名/定位/场景均可搜），
  本队 `team.json` 带定位时队名后显示「· 轮椅」等标记。
- 单测：新增 `tests/test_workshop_coco_ww418.py`（内置模块与 v4.0.18 同 API / 带 details 导出 +
  切代码模式保留 details / `from src.combat.MacroKit import` 导出内联导入折叠往返 / 导入存档、切存档、
  删存档、删队清白 / 导出对话框收配置并校验 / 工坊列表定位列、定位/场景筛选 / 整页滚动与高度限制）；
  rev3 新增 2 项（配置详情弹窗 1100x620 小窗口下可滚到底、面板不越界、窗口变矮后重新限高；导入/队伍
  信息/导出在 1280x720 下全部不超出窗口）；`test_workshop_dialog_width` 列数断言 6→7；工坊测试合计
  **30 项**（precheck 18 / dialog_width 3 / coco_ww418 9）。

## 1.3.1 — 2026-12-26
- **修复「队伍创意工坊」弹窗过窄（群友反馈：只显示 队伍/描述/作者 三列，其余列被挤进横向滚动条）**：
  宿主 `Dialog._fit()` 在 `open()` 时按 `self._width` 重设面板宽度，`WorkshopDialog` 原先只调
  `panel.setFixedWidth(1100)` 会被重置回默认 440。现在 `TranslatedDialog(parent, width=...)` 把宽度交给
  `Dialog.__init__`：工坊弹窗 1100 宽（六列 队伍/描述/作者/版本/修改时间/操作，对齐 OK-WW 版布局），
  导出 520 / 导入 560 / 队伍信息 560 / 配置详情 560 同法修正；切换代码时的三按钮确认框改设 `box._width`。
- 单测新增 `tests/test_workshop_dialog_width.py` 3 项（工坊弹窗 `open()` 后 1100 且 6 列；其它弹窗保留各自宽度；
  普通 `TranslatedDialog` 仍 440）。

## 1.3.0 — 2026-12-26
- **预检补静态属性检查（`TeamCodePrecheck.static_self_attribute_issues`）**：不执行代码，用 AST 检查
  宏里读取的 `self.<属性/方法>` 是否在类内或任一基类（`BaseChar` / 原生角色 / `MacroKit` 等）里
  存在——旧宏调用已改名或删除的基类成员（`AttributeError: ... has no attribute ...`）只在实战
  perform 走到那行才触发，加载器干跑拦不住。类体常量/方法/属性、`self.x = ...` 赋值、基类源码里
  的实例属性与类成员均算已定义；`setattr(self, ...)` / `self.__dict__` / `__getattr__` 等动态属性
  按已定义处理（宁可漏报不误报）；问题按 `角色.py: 静态检查：第 N 行读取了未定义的 self.x ...`
  列出，每角色最多 8 条，只让用户确认「仍然导入 / 取消」不阻断；静态检查自身异常记 `static_error`
  不拦导入。用 `coco-ww-GB/configs/custom_teams` 31 支真实队伍（186 py）实测零误报。
- 单测 `tests/test_team_precheck.py` 10 → **18 项**（新增未定义属性/已定义属性与基类辅助方法/
  动态属性/`__getattr__` 跳过/类内缺方法/属性与基类实例属性/去重/静态检查异常不拦导入）。

## 1.2.9 — 2026-12-26
- **导入前用 COCO 引擎干跑校验（主动拦截，不等开打才报错）**：新增 `TeamCodePrecheck.py`，
  工坊页导入队伍（工坊下载或本地 zip）在确认导入前，把 3 个角色代码按 coco 引擎真实加载路径
  试加载一遍（`rewrite_team_code_imports` 把 `src` 改写为 `coco_src` + 类名与
  `coco_src.char.BaseChar` 继承校验，不写 `custom_teams`、不进引擎缓存）；发现语法错、
  import 不存在的 coco 模块/角色、类名不对、继承错、角色不在 COCO 引擎角色表等问题时，
  列出 `角色.py: 错误` 并询问「仍然导入 / 取消」；`ok_coco_battle` 未加载时跳过预检不拦导入。
  说明：预检覆盖导入期错误；只在实战运行期才触发的属性/方法调用错误拦不住（仍由引擎日志暴露）。
- 单测 `tests/test_team_precheck.py` 10 项（通过/语法/类名/继承/缺模块/未知角色/空代码/
  多条问题/跳过/默认成员列表）。

## 1.2.8 — 2026-12-26
- **配合自动战斗 / 刷 4C 改由 COCO 引擎执行（OKWW-GB v4.0.1.13 + ok_coco_battle v3.0.0）**：
  `TeamCodeCompat.install()` 默认不再把导入的队伍代码注入宿主 ok-ww 的战斗任务
  （`hooks=False`）。ok-ww 原生角色与 coco 队伍宏接口不同，注入后宿主任务会报
  `AttributeError`（如 Anna 的 `ember_ready`）或跑乱轴；现在战斗统一由 ok_coco_battle
  的 coco 引擎任务加载队伍代码，宿主任务只用内置角色。工坊页自身的读写/校验/切换
  状态所需的 loader 与 helper 保持不变。
- 自动打本（coco 引擎的自动战斗 / 刷 4C / 深塔 / 矩阵 / 海墟）读取 `configs/custom_teams`
  下的队伍代码不受影响：工坊继续负责浏览 / 导入导出 / 编辑 / 切换内置与导入代码。

## 1.2.7 — 2026-12-25
- **下载地址兜底与 ok_coco_battle 对齐**：工坊页导入工坊队伍时，对索引里残留的旧服务器地址
  `okwwcharcode.ok-script.com` 正确映射到主源 raw 仓库完整路径（原实现只换域名、保留
  `/codes/...`，缺仓库/分支前缀会 404）；并同时尝试 `rawUrl`、`downloadUrl` 与主源
  `codes/<文件名>` 兜底，支持镜像加速与仓库变体（旧 ok-oldking 仓库换社区快照），
  与自动打本「下载要用的轴」采用同一套下载策略。

## 1.2.6 — 2026-12-24
- **与 ok_coco_battle 插件共用队伍数据的兼容修复**：`vendor/CustomCharLoader.py` 的
  `set_team_code_mode` 切代码模式时清掉 `team.json` 里的 `builtin_copies`
  （coco-ww v2.0.10 加载器记录的内置代码副本摘要）。工坊切模式会改写代码文件，
  旧摘要过期会让 coco 侧把刚切回内置的代码误判成手改过的自定义代码。

## 1.2.5 — 2026-12-24
- **修复新角色在工坊里显示英文/拼音**（如 Anna / Lily / Qingxiao / Suoming）：这些角色的
  中文译名在宿主 ok-ww 的翻译表里缺失，插件中文（zh_CN / zh_TW）回退表补上官方译名
  —— 安娜 / 莉莉 / 清宵 / 锁暝（繁中：鎖暝），角色筛选、队伍名、提示文案统一显示中文名；
- **数据源确认与文档更新**：主源仍为 coco-ww-char-code，实时拉取 + 12 小时缓存，
  实测已随上游更新到 56 队 / 80 码（2026-12-24）；
- **内置副本对齐**：把宿主内置版已有的字节码兼容检测（TeamCodeCompat）等改动同步回插件仓。

## 1.2.4 — 2026-12-14
- **移除 1.2.3 的工坊内部开关**（页签顶部"停用工坊"按钮 + 停用卡片 +
  settings.json 开关）：与宿主插件管理页的 启用/停用 开关重复，且改开关
  需重启生效的设计体验差（维护者否决该设计）。工坊回归 v1.2.2 行为：
  随宿主加载，启停统一走宿主插件管理页（即时生效，无需重启）；
- 删除 workshop_settings.py，不再读写 settings.json 的 workshop_enabled。
## 1.2.3 — 2026-12-14
- **新增工坊开关**：插件目录 settings.json 的 workshop_enabled 字段（默认开启）；
  关闭时兼容层不挂载、页签只渲染开关卡片、队伍数据不加载——宿主保持原版行为；
  启用态页签提供"停用工坊"按钮，停用态提供"启用"按钮，改完重启生效；
- 其余与 1.2.2 相同。

## 1.2.2 — 2026-12-13

- 修复 1.2.1 的「首次点击工坊不弹窗」：后台加载完成改用 **Signal 回主线程**
  （QTimer.singleShot 在无事件循环的线程里不可靠）；
- 加载提示改为中文；
- **移除「更新插件」入口**（维护者决定）：插件随 OKWW-GB 发行包内置更新
  （v3.8.30.05+），不再单独更新，避免版本混乱。

## 1.2.1 — 2026-12-13

**修复：点开「工坊」界面卡死/未响应**（1.2.0 实测）。1.2.0 把单源竞速改成
三源**串行**循环，主线程被堵 3 倍时间。现在：

- 三个索引源**并发**请求（总耗时 ≈ 单源，实测 9.7s 合并 88 条）；
- 「工坊」按钮改为**后台线程加载**：点击立即提示"正在加载"，取完自动弹窗，
  期间界面完全可响应；
- 合并结果写缓存（12 小时），缓存期内点开毫秒级直出。

# 更新记录

## 1.1.4 — 2026-12-01

- 「更新插件」不再被 GitHub 匿名 API 限流卡死：遇到 403/429 时改读 `releases.atom` 与
  `releases/expanded_assets/<tag>`（普通网页，不占每 IP 每小时 60 次的 API 配额）来找最新版本
  和资产名，找到更新后照常下载、合并兼容层并暂存。
- 仍无法判定时，提示从 `403 Client Error: rate limit exceeded ...` 改为「GitHub 接口限流，
  约 N 分钟后恢复；也可以手动下载 <releases 链接>」，N 取自 `x-ratelimit-reset` 响应头。

## 1.1.3 — 2026-12-01

- 修复 1.1.2 中左侧按钮区和状态提示显示英文的问题：`CharacterCodeTab` 的 `tr()` 现在走
  `translate_ui()`，与弹窗一致；漏翻的 50 条文案补齐到 zh_CN / zh_TW / ja_JP / ko_KR / es_ES
  五套回退表（每套扩到 103 条），`Create Team`、`Teams`、`Workshop`、`Import Team`、
  `Unsaved changes` 等不再回落到英文。
- 回退表的语言匹配改为先精确匹配再按语言回退：zh_HK / zh_MO / zh_TW 用繁体表，其余 zh 用简体表，
  不再出现繁体界面拿到简体词条的情况。
- 查表时对 `message.strip()` 兜底，修掉两处跨行拼接多带一个空格、导致中文词条失效的提示文案。
- 「Ask AI」复制的提示词固定为英文，避免模型把代码注释也改成中文（按钮与提示本身照常翻译）。
- 打包时在 zip 内加一层与 `manifest.json` 的 `file_name` 同名的 `ok_team_workshop/` 目录，
  解压到 `working\ok_import` 即得到宿主要求的目录名；此前按 zip 文件名解压会得到连字符目录名，
  宿主 `scan_import_folders()` 会静默跳过插件。
- `scripts/build.py` 增加翻译覆盖率检查：页面里出现的 UI 文案缺少任一语言词条时构建失败，避免再漏翻。

## 1.1.2 — 2026-11-20

- 新增 `TeamCodeCompat.py`：自动补齐 OK-WW v3.8.4+ 移除的 `src.char.CustomCharLoader`、`CharFactory.apply_team_char_classes` 和 `BaseCombatTask.load_chars()` 中的调用，并内置 `vendor/CustomCharLoader.py` 作为兜底；导入代码从每场战斗开始就生效，不再只对当前任务生效一次。
- 新增 `WorkshopExtras.py`：队伍工坊左侧加入「更新插件」按钮，直接检查 GitHub Release、下载并把兼容层合并进新包，再交给主程序暂存，重启 OK-WW 生效；不再依赖 v3.8.4 起隐藏的 Plugins 页。
- 打包流程与 README/NOTICE 同步更新，说明兼容层与插件内更新方式。

## 1.1.1 — 2026-11-17

- README 增加工坊列表和角色代码编辑两张界面截图，并随插件包一起分发。

## 1.1.0 — 2026-11-17

- 原 `ok-oldking/ok-ww-char-code` 仓库与 CDN 下线后，工坊索引改读社区抢救镜像。
- 增加多源回退：主镜像失败时自动尝试备用镜像。
- 所有数据源都不可用时明确报错，不再静默显示 0 个配置。
- 「上传队伍」改为打开镜像仓库；更新 README 说明数据源现状。

## 1.0.0 — 2026-11-04

- 将旧版角色代码和工坊界面封装为插件自定义页面。
- 改用 GitHub raw 配队索引和 ZIP 直链。
- 保留配队预览导入、编辑、导出和内置/导入切换功能。
- 添加可复现打包、校验文件与 GitHub Release 工作流。
