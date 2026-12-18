# okwwgb 对原版 ok-ww 的改动总账

> 基线：官方 `ok-ww-win32-China-full-v3.8.31.zip`（本机 `C:\Users\wds\Downloads\` 下有副本）。
> 本项目版本：v3.8.31.50；官方版本不变、只加本项目改动，修订位从 .00 累加。
> 生成方式：对官方 zip 内 `ok-ww/data/apps/ok-ww/working/` 与本地 working/ 逐文件比对
> （sha1 先做 CRLF→LF 归一，避免行尾假差异）。**2026-12-18 实测结果：
> CHANGED 11 / OURS-ONLY 74 / 上游文件本地缺失 0。**
>
> 本文件是"改了上游什么"的权威清单。任何一次 `upgrade_from_zip.py --apply` 之后，
> 都必须按本表逐项核对，确认改动没有被上游覆盖。与 `开发者工作流程.md` §17、§3 配套。

---

## 1. 总览表

| 类别 | 数量 | 位置 | 同步保护机制 | 风险 |
|---|---|---|---|---|
| 宿主原文件改动 | 10 文件 | `tools/host_patches/`（manifest + files/ 副本） | 已登记，`upgrade_from_zip` 自动重打；官方动同文件则 exit(3) 人工移植 | 低（有登记表） |
| config.py 自有改动 | 1 文件 / 约 156 行新增 | `working/config.py` | ⚠️ **未登记**；patch_config 只补 version/plugin/去 mirrorchyan_rid | **高**——apply 会用官方版抹掉整段 |
| stealthfw 自有层 | 18 个 py | `working/stealthfw/` | PRESERVE 名单，升级天然保留 | 低 |
| 头像资源 | 73 png | `working/assets/char_heads/`（含 cards/、variants/） | `PROTECTED_SUBPATHS` 前缀保护，上游整删也不带走 | 中（曾因缺保护全灰） |
| 首页背景 | 1 jpg | `working/assets/home_background.jpg` | 随包走、不在官方包内 | 中——同步后核对仍在 |
| 内置插件 | ok_coco_battle 126 文件 / 工坊 16 文件 | `working/ok_import/` | PRESERVE + 插件仓两步同步（见主手册 §13/§13b） | 中 |
| 根级文件 | 9 项 | 包根 | root_files 登记 + 启动器启动对账自愈 | 低 |
| tools 脚本 | 15 个 py | `tools/` | 不进发行包，随仓库走 | 低 |
| 文档 | 15 个（含本文件） | `docs/` | 不进包；发布正文只用 `docs/release-notes/<tag>.md` | 低 |

---

## 2. 宿主原文件改动（10 条，已登记）

登记表：`tools/host_patches/manifest.json`，每条含 `base_sha1`（打补丁时官方内容哈希）、
`patched_sha1`、改动后副本 `tools/host_patches/files/<path>`。hash 比较一律 CRLF→LF 归一。

| # | 路径 | 改动内容 |
|---|---|---|
| 1 | `ok/core/plugins.py` | 插件启停开关：plugin_enabled/set_plugin_enabled/read_plugin_switches/forget_plugin_modules，持久化 configs/plugin_switches.json |
| 2 | `ok/core/task_manager.py` | load_imported_tasks 跳过停用插件；load_import_folder 自动恢复启用 |
| 3 | `ok/ui/qt/kit/navigation.py` | 左侧导航栏加宽 COMPACT_WIDTH 60 → 78 |
| 4 | `ok/ui/qt/plugins/PluginTab.py` | 插件管理页每卡片加 启用/停用 按钮，toggle_plugin |
| 5 | `ok/core/start_controller.py` | 自动启动游戏门禁 _may_launch_game：关闭时游戏未运行则不代启、提示手动；任务运行中 start_device 重启路径不受影响 |
| 6 | `i18n/zh_CN/LC_MESSAGES/ok.po` | gettext 文案：Auto Start Game → 自动启动游戏；新增"游戏未运行，请先手动启动游戏"（只影响 OK.tr() 链路，设置页标签走 Qt .qm 不受影响） |
| 7 | `i18n/zh_CN/LC_MESSAGES/ok.mo` | ok.po 的编译产物（自写 GNU mo 编译器重建，686 条，gettext 回读校验 PASS） |
| 8 | `ok/util/GlobalConfig.py` | Auto Start Game When App Starts 默认 False→True（维护者 2026-12-16 要求） |
| 9 | `pyappify/package_apply.py` | 更新机制：_is_package_file/_top_folder 支持两级顶层；_root_writes；apply 写 root_files + 旧根级删除；成功后推进 app.json current_version；已并入上游 .31 新功能 |
| 10 | `pyappify/package_range.py` | 增量更新：变更的 root_files 并入增量包；版本校验改用上游 .31 原生 validate_identity |

**不在表内但单独处理**：`config.py` 的 version、plugin=True、去 mirrorchyan_rid 由
`upgrade_from_zip.py:patch_config()` 补（见下节）。

---

## 3. ⚠️ config.py 自有改动（未登记，最高同步风险）

官方版 335 行 → 本地 505 行（归一后）。逐段 diff 结果：

| 段 | 行范围（本地） | 内容 |
|---|---|---|
| version | 12 | `version = "v3.8.31.50"`（patch_config 会补） |
| 游戏路径自动发现 | 15–121 | 官方原有，未改 |
| **Moonlight 串流模式整段** | **123–279** | MOONLIGHT_EXE(S) 双名单、MOONLIGHT_CONFIG_NAME/DEFAULTS、`_moonlight_json_path`/`_moonlight_config`、`_find_moonlight_exe`（PATH/安装目录/注册表/运行进程/便携目录四级查找）、`calculate_moonlight_exe_path`、`get_moonlight_launch_arguments`、`moonlight_config_option` |
| 全局配置注册 | 352–353 | `global_configs` 加 `moonlight_config_option` |
| plugin | 362 | `'plugin': True`（patch_config 会补） |
| **windows 配置双分支** | **382–410** | 串流分支：exe=MOONLIGHT_EXES、interaction=['Pynput']、capture=['WGC','BitBlt_RenderFull']、launch_arguments=stream 命令行；否则官方原分支 |
| 其余 | 411–505 | 官方原有（blur_area/各 ConfigOption/onetime_tasks/trigger_tasks 等），未改 |

哈希（归一 CRLF→LF）：官方 `b3f5a377a3b8f32a562b9b1e3c21c0889543a12c`；
本地 `70437aba8a5aab8f9eabb5dddbb749516423e212`。

**风险**：config.py 既不在 `host_patches` 10 条、也不在 `upgrade_from_zip.PRESERVE`。
`apply` 阶段 working/ 下非 PRESERVE 文件会被官方版整目录覆盖，随后 `patch_config`
只补 version/plugin/去 mirrorchyan_rid——**整段 Moonlight 适配会被静默抹掉**，
且脚本不会报警。

**每次上游同步后必做**：
1. 同步前备份当前 config.py（或从 git HEAD 取回）。
2. 跑 `python tools\upgrade_from_zip.py <官方新zip>` 预览，再 `--apply`。
3. diff config.py：把上面 3 段（Moonlight 整段 / global_configs 注册 / windows 双分支）
   补回；plugin=True、version、去 mirrorchyan_rid 由脚本补。
4. `python -m stealthfw prepare --force`（在 working 下）、`python tools\sync_framework.py`。
5. 内置运行时跑 `stealth_selfcheck.py`（23 项）+ `check_release_ready.py`。
6. 全量 `git diff <上一发布提交> -- working/` 过一遍，不能只信 upgrade 警告。

**长期方案（待维护者批准）**：把 config.py 作为第 11 条宿主补丁登记进 host_patches
（但 version 每次随上游变，需设计成"只保护 Moonlight 段"而非整文件覆盖），或给
`upgrade_from_zip.py` 增加 config.py 保留段逻辑。未获批准前不要动升级工具。

---

## 4. stealthfw 自有层（18 个 py，PRESERVE 天然保留）

`working/stealthfw/`：`__init__.py`、`__main__.py`、`adapters.py`、`artifact_guard.py`、
`backends.py`、`capture_guard.py`、`cli.py`、`identity.py`、`input_guard.py`、
`moonlight_stream.py`、`naming.py`、`native.py`、`proc_guard.py`、`selfcheck.py`、
`shadow.py`、`verres.py`、`watchdog.py`、`win_guard.py`。

其中 `moonlight_stream.py`（v3.8.31.50 新增）含 5 个 patch，全部由 `adapters.apply`
登记、`uninstall` 对称恢复：
- `patch_moonlight_stream`：Pynput 按压≥40ms + 移动沉降 + 按键释放看护线程 +
  clickable() 自动置前（keep_on_top）。
- `patch_start_gate`：F9/启动闸门在串流模式放行。
- `patch_dm_find_hwnd`：自建 user32 EnumWindows 零 psutil 枚举；标题/exe 双识别；
  `_moonlight_bounds()` 四级兜底（DWM→GetWindowRect→同进程窗口→配置分辨率），
  最小化窗 0x0@(-32000,-32000) 不再被 width<=10 丢弃。
- `patch_live_window_switch`：下拉常驻 pc_moonlight 项；点选即切 capture/interaction；
  imei 归一 pc_ml_<hwnd>；后开串流自动 select_hwnd 接上；切回游戏恢复。
- `patch_wgc_win10`：Win10 build 19041~20347 区间真实 COM 探测通过后放行 WGC
  （原版 windows_graphics_available 误绑 20348）；实验性，配置可回退。

改 stealthfw/ 任何文件 → 提交前必须 `python tools\sync_framework.py`（主手册 §5.1b）。

---

## 5. 资源与插件

- **assets/char_heads/**：73 个 png（上游 v3.8.31 整删，靠 PROTECTED_SUBPATHS 前缀保护
  才没被同步带走）。ok_coco_battle 的自动打本/编队页头像依赖它，缺了全灰。
  权威副本也曾从 GitHub 旧 Release 资产找回过（主手册 §10 char_heads 条）。
- **assets/home_background.jpg**：本项目新增首页默认背景图（v3.8.31.07 起），不在官方包内。
- **ok_import/ok_coco_battle**：126 文件，独立仓 `github.com/Moore-king/ok_coco_battle`
  main 分支 v2.1.0；改插件后两步同步（插件仓发版 → 同步进内置副本 → OKWW 发版）。
- **ok_import/ok_team_workshop**：16 文件，工坊 v1.2.4，随 OKWW-GB 内置更新、无独立入口。

---

## 6. 包根 root_files（9 项）

`OKWW-GB 启动.cmd`（唯一入口，启动前调 seed_rotator 换 seed）、`OKWW-GB一键更新.cmd`、
`OKWW-GB 串流诊断.cmd`、`streaming_diag.py`、`seed_rotator.py`、`首次使用.txt`、
`CHANGELOG.md`、`NOTICE.md`、`LICENSE`。

登记在 `tools/check_release_ready.py:ROOT_FILES` 与 `build_share_zip.py`；applier 写入 +
启动器启动对账自愈（sha 不匹配从镜像重拉）。**包根只保留启动器 + 一键更新器 + 诊断工具
+ 文档，不要再添第二个双击入口**（主手册 §1 红线 2）。

---

## 7. 同步后自检清单（照抄执行）

1. `python tools\check_release_ready.py`（内置运行时；--allow-dirty 仅调试态）。
2. `python tools\stealth_selfcheck.py --skip-host`（23/23）。
3. `python tools\sync_framework.py`（改过 stealthfw 必跑）。
4. 按 §2–§6 逐类 diff；重点：config.py 三段 Moonlight 回补、char_heads 73 张、
   home_background.jpg、ok_import 插件逐字节一致。
5. 版本三方一致（config.py / app.json / CHANGELOG + README + DEVLOG）。
6. 包根干净、git status 干净、临时目录清理（确切路径独立复验）。

> 历史背景：改动总账的每一条都来自真实事故（char_heads 全灰、pyappify 两文件漏登记
> 被覆盖、config.py 现存的潜在抹除风险）。新增自有逻辑时，先问"同步上游后它还在吗？"。
