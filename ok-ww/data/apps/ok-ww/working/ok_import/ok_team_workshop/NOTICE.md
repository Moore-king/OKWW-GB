# 来源与修改说明

原项目：ok-oldking/ok-wuthering-waves
https://github.com/ok-oldking/ok-wuthering-waves

衍生文件：`WorkshopTab.py`
原路径：`src/gui/CharacterCodeTab.py`
来源：本机 OK-WW 安装目录保留的源码。
本机更新仓库中最后修改该文件的提交：`b32c5025afccb3c6a8d870d0e8b11e30dbe07c19`。
该提交仅作为来源线索；未验证更新镜像提交与公共 GitHub 提交逐字节一致。

本衍生版本整理日期：2026-11-04。
修改：复制并重命名页面模块供插件加载；页面标题改为「队伍工坊」；索引和单队伍接口改为公开 GitHub raw 地址；下载优先使用 `rawUrl`；添加插件 manifest、打包与发布流程。
其余界面与队伍处理逻辑沿用原文件，主程序接口由用户安装的 OK-WW 提供。

兼容层（1.1.2 起）：`TeamCodeCompat.py` 为本仓库新增代码（`WorkshopExtras.py` 自更新模块已于 v1.4.1 删除，插件内不包含任何自更新入口）。
`vendor/CustomCharLoader.py` 复制自同一项目提交 `21829df6` 的 `src/char/CustomCharLoader.py`（该功能最后一个完整版本），仅在宿主删除该模块时作为兜底加载，许可证同上（AGPL-3.0）。

- v1.4.0（2027-01-01）起以 [wk321425/coco-ww](https://github.com/wk321425/coco-ww) v4.0.18 的
  `src/gui/CharacterCodeTab.py` 为对照基线（页签界面与队伍数据模型逐项对齐；独立插件外壳、多源工坊索引、
  导入前预检等 OKWW-GB 适配改动见仓库 `docs/对上游coco-ww的改动总账.md`）。`vendor/` 下
  `CustomCharLoader.py`、`TeamDetails.py`、`TeamVariants.py`、`MacroKit.py`、`team_details_i18n.py`、
  `builtin_code_history.json` 取自该版本（AGPL-3.0，作者乐山 / wk321425）：`TeamDetails.py` 内联了宿主
  ok-ww 没有的少量角色常量（四星名单/漂泊者形态/中文名），`CustomCharLoader.py` 改为指向同目录 `MacroKit.py`，
  `builtin_code_history.json` 追加 OKWW-GB 宿主内置角色代码摘要，其余为原样或按许可证保留说明的适配。

原项目公开仓库标示 AGPL-3.0；根目录 LICENSE.txt 为从原项目获取的许可证文本。
原作者及其他贡献者保留其代码版权。此仓库未包含游戏素材、主程序、用户配置或社区配队 ZIP。
