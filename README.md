# OKWW-GB

> 💬 **交流 QQ 群：1132126687** —— 问题反馈、更新公告、使用交流，欢迎加入

[![license](https://img.shields.io/badge/license-AGPL--3.0-blue.svg)](LICENSE)
[![release](https://img.shields.io/github/v/release/Moore-king/OKWW-GB?display_name=tag)](https://github.com/Moore-king/OKWW-GB/releases)
[![platform](https://img.shields.io/badge/platform-Windows%2010%20%2F%2011-lightgrey.svg)](#)
[![checks](https://github.com/Moore-king/OKWW-GB/actions/workflows/checks.yml/badge.svg)](https://github.com/Moore-king/OKWW-GB/actions/workflows/checks.yml)

**鸣潮自动化工具 ok-ww 的便携整合包**：自带 Python 运行时、队伍工坊插件，以及一层让程序不像 ok-ww 的运行时处理。
解压到英文目录、双击一个 cmd 就能用，不写注册表，不依赖你电脑上已装的 ok-ww。

> 非官方项目。与 ok-ww 作者、stealth 层作者、队伍工坊作者均无隶属关系，未获其背书。
> 自动化工具可能违反游戏服务条款并导致账号处罚，**风险自负**。

---

## 这是什么

| | |
|---|---|
| **基于** | [ok-ww](https://github.com/ok-oldking/ok-wuthering-waves) v4.0.7（整合层对上游文件的已登记补丁见 [docs/OKWWGB-vs-upstream.md](docs/OKWWGB-vs-upstream.md)；新增功能以插件形式加入） |
| **附带** | 队伍工坊插件 [1.4.2](https://github.com/Moore-king/ok-team-workshop-GB)（多源并集：coco-ww-char-code 主源持续更新 + 快照备源，随发行包内置更新）、stealth 运行时处理（进程名 / 窗口 / 输入 / 痕迹） |
| **形态** | 便携目录，解压即用；自带 Python 3.12 运行时，不需要装环境 |
| **更新** | 软件内一键更新（v4.0.5.00 起：确认后主程序退出，独立更新窗口显示下载/校验/替换进度，完成后自动重启；GitHub → CNB → AtomGit 三源自动切换）；手动整包保留为兜底 |

**适合**：想开箱即用、不想自己配 Python 环境的人。
**不适合**：想改游戏逻辑或加新功能的人——那应该直接用上游 ok-ww。

## 共建指南（欢迎群友加入）

想给 OKWW-GB 添加新功能、修文档、报 bug 并在 Contributors 页面留下你的名字？
看这里：**[okwwgb-plugin-guide](https://github.com/Moore-king/okwwgb-plugin-guide)**——
OKWW-GB 插件开发手册 & 共建指南（含最小插件模板）。准则：不动上游原版，
新功能一律以插件形式加入，合并进发行包随更新分发。

## 贡献者

感谢以下共建者（首字母排序）：

- **@xiancil** —— [ok_coco_battle](https://github.com/xiancil/ok_coco_battle) 插件原作（COCO 战斗引擎桥接：深塔/矩阵/海墟自动打本 + 首页/详细面板/跑轴复盘四个页签），首个社区贡献插件 ✨。该插件自 v2.0.0 起由 [@Moore-king](https://github.com/Moore-king/ok_coco_battle) 接手维护（重写为 coco_src 私有命名空间架构，独立仓库发版）

共建方式见 [okwwgb-plugin-guide](https://github.com/Moore-king/okwwgb-plugin-guide)——你的插件也可以进这个名单。

## 队伍工坊插件

本包内置 **[ok-team-workshop-GB](https://github.com/Moore-king/ok-team-workshop-GB)**
队伍工坊插件（浏览社区配队 / 一键导入 / 角色代码编辑 / 内置与导入切换）。数据源为
**多源并集**：[coco-ww-char-code](https://github.com/wk321425/coco-ww-char-code)
（coco-ww 官方工坊数据源，持续更新）为主源，旧 ok-ww 配队仓库的社区快照为备源——
上游更新新队伍后，工坊 12 小时缓存刷新内自动收到。插件随发行包内置更新，
不再提供单独的插件更新入口。

## 下载与首次启动

1. 到 [Releases](https://github.com/Moore-king/OKWW-GB/releases/latest) 下载 `OKWW-GB_v<版本>_share.zip`（约 304 MB）；
2. 解压到**纯英文路径**，例如 `D:\OKWW-GB`；不要放桌面、中文路径、OneDrive 同步目录；
3. 双击 `OKWW-GB 启动.cmd`，UAC 点“是”。

首次启动约 10–20 秒：部署运行时处理 → 在 `%LOCALAPPDATA%` 建一个影子运行时 → 跑 19 项预检。
预检全绿后主窗口出现即可使用；以后每次启动都双击同一个 cmd（约 5–8 秒）。

> 仓库里**不含**约 712 MB 的 Python 运行时，clone 下来不能直接运行。要跑请用 Release 包。
> 详细步骤、常见问题、还原方法：见包内 `首次使用.txt`。

## 放到桌面上

**右键 `OKWW-GB 启动.cmd` → 发送到 → 桌面快捷方式**，想叫什么都行（比如 `OK-WW`）。

- 不用勾“以管理员身份运行”——这个 cmd 自己会提权（点 UAC 的“是”就行）；
- 程序不会自己建快捷方式（`stealth.json` 里 `artifacts.disable_shortcuts=true`），桌面上只有你手动建的这一个；
- 快捷方式记的是 cmd 的绝对路径。**整包搬家或改名之后，桌面那个快捷方式会失效**，重新发一次即可（旧快捷方式删掉）。

## 如何更新

**软件内更新（推荐）**：打开程序 → 「关于」页 → 「应用更新」卡片 → 检查更新 →
点「更新」并确认 → 主程序退出，弹出独立的「OKWW-GB 更新」窗口全程显示进度
（准备 → 下载百分比/速度/来源 → 校验 → 替换文件 n/m → 启动）→ 完成后自动经
官方启动器重新打开新版本。下载阶段可取消；失败自动回滚旧版本并留在窗口，可
重试/查看日志目录/启动当前版本。下载按 GitHub → CNB → AtomGit 顺序自动切换；
日常更新用 HTTP Range 只读取更新包里变化的文件（通常只下几 MB）。你的
`stealth.json`（伪装名 seed）、`configs` 配队、日志都不在更新范围里。

**手动更新（兜底，两种都行）**：

**方式一：解压到新目录（出问题能退回旧版）**

1. 退出正在运行的程序；
2. 从 [Releases](https://github.com/Moore-king/OKWW-GB/releases) 下载新版 zip，解压到一个**新的空目录**，例如 `D:\OKWW-GB-v4.0.7.01`；
3. 想保留原来的设置和配队，从旧包复制这三样到新包的相同位置（都在 `ok-ww\data\apps\ok-ww\working\` 下）：
   - `configs\` —— 界面设置、`Basic Options.json`、自定义队伍
   - `ok_import\` —— 导入的配队与插件数据（工坊里的队伍）
   - `logs\`、`screenshots\` —— 按需，只是历史记录
4. 双击新目录的 `OKWW-GB 启动.cmd` 跑一遍，确认正常后再删旧目录。

新包里的 `stealth.json` 是**去掉 seed** 的，第一次启动会生成新 seed —— **窗口标题、互斥体、临时前缀**随之换新。
影子目录、宿主进程名、日志基名按**安装路径**固定（不再每次启动换一个 AppData 目录）：解压到新目录
= 安装路径变了 → 会为新目录建一份新的影子运行时；**每次双击启动器，都会自动删掉“除当前外所有本项目旧影子”**
（旧包目录还在也照清，正在运行的跳过、下次启动再清；只清 OKWW-GB 自己的，coco-ww-GB 的一律不动）。
旧包下次启动会按自己的安装路径重建影子，不影响使用。

**和 coco-ww-GB 共存**：两个项目可以同时装。影子目录里有 `owner.txt` 记录所属项目，
清理只动自己那份；两者命名互不干扰，不会使用对方的影子。最早期没有 `owner.txt` 的影子，
按指向路径、版本线认领；都认不出但已指向不存在安装的，再按目录结构认领，仍不会碰
另一项目正在使用的目录。

想沿用原来的轮换身份（窗口标题 / 互斥体 / 临时前缀），就把旧包的 `ok-ww\data\apps\ok-ww\working\stealth.json` 也复制到新包
同位置再启动。影子路径由安装路径决定（与 seed 无关）：新目录会建自己的影子，旧目录的影子启动时会被清掉。

手动清理（一般用不到）：在 `working` 下运行
`python -m stealthfw cleanup --purge-others --dry-run` 只列出，去掉 `--dry-run` 才删除。
只处理本项目；当前和 coco 的影子不动。

**方式二：原地覆盖**

退出程序后，把新版 zip 解压覆盖到原来的目录，再双击启动器。覆盖前必须确认程序（包括托盘里的）已经完全退出，否则影子里的链接被占用会写不进去。

覆盖会用新包里的无 seed `stealth.json` 替换旧的，结果同样是**新 seed**（窗口标题 / 互斥体 / 临时前缀换新）；
安装路径没变，**影子目录 / 宿主进程名 / 日志基名保持不变**（联接照常可用，不用重建影子）。
想保持原来的轮换身份，就在覆盖前把旧 `working\stealth.json` 备份一份，覆盖后再放回去。

> ⚠️ 不要用官方更新器更新，也不要在程序运行时覆盖：官方更新器会覆盖 `config.py`，`plugin=True` 等改动当场丢失，队伍工坊直接不加载；运行时覆盖会撞上被占用的文件。

> 维护者用的升级与发版流程不放在首页，见仓库内 `docs/MAINTENANCE.md`。

## 与官方 ok-ww 的差别

| 项 | 官方 ok-ww | 本整合包 |
|---|---|---|
| 安装 | 官方提供 setup 安装器和绿色 zip，均自带运行时 | 同样是解压即用的绿色包，自带运行时 |
| 队伍工坊 | 需另装插件 | 已内置并默认加载 |
| 进程与窗口 | 原名 | 中性名（影子路径/宿主名按安装路径派生；窗口标题/互斥体等随 seed 每次启动轮换） |
| 输入方式 | 前台 / 后台常规 API | 后台私有 syscall + 拟人化随机节奏（落点散布 / 间隙与按键时长随机 / 任务等待浮动） |
| 更新 | 自动更新（源=官方/MirrorChyan） | 自动更新（v3.8.28.11 起，源=本仓库+CNB/AtomGit 镜像，不会被上游冲掉） |
| 版本号 | `v4.0.2` | `v4.0.2.NN`（两位修订位） |

游戏逻辑与识别模型以官方为准；差异来自三层：已登记的上游文件补丁（逐条见
[docs/OKWWGB-vs-upstream.md](docs/OKWWGB-vs-upstream.md)）、运行时补丁（stealthfw）、
以及内置插件（工坊 / coco 战斗插件）。

## 版本号规则

```
OKWW-GB 版本 = <ok-ww 官方版本>.<两位修订位>
```

- 上游发新版（如 v4.0.2）→ 本项目同步，版本变 **v4.0.2.00**，修订位归零；
- 上游不变、本项目修改 → 修订位递增：**v4.0.2.01**、`v4.0.2.02`……上限 `.99`。

修订位**固定两位、不补第三位**：tag 和文件列表都按字符串排序，单位数时 `.10` 会排到 `.9`
前面，看起来像版本乱序；两位之后 `.09` 在 `.10` 前面，字符串序与数值序一致。到 `.99` 就
不允许再往上加，必须升上游版本（规则实现在 `tools/version_rule.py`，CI 会校验写法）。

当前：**v4.0.7.01**（官方 ok-ww v4.0.7，2027-01-03 修订位更新；内置插件 ok_coco_battle v3.0.9、ok-team-workshop-GB v1.4.2、ok-cube-duel v1.2.6（命运博弈战斗内自动对局，默认关；与官方任务互斥，开一个自动停用另一个）、ok-cloud-pointer-lock v1.1.0（云鸣潮视角热切换，默认关）、ok-darts v1.0.3（飞镖台·旧伊甸自动对局，默认关）。同步官方 v4.0.7（含 v4.0.6）：新增「方块对决·命运博弈」自动任务（默认关；自动配装/选难度/困难→对决连打/曼弗雷德六徽记连打）；修复窄于 16:9 窗口的 Boss 血条检测、4C 首领头像滚动与图鉴坐标缩放、噩梦巢穴续刷、云游戏领奖 ESC 重读帧、3840×2160 窗口；底层 ok-script 升 3.0.40。新增内置「飞镖自动对局」插件（ok-darts，默认关）；插件页为左侧插件列表 + 右侧操作条（停用/启用、从侧边栏收起/显示、打开独立页面、删除插件），插件自己的功能页面在左侧边栏打开、不重复展示，插件页不再提供任何更新检查或更新入口（所有插件只随整包更新）；侧边栏「运行」分为「原版运行」与「插件运行」，在栏目上点右键可上移/下移/移到其他分组/重置布局（布局存 configs/nav_layout.json）。内置 COCO 战斗与打本同步上游 coco-ww v4.0.19（自动战斗按 F9 暂停恢复接着打、边普攻边放大招 R 可按出、内置角色大招不漏放与按机制切人、自动矩阵点击失败自动补点、选 Boss 半截按钮先翻屏、跑轴记录暂停恢复续记、**剧情/对话界面按 F 不再误触发自动战斗**）；队伍工坊定位新增「刷4C」、没配置的老包按工坊索引显示场景。注意：内置 ok-cube-duel 插件与官方新任务功能重叠（均默认关），已做互斥——开启其中一个会自动停用另一个；官方任务管找对手/配装/选难度到结算全流程，插件只管战斗内投掷/选骰/重投/结算（插件页描述与插件 README 已写明区别）；本次同时把 ok-cube-duel 升为 v1.2.6（规则补丁 rev1：聚响/共舞计分、特效骰按所在组合加分、衡平·Ⅹ 按文本降分、律令·Ⅶ 上限按敌方阶段生命 1/4、深黄/橙红重投、DP 表重算、斩杀优先结算）。其余延续 v4.0.5.00：独立更新窗口、关于页相关项目链接、自动矩阵算力支援/定位/实拍卡面认人、工坊索引跟随、刷 4C 头像图鉴/云游戏重启/名字过滤、工坊 v1.4.1（定位/存档/导出配置/整页滚动/队伍列表头像分组搜索）、COCO 引擎接管自动战斗与刷 4C、工坊预检、开跑切前台与按 F 兼容壳等）。完整历史见 [CHANGELOG.md](CHANGELOG.md)。

Moonlight 串流用法（**未完善，默认停用**；下方浏览器串流方案亦已停用——两套串流适配层均代码保留待未来维护，以下为历史说明，供后续开发参考）：主机跑游戏 + Sunshine，本机跑 Moonlight；在主界面右上角"游戏窗口"下拉里直接点 Moonlight 项即切换捕获目标与输入方式，无需开关或重启，点回游戏窗口即恢复。串流时用屏幕像素复制截图（原版 WGC 要求较新系统，Win10 上不可用）、前台真实键鼠输入；点"开始运行任务"后 Moonlight 窗口会自动回到前台，不用手动切，不要开启 "Launch with DX11"。没开串流时下拉里也会显示"Moonlight（未运行）"，先点它再开串流会自动接上。选中 Moonlight 后每次启动都会重新定位当前串流窗（Moonlight 重启后窗口句柄会变，不用再点下拉）；串流窗需完整落在屏幕内，屏幕 ≥ 1920x1080 时按 1080p 1:1 截图，小屏会自动缩到 1280x720。详见 [docs/moonlight-streaming.md](docs/moonlight-streaming.md)。

浏览器串流用法（v3.8.31.51 起；**2026-12-20 起默认停用**，代码保留待未来维护——技术验证此前已全部通过，停用原因是方案方向调整；以下为历史说明）：主机跑鸣潮 + 云玩加（虚拟显示器 2 铺满游戏），本机（虚拟机）经浏览器收流——"游戏窗口"下拉里**常驻**"浏览器串流(云玩加)"项：在软件设置页"浏览器串流(云玩加)"填入云玩加共享链接（控制权限选"协作控制"、分享持续时间选"无限制"；链接有效期最长 1 小时，过期回主机重新生成再填）并重启，选中它点"启动鸣潮"即可，软件自动打开 Edge 接管串流页，截图与键鼠全部走浏览器通道（弹窗里显示为"浏览器串流抓帧(WebRTC)"和"浏览器串流键鼠(CDP)"），**不需要任何窗口在前台**，本机照常使用；未填链接时该项显示"（未配置链接）"，点启动会弹出配置步骤指引（原"云游戏"入口由本功能接管；高级用户也可改 `stealth.json` 的 `browser_stream.url`，GUI 配置优先）。Win10 虚拟机可用（抓帧不依赖 WGC）。详见 [docs/browser-streaming.md](docs/browser-streaming.md)。

## 软件内自动更新（v3.8.28.11 起）

更新源就是本仓库与 CNB / AtomGit 镜像：包内代码、隐蔽层补丁、工坊插件都在更新
清单里，更新只会把它们换成这里发布的新版，**不会被官方内容冲掉**。

- 点「更新」并确认后主程序退出，弹出独立的「OKWW-GB 更新」窗口（Tk，只用标准库）：
  阶段清单 + 进度条（准备 / 下载百分比·速度·来源 / 校验 / 替换文件 n/m / 启动），下载可取消；
  失败自动回滚旧版本并留在窗口，可重试/查看日志目录/启动当前版本；成功后经官方启动器重启。
- 「关于」页的更新卡片带**更新源下拉框**（GitHub / Download server〔CNB、AtomGit 镜像〕），选择写进
  配置、重启仍生效；默认 GitHub 优先，连不上自动按 CNB → AtomGit 兜底；
- 队伍工坊插件随发行包内置更新，插件独立仓库见
  [ok-team-workshop-GB](https://github.com/Moore-king/ok-team-workshop-GB)；
  一键更新器是包根的「OKWW-GB一键更新.cmd」（主程序打不开时用，支持选渠道，接同一个进度窗口；
  设 `OKWW_GB_UPDATER_CONSOLE=1` 可退回旧控制台方式）；
- 你的 `stealth.json`（伪装名 seed）、`configs` 配队、日志不在更新范围里；
- 影子运行时在 `%LOCALAPPDATA%` 下，靠 `app` 联接指向安装目录：软件内更新替换的
  是安装目录里的文件，**当前影子无需重建**（联接看过去就是新文件）；更新窗口完成后
  会经官方 `OKWW-GB 启动.cmd` 重新打开（seed 轮换/影子对账照常），并带
  `PYAPPIFY_RESTART_*` 让「更新成功」说明照常显示——和手动更新后的影子行为完全一致。
- **`_update.zip` 是什么**：`OKWW-GB_v<版本>_update.zip` 是「给软件内更新器用的完整更新包」
  （不含用户数据，约 300MB），**不是增量包**；`_share.zip` 是手动新装包（多默认配置）。
  索引里的 `deltas: []` 表示没有预生成增量包；「增量更新」是更新器用 HTTP Range 从
  `_update.zip` 只读取有变化的文件（`package_range.py`），服务器不支持 Range 或变动过多时
  才回退下载整个 `_update.zip`。

## 常见问题

**双击后黑窗口一闪就没了 / 停在「检查影子运行时」？**
启动器每次启动都会核对影子运行时：链接断了、或指着搬家前的旧路径（整包改名后最容易出现），它会当场改指，正常不会失败。真的失败了会打印 4 条排查顺序并把输出写进 `stealth_build.log`：

1. 杀毒软件拦了创建目录链接或写 `%LOCALAPPDATA%` —— 把整个目录加排除项再双击；
2. 路径里有中文或空格 —— 换纯英文无空格路径；
3. 磁盘空间不足（影子优先用硬链接/目录联接，几乎不额外占空间；mklink 不可用时会退化成真复制，需要几百 MB）；
4. 手工动过 `%LOCALAPPDATA%` 里的影子目录 —— 删掉它再双击。

**更新/换包后 `%LOCALAPPDATA%` 里影子目录变多了？**
正常只保留当前一个。影子路径按安装路径固定：**原地覆盖或软件内更新不会多出新影子**；
解压到新目录才会为新路径建一个，同时启动器把历史上其他路径/旧安装留下的本项目旧影子清掉
（除当前外，旧包还在也清；正在运行的跳过，下次启动再清）。手动兜底（在 `working` 目录下运行）：

```bat
python -m stealthfw cleanup --purge-others --dry-run   :: 先看列表，确认无误后去掉 --dry-run（删本项目除当前外全部）
python -m stealthfw cleanup --dry-run                  :: 清「孤儿 + 指向当前安装的旧替身」（--force-orphans 连认不出归属的孤儿也删）
```

输出里的 `skipped_running` 是**正在运行、被占用而跳过**的影子，`failed` 是删不掉的，
两者都不算清理成功，会原样列出来——别把「没报错」当成「清干净了」。

老包改过名（如 `MCWW_v3.8.25.0`）也能识别：没有 `owner.txt` 时先按影子自带或它指向安装的
`app.json` 版本线判断（v3.8.x，冻结值）；连版本线都没有的早期影子，只要它指向的安装已经
不存在，就按影子结构（解释器核心 + app 入口 + 宿主 exe + 加载器）认领并清掉。以后升级到 v4
也不受影响：v4 起的新影子都带 `owner.txt`，靠 owner 认领；版本线只用于「加 owner 之前」的
老 v3.8 影子，不会随主线改成 v4。有明确外部版本号的（例如 coco 的）一律保留，不误删。

**桌面/开始菜单里没有快捷方式？**
故意的，本包关掉了自动创建，避免每次启动生成 `AppService*.lnk`。要就自己发一个，见上面「放到桌面上」。

**标题写着 `Recorder`、日志文件叫 `service-xxxx.log`，是不是装错了？**
正常，都是伪装名。窗口标题、互斥体、临时前缀每次启动都会随新 seed 轮换；
影子目录、宿主进程名、日志基名按安装路径固定（换安装路径/重新解压到新目录才会变）。

**预检有红项还能用吗？**
不建议。红项表示有特征没藏住。硬要启动：`OKWW-GB 启动.cmd -Yes`。未提权直接跑脚本时 `elevated` 一项本来就是红的，属设计内。

**游戏里点了没反应？**
确认是用 cmd 启动的（自带提权）；确认游戏窗口没最小化（抓图要求窗口可见）。

**录屏/截图里看不到这个窗口？**
正常，它把自己排除在截图之外。想让它出现在截图里，把 `stealth.json` 的 `window.hide_from_capture` 改成 `false`。

## 目录结构

```
OKWW-GB\
├─ OKWW-GB 启动.cmd     唯一入口（提权 → 部署 → 核对影子 → 预检 → 启动）
├─ 首次使用.txt          操作说明与常见问题
├─ CHANGELOG.md         版本与改动
├─ NOTICE.md            来源、许可、修改记录
├─ LICENSE              AGPL-3.0
├─ stealth\             运行时处理的部署包（files\ 是补装用的部署源）
├─ tools\               升级 / 打包 / 发布 / 自检 / 部署源同步
├─ docs\                开发文档（DEVLOG、GIT-LOG、PACKAGE、KNOWN-ISSUES、MAINTENANCE、release-notes）
└─ ok-ww\               程序本体（含 python 运行时）
```

## 开发

- 改的是 `ok-ww\data\apps\ok-ww\working\stealthfw\`（实际运行的代码）；
  改完必须跑 `python tools\sync_framework.py` 把补装用的 `stealth\files\` 同步过去，
  否则「补装」会装回旧代码（CI 会拦）；
- 新功能优先以插件形式加入；确实要改 `ok-ww\` 下的上游文件（兼容修复等），必须登记
  `tools/host_patches/`（manifest + `files\` 副本）并更新 [docs/OKWWGB-vs-upstream.md](docs/OKWWGB-vs-upstream.md)，
  升级工具会自动重打、官方动同文件会拦下人工移植；自带替换文件清单见总账 `PROTECTED_SUBPATHS` / `OURS_ONLY_SUBPATHS`；
- 改文档/版本前先过 `python tools\check_release_ready.py`（含版本号、发行说明、文档口径、自检项数等检查）；
- 细节、踩过的坑、每个开关的含义：[docs/DEVLOG.md](docs/DEVLOG.md)、[docs/PACKAGE.md](docs/PACKAGE.md)、[docs/KNOWN-ISSUES.md](docs/KNOWN-ISSUES.md)。

## 参与

- 问题与建议：用 [Issues](https://github.com/Moore-king/OKWW-GB/issues)（有模板）；
- 使用问题、配队讨论：用 [Discussions](https://github.com/Moore-king/OKWW-GB/discussions)；
- 改代码前请读 [CONTRIBUTING.md](CONTRIBUTING.md)。

## 许可与致谢

整体按 **AGPL-3.0** 分发，见 [LICENSE](LICENSE) 与 [NOTICE.md](NOTICE.md)。
`ok-ww/data/apps/ok-ww/python/` 为 CPython 运行时，按 PSF 许可证分发，不在本项目 AGPL 范围内。

- [ok-oldking/ok-wuthering-waves](https://github.com/ok-oldking/ok-wuthering-waves)：ok-ww 本体
- [luisy686/OKWW-GB](https://github.com/luisy686/OKWW-GB)：stealth 运行时处理（原作者仓库，本项目的起点）
- [Ryshcyn/ok-team-workshop](https://github.com/Ryshcyn/ok-team-workshop)：队伍工坊插件
