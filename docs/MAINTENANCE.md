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
:: 影子：启动时自动清掉除当前外的本项目旧影子；手动检查用 python -m stealthfw cleanup --purge-others --dry-run
python tools\check_runtime_deps.py         :: 新增功能依赖是否齐（缺库拒绝打包）
python tools\stealth_selfcheck.py --skip-host  :: 隐蔽层 23 项自检（须全 PASS）
python tools\build_share_zip.py            :: 产出 dist\OKWW-GB_v<版本>_share.zip + .sha256
git push                                   :: 源码先推 master；Release 要等维护者当轮确认
python tools\publish_release.py --tag v3.8.31.04  :: 发布正文取 docs\release-notes\<tag>.md，自动传资产
```

> 以上构建/自检命令**必须用仓库内置运行时**跑：
> `ok-ww\data\apps\ok-ww\python\python.exe tools\<脚本>`（系统 python 缺内置
> 依赖会假报错）。同步上游后改了 `stealthfw/` 还必须先跑 `tools\sync_framework.py`。

## 发行说明（v3.8.31.04 起）

发布正文**只取 `docs\release-notes\<tag>.md`**（面向用户的干净措辞）——CHANGELOG
是开发向文档，绝不直接挂 Release 页（v3.8.31.01~.03 曾暴露内部词）。写发布版本时
同步写好对应发行说明；`check_release_ready.py` 会对"文件存在 + 无内部词（15 词
黑名单）"做 FAIL 级拦截。

## 发布后三源复核（硬步骤）

发完必须逐源独立复核并把结果**三个都列出来**（缺一不写结论）：

```
GitHub=远端 sha==本地？/ latest=新 tag？
CNB stable 的 okww-gb-win32-update.json 含新版本？
AtomGit stable 的 okww-gb-win32-update.json 含新版本？
```

raw 直链被限流（403）时用 `git clone --depth 1 --branch <分支>` 兜底验证，别在
raw 上死磕。dist 保留最近 4 版发行包（旧包配 .sha256），超期由 check_release_ready 提醒清理。

## 升级时容易漏的两件事

1. **官方包根新增的 `ok-ww-updater.cmd` / `pyappify-package.json` 不要带**：它们会激活
   pyappify 的整包自动更新，第一次运行就把 `config.py` 的 `plugin=True` 冲掉。
2. **新功能可能引入运行时缺的库**：例如 v3.8.28 的云游戏 DevTools 任务懒加载
   `websockets`。先比对官方包与本地 `python312.dll` 的哈希；一致就只把缺的
   `site-packages/<库>` 补进本地运行时，不要整目录替换 python。

## 发版前必须复验

升级后必须用管理员跑一次 `OKWW-GB 启动.cmd -NoLaunch` 复验预检，再发 Release。
未提权时 `elevated` 一项为红属正常；其余项必须为 `[ok]`。

`publish_release.py` 可重复执行（已存在的资产会跳过）；凭据直接用你 `git push` 时的那份，
也可以给 `GITHUB_TOKEN` 环境变量。

## 版本号规则

```
OKWW-GB 版本 = <ok-ww 官方版本>.<两位修订位>
```

- 上游发新版 → 本项目同步，版本变 `v<官方>.00`，修订位归零；
- 上游不变、本项目修改 → 修订位 +1：`v3.8.28.01`、`v3.8.28.02`……上限 `.99`，
  到上限必须升上游版本，**不允许**出现第三位修订（字符串序会再次错乱）。

规则的唯一实现在 `tools/version_rule.py`，`upgrade_from_zip.py` 与 CI 都走它；
不要在别处再手写一份版本号拼接逻辑。

改版本时同步这几个位置：`config.py` 的 `version`、`app.json` 的 `current_version`、
`CHANGELOG.md` 顶部当前版本与新增小节、`README.md` 的"当前"说明。
然后用 `build_share_zip.py` 重新打包（包名取 `config.py` 的版本），
`sha256sum` 生成同名 `.sha256`，最后 `publish_release.py` 发版。

## 发布纪律

**源码可以随时推 master；发 Release / 打 tag 必须先在本地验证并得到维护者同意。**
开发期间难免有错，把没验证的东西挂到 Releases 上，下载的人拿到的就是坏的。
流程固定为：改代码 → 本地验证（预检 12 项 + 实启动）→ 提交推送源码 → 维护者确认
→ 才执行 `build_share_zip.py` + `publish_release.py`。
