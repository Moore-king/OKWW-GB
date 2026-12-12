# NOTICE — OKWW-GB 的来源、修改与授权

本整合包（下称“本包”）不是独立作品，由下列组件组合而成。分发本包时，请连同本文件与
`LICENSE` 一并保留。

## 一、组成与版权

| 组件 | 来源 | 许可证 | 说明 |
|---|---|---|---|
| ok-ww 本体 | https://github.com/ok-oldking/ok-wuthering-waves | AGPL-3.0 | 基线版本 v3.8.28 |
| stealth 隐蔽层 | https://github.com/luisy686/OKWW-GB（原作者仓库） | 原作者未声明许可证 | 影子运行时、进程/窗口/输入/痕迹处理 |
| 队伍工坊插件 | https://github.com/Ryshcyn/ok-team-workshop | AGPL-3.0 | 版本 1.1.4 |
| 本项目的集成与修复 | https://github.com/Moore-king/OKWW-GB | AGPL-3.0 | 仅集成接线、运行时补丁、配置与文档 |

因整体包含 AGPL-3.0 代码，**本包整体按 AGPL-3.0 分发**。`python/` 目录是 CPython 运行时，
按 PSF 许可证分发，不属于本项目的 AGPL 范围。

本项目未对本包内 ok-ww 的游戏逻辑、识别模型、任务流程做任何改动；所有行为差异都来自
运行时补丁，进程退出即失效。

## 二、修改记录（相对官方 ok-ww v3.8.28）

改动时间：2026-12-09 至 2026-12-12。

0. 应用代码同步到官方 v3.8.28：新增 4 个文件、变更 42 个文件（含 ok-script 3.0.27b1、
   「4.0 前瞻兑换码」任务、云游戏 DevTools 控制）。官方新增的 `ok-ww-updater.cmd` 不带入
   （包根只保留唯一启动器）；自 v3.8.28.10 起打包时**重新生成** `pyappify-package.json`
   （清单由 build_share_zip.py 计算，`update.sources` 指向本仓库与 CNB/AtomGit 镜像），
   用于软件内增量更新；官方清单里的 mirrorchyan 源不带入。
1. `ok-ww/data/apps/ok-ww/working/config.py`
   - `'plugin': False` 改为 `True`（加载队伍工坊插件）
   - 删除 `'mirrorchyan_rid'` 一行（不接入 MirrorChyan 在线更新）
   - `version` 改为 `v3.8.28.NN`（两位修订位，当前值见 config.py）
2. `ok-ww/data/apps/ok-ww/app.json`
   - `update_method` 改为 `MANUAL_UPDATE`，`current_version` 与版本号同步
3. `ok-ww/data/apps/ok-ww/working/configs/ui_config.json`（新增）
   - 界面语言固定为 `zh_CN`
4. `ok-ww/data/apps/ok-ww/working/configs/Basic Options.json`（修改）
   - 关闭“自动创建桌面/开始菜单快捷方式”
5. `ok-ww/data/apps/ok-ww/working/stealthfw/adapters.py`（新增运行时补丁）
   - 进程探测改挂 `ok.util.win32_window`（3.8.23 起原位置失效）
   - 更新入口按安装形态分流（v3.8.28.10 起）：zip 安装（带清单）保留「关于」页更新卡片，
     只关启动自动检查；git 源码运行则三处全断（启动检查 / UpdateCard.check_for_updates /
     pyappify.get_version_list），防止开发机工作树被切到别的 tag
   - `pyappify/package_apply.py`（v3.8.28.10 起）：全量包改为按清单写入——zip 里没进
     清单的文件（stealth.json/seed、configs 个人设置）更新时一律不碰；兼容本项目
     zip 的多层外壳目录（OKWW-GB/ok-ww/data/apps/ok-ww）
   - 打包剔除 `pip/_vendor/distlib/t32.exe`、`w32.exe`（v3.8.28.10 起）：Windows Defender
     对这两个 pip 自带启动器有长期误报并实时隔离，留着会导致首装缺文件、更新后校验
     回滚；运行时不使用（distlib 仅在 pip 生成 exe 启动器时用到）
   - 日志页指向改名后的日志文件
   - 停用 OpenVINO 遥测上报
   - 禁止自动创建快捷方式
6. `ok-ww/data/apps/ok-ww/working/stealthfw/watchdog.py`（现为工坊护栏）
   - 运行时替换工坊的"删除队伍"与"任务中重载角色"两个函数，不修改插件文件
   - 早年的卡死看门狗（IsHungAppWindow + faulthandler 抓栈）已在 v3.8.25.1 移除，
     本文件现在只做上面两项工坊护栏，不再是"看门狗"
7. `ok-ww/data/apps/ok-ww/working/stealth.json`
   - 新增开关：`disable_shortcuts`、`guard_workshop_reload`、`safe_team_delete`
8. 包根目录新增：`LICENSE`、`NOTICE.md`、`CHANGELOG.md`、`README.md`、`首次使用.txt`
   等文档；开发记录自 v3.8.25.8 起放在 `docs/DEVLOG.md`（原名 `README.txt`，不随包分发）
9. `python/Lib/site-packages/websockets`（新增 17.4）
   - 从官方 v3.8.28 包补入，云游戏 DevTools 任务需要；`python312.dll` 与官方一致，
     python 目录其余部分未动

stealth 层的机制实现（identity / input / window / artifacts / capture / proc）未被修改，
本项目只在其上新增补丁文件与开关。

应用文件由官方 v3.8.28 包整体替换；除 `config.py` 的本地开关与版本号、`app.json` 的更新
方式、`stealth*` 相关文件与本文档外，其余均为官方原件。

## 三、对应源码

- **源码随包提供**：ok-ww 与队伍工坊插件均为 Python 源文件（`.py`），属 AGPL 定义的首选
  修改形式，可直接阅读与修改；本项目的新增部分（补丁、脚本、文档）同样以源码形式随包提供。
- 完整的版本历史与逐次改动见 `CHANGELOG.md` 与 `docs/GIT-LOG.md`。
- 公开仓库地址：https://github.com/Moore-king/OKWW-GB

## 四、免责

本包为非官方整合版，与 ok-ww 作者、stealth 层作者、队伍工坊插件作者均无隶属关系，未获其
背书。使用自动化工具可能违反游戏服务条款并导致账号处罚，风险自负。本包按“现状”提供，
不附带任何明示或暗示的担保。
