> **2026-12-24 v4.0.1 刷新**：已同步 ok-ww v4.0.1（v4.0.1.00）；取消加密发行，新增自有文件
> `src/task/BossBook.py`、`src/task/BookSelect.py`（保护），宿主补丁新增 `src/task/FarmEchoTask.py`
> （刷4C Boss 传送按实际行扫描修复），移除加密专用的 OnnxYolo8Detect/OpenVinoYolo8Detect/
> EditTaskTab 三条补丁，GalGameTask 转为保护保留文件（上游 3.8.39 已移除）——以
> `tools/host_patches/manifest.json` 实际条目为准。

# okwwgb 对原版 ok-ww 的改动总账

> 基线：官方 `ok-ww-win32-China-full-v3.8.36.zip`（**2026-12-20 同步**；本机 Downloads 下有副本）。
> 本项目版本：v3.8.36.00；官方版本不变、只加本项目改动，修订位从 .00 累加。
> **2026-12-20 v3.8.36 同步：宿主补丁 4 条人工移植（config.py/start_controller/ok.po/ok.mo），
> 移植全部通过 base 重建反向剥离 sha1 吻合 + 双向 diff 零丢失验证；其余 8 条自动重打。**
> 生成方式：对官方 zip 内 `ok-ww/data/apps/ok-ww/working/` 与本地 working/ 逐文件比对
> （sha1 先做 CRLF→LF 归一，避免行尾假差异）。
> **2026-12-18 首测（对官方 zip）：CHANGED 11 / OURS-ONLY 74 / 上游缺失 0。**
> **2026-12-19 复核（GitHub trees API 对 v3.8.31 仓库 885 blob + 官方 zip 双源）：**
> 对上游**仓库**的真差异收敛为 3 个（config.py / ok.po / ok.mo，均已登记 host_patches）；
> `.gitignore`、`requirements.txt` 只与仓库形态不同（打包态文件，与官方 zip 一致，
> 见下文"仓库形态 vs 发行形态"）；src/char ×7 为纯行尾假差异（LF 归一后逐字节一致，
> 已二次实测）；ok_templates 为上游仓库级资产（185 条目），发行形态本就不带。
>
> 本文件是"改了上游什么"的权威清单。任何一次 `upgrade_from_zip.py --apply` 之后，
> 都必须按本表逐项核对，确认改动没有被上游覆盖。与 `开发者工作流程.md` §17、§3 配套。
> **hash 口径：manifest 的 base_sha1/patched_sha1 一律 LF 归一（`norm_sha`），
> 2026-12-19 全表复核 = 官方 zip 归一口径逐条吻合。**

---

## 1. 总览表

| 类别 | 数量 | 位置 | 同步保护机制 | 风险 |
|---|---|---|---|---|
| 宿主原文件改动 | 12 文件 | `tools/host_patches/`（manifest + files/ 副本） | 已登记，`upgrade_from_zip` 自动重打；官方动同文件则 exit(3) 人工移植 | 低（有登记表） |
| stealthfw 自有层 | 19 个 py | `working/stealthfw/` | PRESERVE 名单，升级天然保留 | 低 |
| 头像资源 | 73 png | `working/assets/char_heads/`（含 cards/、variants/） | `PROTECTED_SUBPATHS` 前缀保护，上游整删也不带走 | 中（曾因缺保护全灰） |
| 首页背景 | 1 jpg | `working/assets/home_background.jpg` | `PROTECTED_SUBPATHS` 保护（2026-12-20 加入，v3.8.36 同步预览实证不保护会被删） | 低 |
| 内置插件 | ok_coco_battle 126 文件 / 工坊 16 文件 | `working/ok_import/` | PRESERVE + 插件仓两步同步（见主手册 §13/§13b） | 中 |
| 根级文件 | 9 项 | 包根 | root_files 登记 + 启动器启动对账自愈 | 低 |
| tools 脚本 | 15 个 py | `tools/` | 不进发行包，随仓库走 | 低 |
| 文档 | 15 个（含本文件） | `docs/` | 不进包；发布正文只用 `docs/release-notes/<tag>.md` | 低 |

---

## 2. 宿主原文件改动（12 条，已登记）

登记表：`tools/host_patches/manifest.json`，每条含 `base_sha1`（官方发行 zip 内容
**LF 归一**哈希）、`patched_sha1`（本地改动版 **LF 归一**哈希）、改动后副本
`tools/host_patches/files/<path>`。

| # | 路径 | 改动内容 |
|---|---|---|
| 1 | `ok/core/plugins.py` | 插件启停开关：plugin_enabled/set_plugin_enabled/read_plugin_switches/forget_plugin_modules，持久化 configs/plugin_switches.json |
| 2 | `ok/core/task_manager.py` | load_imported_tasks 跳过停用插件；load_import_folder 自动恢复启用 |
| 3 | `ok/ui/qt/kit/navigation.py` | 左侧导航栏加宽 COMPACT_WIDTH 60 → 78 |
| 4 | `ok/ui/qt/plugins/PluginTab.py` | 插件管理页每卡片加 启用/停用 按钮，toggle_plugin |
| 5 | `ok/core/start_controller.py` | 自动启动游戏门禁 _may_launch_game：关闭时游戏未运行则不代启、提示手动；任务运行中 start_device 重启路径不受影响 |
| 6 | `i18n/zh_CN/LC_MESSAGES/ok.po` | gettext 文案：Auto Start Game → 自动启动游戏；新增"游戏未运行，请先手动启动游戏" |
| 7 | `i18n/zh_CN/LC_MESSAGES/ok.mo` | ok.po 的编译产物（自写 GNU mo 编译器重建，686 条，gettext 回读校验 PASS） |
| 8 | `ok/util/GlobalConfig.py` | Auto Start Game When App Starts 默认 False→True（维护者 2026-12-16 要求） |
| 9 | `pyappify/package_apply.py` | 更新机制：_is_package_file/_top_folder 支持两级顶层；_root_writes；apply 写 root_files + 旧根级删除；成功后推进 app.json current_version；已并入上游 .31 新功能 |
| 10 | `pyappify/package_range.py` | 增量更新：变更的 root_files 并入增量包；版本校验改用上游 .31 原生 validate_identity |
| 11 | `config.py` | 见 §3（2026-12-19 补登记；此前长期未登记，属存量缺口已闭合） |
| 12 | `ok/ui/qt/shell/connection.py` | browser 设备的截图/交互选项显示中文友好标签：浏览器串流抓帧(WebRTC) / 浏览器串流键鼠(CDP)（原为生硬的 Browser Capture/BrowserInteraction）；与官方 zip 基线血缘已验证（改动前内容归一后与官方一致） |

**历史上曾误登记后移除（2026-12-19）**：`.gitignore`、`requirements.txt`——与官方
发行 zip 内容本就一致（见下节），base==patched，登记无意义，已删条目与 files 副本。

### 仓库形态 vs 发行形态（审计易混点）

对上游 **GitHub 仓库**做 blob 审计时，`.gitignore`（仓库 1033B vs 打包态 93B）和
`requirements.txt`（仓库含 ok-script/pyappify 两行依赖 vs 打包态已剔除）会显示为
"改动"——这不是本项目改动，是官方打包流程自身的差异（官方 zip 里这两个文件就是
打包态，我们的 working/ 与官方 zip 一致）。upgrade_from_zip 以官方 zip 为基线，
这两个文件不会同步冲突。**不要**把它们登记进 host_patches。

---

## 3. config.py 自有改动（第 11 条宿主补丁，2026-12-19 起已登记）

官方版 335 行 → 本地约 600 行（随版本演进）。逐段内容：

| 段 | 内容 | 同步保护 |
|---|---|---|
| version | `version = "v3.8.31.51"`（随版本 bump） | host_patches 整文件重打（patched_sha1 随每次改动刷新） |
| 游戏路径自动发现 | 官方原有，未改 | — |
| **Moonlight 串流模式整段** | MOONLIGHT_EXE(S) 双名单、MOONLIGHT_CONFIG_NAME/DEFAULTS、`_moonlight_config`、`_find_moonlight_exe` 四级查找、`moonlight_config_option`（**页面已标注【未完善·默认停用】**，5 字段帮助文本标【当前无效】） | 同上 |
| **浏览器串流(云玩加) GUI 配置页** | BROWSER_STREAM_CONFIG_NAME/DEFAULTS（云玩加共享链接、页面加载超时秒）、`_browser_stream_config`、`browser_stream_config_option`（show_at_tab；值持久化 configs/浏览器串流(云玩加).json） | 同上 |
| 全局配置注册 | `global_configs` 加 moonlight/browser_stream 两个 config option | 同上 |
| plugin | `'plugin': True` | 同上 |
| **windows 配置双分支** | 串流分支（Moonlight 时代遗留，随适配层停用暂不生效）/官方原分支 | 同上 |

基线哈希（LF 归一）：官方 `b3f5a377a3b8f32a562b9b1e3c21c0889543a12c`。
**历史教训（2026-12-19 修正）**：首次登记时误用了 GitHub 仓库根的 config.py 算 base
（仓库根文件 ≠ 发行 zip 内 working/config.py，内容不同），且用了原始字节 sha1 而非
归一口径——两处都会让下次同步时 reapply 误报"官方改动"。已按官方 zip 归一口径修正，
并用旧 10 条全表复核验证了口径。

---

## 4. stealthfw 自有层（19 个 py，PRESERVE 天然保留）

`working/stealthfw/`：`__init__.py`、`__main__.py`、`adapters.py`、`artifact_guard.py`、
`backends.py`、`browser_stream.py`、`capture_guard.py`、`cli.py`、`identity.py`、
`input_guard.py`、`moonlight_stream.py`、`naming.py`、`native.py`、`proc_guard.py`、
`selfcheck.py`、`shadow.py`、`verres.py`、`watchdog.py`、`win_guard.py`。

### moonlight_stream.py（v3.8.31.50，**补丁默认停用——未完善，留给后来人**）

5 个 patch（定义与卸载链完整保留；`adapters.apply()` 里 4 个条目已注释，
取消注释即可复活，装卸幂等）。失败复盘见 docs/moonlight-streaming.md 末尾：
方案级死结 = Pynput 必须占用真实前台 + VM 抓帧链路问题。
- `patch_moonlight_stream`：Pynput 按压≥40ms + 移动沉降 + 按键释放看护线程。
- `patch_start_gate`：F9/启动闸门在串流模式放行。
- `patch_dm_find_hwnd`：自建 EnumWindows 枚举 + `_moonlight_bounds()` 四级兜底。
- `patch_live_window_switch`：下拉常驻 pc_moonlight 项，点选即切。
- `patch_wgc_win10`：Win10 区间 COM 探测放行 WGC（实验性）。

### browser_stream.py（v3.8.31.51 新增；**2026-12-20 起默认停用**——维护者决定，代码保留待未来维护，处理同 moonlight 模式：adapters.apply 注释、配置组标注【已停用】；上游云游戏 v3.8.28 起已原生走 CDP）

云玩加形态：主机跑鸣潮+云玩加（虚拟屏），本机浏览器收流。3 个 patch 由
`adapters.apply` 登记、`uninstall` 对称恢复：
- `update_browser_device` 包装：browser 设备**常驻下拉**（去 WGC 前置）；
  链接未配置时显示"浏览器串流(云玩加)（未配置链接）"。
- `BrowserCaptureMethod.start_browser` 包装：webrtc 模式跳过 WGC 门禁（Win10 可用）；
  链接未配置时 RuntimeError 给出界面配置指引。
- `BrowserInteraction` 四方法包装：CDP 按压 ≥40ms + 按住键释放看护
  （暂停/断连/退出释放，防止主机粘键）。
- 配置链：GUI 配置页（configs/浏览器串流(云玩加).json）优先 → stealth.json
  `browser_stream.url` 兜底 → 运行时原地重定向 config['browser']（快照可恢复）。

改 stealthfw/ 任何文件 → 提交前必须 `python tools\sync_framework.py`（主手册 §5.1b）。

---

## 5. 资源与插件

- **assets/char_heads/**：73 个 png（上游 v3.8.31 整删，靠 PROTECTED_SUBPATHS 前缀保护
  才没被同步带走）。ok_coco_battle 的自动打本/编队页头像依赖它，缺了全灰。
- **assets/home_background.jpg**：本项目新增首页默认背景图（v3.8.31.07 起），不在官方包内。
- **ok_templates/**：上游**仓库级**模板标注工作区（185 条目：整屏截图 + coco_annotations.json，
  CocoTemplateStore/TemplateTab 用）。**发行形态本就不带**（官方 zip 与历次发行包只有
  空目录占位）。v3.8.31.51 曾发现 VM 合并带进来的 2 个孤儿文件（0.png/
  coco_annotations.json，无代码引用）已删除——**合并外部内容前先 grep 引用，
  不要让孤儿产物覆盖上游文件**。
- **ok_import/ok_coco_battle**：126 文件，独立仓 v2.1.0；改插件后两步同步。
- **ok_import/ok_team_workshop**：16 文件，工坊 v1.2.4。

---

## 6. 包根 root_files（9 项）

`OKWW-GB 启动.cmd`（唯一入口，启动前调 seed_rotator 换 seed）、`OKWW-GB一键更新.cmd`、
`OKWW-GB 串流诊断.cmd`、`streaming_diag.py`、`seed_rotator.py`、`首次使用.txt`、
`CHANGELOG.md`、`NOTICE.md`、`LICENSE`。

登记在 `tools/check_release_ready.py:ROOT_FILES` 与 `build_share_zip.py`。**包根只保留
启动器 + 一键更新器 + 诊断工具 + 文档，不要再添第二个双击入口**（主手册 §1 红线 2）。

---

## 7. 同步后自检清单（照抄执行）

1. `python tools\check_release_ready.py`（内置运行时；--allow-dirty 仅调试态）。
2. `python tools\stealth_selfcheck.py --skip-host`（23/23）。
3. `python tools\sync_framework.py`（改过 stealthfw 必跑）。
4. 按 §1–§6 逐类核对；宿主补丁 12 条逐条 `norm_sha` 验证（脚本自动重打，官方动同文件
   会 exit(3) 人工移植）；char_heads 73 张、home_background.jpg、ok_import 逐字节一致。
5. config.py：已登记自动重打，但**仍需人工过一遍 diff**（版本号/GUI 页段随版本演进）。
6. 版本三方一致（config.py / app.json / CHANGELOG + README + DEVLOG）。
7. 包根干净、git status 干净、临时目录清理（确切路径独立复验）。

> 历史背景：改动总账的每一条都来自真实事故（char_heads 全灰、pyappify 两文件漏登记
> 被覆盖、config.py 长期未登记、哈希口径错配）。新增自有逻辑时，先问
> "同步上游后它还在吗？"——答案必须是登记表里有它。
