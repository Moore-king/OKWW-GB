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
