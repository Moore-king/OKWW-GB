# 贡献说明

感谢愿意帮忙。这个项目是 ok-ww 的整合包，**改动边界很清楚**，请先读一遍。

## 可以改

- `tools/`：升级、打包、取证脚本
- `stealthfw/`：运行时补丁（进程伪装、窗口、输入、日志、遥测等）
- `docs/`、`README.md`、`NOTICE.md`、`CHANGELOG.md`
- `ok-ww/data/apps/ok-ww/working/ok_import/`：队伍工坊插件

## 不要改

- `ok-ww/` 下的官方源文件（原则上不改）；确需兼容修复时，必须登记
  `tools/host_patches/`（manifest + `files/` 副本）并更新 `docs/OKWWGB-vs-upstream.md`；
  升级脚本会自动重打，官方改同一文件会拦下交由人工移植
- 游戏逻辑、识别模型、任务流程（仅限已登记的必要修复）

## stealthfw 有两份，必须一致

实际运行的代码是 `ok-ww/data/apps/ok-ww/working/stealthfw/`，
补装用的部署源是 `stealth/files/data/apps/ok-ww/working/stealthfw/`。

改完前者**必须**跑一次：

```bat
python tools\sync_framework.py
```

否则「stealthfw 被删掉后从部署源补装」会装回旧代码（CI 用 `--check` 卡住这种漂移）。

## 版本号

```
OKWW-GB 版本 = <ok-ww 官方版本>.<两位修订位>
```

- 上游发新版 → 版本变 `<新版本>.00`，修订位归零
- 只改本项目 → 修订位 +1（`v4.0.1.01`、`v4.0.1.02`……上限 `.99`）

修订位固定两位，不要写 `.1` 也不要写 `.001`：tag 按字符串排序，单位数会让 `.10` 排到
`.9` 前面。唯一实现在 `tools/version_rule.py`，别处不要再手写拼接。

改完必须让 `config.py` 与 `app.json` 的版本号一致，CI 会检查。

## 提交

- 一次提交做一件事，信息写清“改了什么 + 为什么”
- 涉及行为变化，请说明怎么验证的
- 提交前跑一次 `OKWW-GB 启动.cmd`，预检全绿

## 许可

本仓库按 AGPL-3.0 发布。提交 PR 即表示你同意以同一许可发布你的改动。
