# 维护者：升级与发版流程

> 本文件只给维护者看，不随发行包分发，也不在 README 首页展示。
> 面向使用者的说明在 `首次使用.txt`；版本历史在 `CHANGELOG.md`。

## 从官方整包升级

```bat
python tools\upgrade_from_zip.py "ok-ww-win32-China-full-v3.8.28.zip"        :: 先预览
python tools\upgrade_from_zip.py "ok-ww-win32-China-full-v3.8.28.zip" --apply :: 再执行
:: 若包内没有官方已删的本地文件，脚本会拦截；确认要删再加 --allow-delete
python -m stealthfw prepare --force        :: 在 working 目录下，重建影子启动器
python tools\sync_framework.py             :: 部署源同步（CI 会检查）
:: 影子：启动时自动清理孤儿；手动检查用 python -m stealthfw cleanup --dry-run
python tools\check_runtime_deps.py         :: 新增功能依赖是否齐（缺库拒绝打包）
python tools\build_share_zip.py            :: 产出 dist\OKWW-GB_v<版本>_share.zip + .sha256
git push && git push --tags
python tools\publish_release.py --tag v3.8.28.0   :: 说明取 CHANGELOG 对应小节，自动传资产
```

## 升级时容易漏的两件事

1. **官方包根新增的 `ok-ww-updater.cmd` / `pyappify-package.json` 不要带**：它们会激活
   pyappify 的整包自动更新，第一次运行就把 `config.py` 的 `plugin=True` 冲掉。
2. **新功能可能引入运行时缺的库**：例如 v3.8.28 的云游戏 DevTools 任务懒加载
   `websockets`。先比对官方包与本地 `python312.dll` 的哈希；一致就只把缺的
   `site-packages/<库>` 补进本地运行时，不要整目录替换 python。

## 发版前必须复验

升级后必须用管理员跑一次 `OKWW-GB 启动.cmd -NoLaunch` 复验 12 项预检，再发 Release。
未提权时 `elevated` 一项为红属正常；其余项必须为 `[ok]`。

`publish_release.py` 可重复执行（已存在的资产会跳过）；凭据直接用你 `git push` 时的那份，
也可以给 `GITHUB_TOKEN` 环境变量。

## 版本号规则

```
OKWW-GB 版本 = <ok-ww 官方版本>.<修订位>
```

- 上游发新版 → 本项目同步，版本变 `v<官方>.0`，修订位归零；
- 上游不变、本项目修改 → 修订位 +1。

改版本时同步这几个位置：`config.py` 的 `version`、`app.json` 的 `current_version`、
`CHANGELOG.md` 顶部当前版本与新增小节、`README.md` 的"当前"说明。
然后用 `build_share_zip.py` 重新打包（包名取 `config.py` 的版本），
`sha256sum` 生成同名 `.sha256`，最后 `publish_release.py` 发版。
