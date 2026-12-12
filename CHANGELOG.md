# OKWW-GB 更新日志

OKWW-GB = ok-ww 官方版 + stealthfw 隐蔽层（2.0.0）+ 队伍工坊插件（1.1.4）+ 本项目的集成修复。

## 版本号规则

```
OKWW-GB 版本 = <ok-ww 官方版本>.<修订位>
```

- 官方发新版（例如 v3.8.28）→ 本项目同步升级，版本号变成 **v3.8.28.0**，修订位归零；
- 官方版本不变、本项目又改了东西（修 bug、调开关、改文档）→ 修订位 +1，变成 **v3.8.28.1**、`v3.8.28.2`……
- 修订位**只在本项目内**有意义，不表示任何官方改动。

当前版本：**v3.8.28.6**（上游基线 ok-ww v3.8.28，2026-12-12）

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
