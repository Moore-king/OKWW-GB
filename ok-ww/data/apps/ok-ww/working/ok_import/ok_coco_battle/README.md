# ok_coco_battle — COCO 战斗引擎桥接插件

把 coco-ww 的战斗引擎与打本体系以**插件**形式接入 OKWW-GB：
深塔 / 矩阵 / 海墟自动打本走 coco 战斗引擎，其余任务与宿主文件零改动。

**准则：不动原版 ok-ww 任何文件。** 引擎以运行时命名空间开关的方式加载，
删除本插件目录即完全还原 ok 原版。

## 结构

```
ok_coco_battle/
├── manifest.json          # 插件清单（3 个打本任务 + 4 个页签）
├── coco_finder.py         # 运行时开关（MetaPathFinder 命名空间隔离）
├── settings.json          # 开关状态（coco_enabled，默认 false）
├── src_mirror/src/        # coco 战斗引擎镜像（106 文件）
├── HomeTab.py             # 首页
├── DashboardTab.py        # 详细面板
├── EndgameTab.py          # 自动打本（深塔/矩阵/海墟）
├── AxisRecorderTab.py     # 跑轴复盘入口
└── README.md
```

## 开关

插件目录 `settings.json` 的 `"coco_enabled"` 字段：

| 值 | 行为 |
|---|---|
| `false`（默认） | 平时模式：ok 原版战斗引擎，宿主零改动 |
| `true` | 打本模式：运行时加载 coco 引擎，打本任务走 coco |

改完保存后重启软件生效。

## 队伍数据

队伍代码与角色头像属于数据（非代码），安装时放入
`working\configs\custom_teams*` 与 `working\assets\char_heads\`
（用户数据区，软件内更新不会删除）。

## 依赖说明

页签内的打本编排（`src/endgame/*`）、跑轴复盘（`src/recorder/*`）等模块
以插件镜像形式提供；角色层（`src/char/*`）的引擎切换由 coco_finder 按
开关动态决定，宿主原版始终保留在磁盘上。
