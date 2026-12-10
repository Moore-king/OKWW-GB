# 已知问题与限制

> 仅记录在仓库，不放进发行包、不上 README 首页。

## 1. 工坊切换队伍有短暂停顿

代码较长的队伍（60–100 KB）在编辑器里重绘时会有几百毫秒停顿。曾尝试对 >800 行的文档
关闭语法高亮，实测无效（说明瓶颈不在着色），已撤回。属 Qt 文本控件行为，不在本项目
改动范围。规避：切换前先停任务；或直接编辑文件而不在工坊里切换。

## 2. 卡死时抓不到 Python 堆栈

`stealth.json` 的 `identity.unlink_modules` 会把 `python312.dll` / `python3.dll` 从模块表
摘掉，外部工具（py-spy）因此认不出这是 Python 进程，报
`Failed to find python version from target process`。

需要抓栈时：把 `unlink_modules` 改成 `[]` → 重启复现 → `python tools\dump_hang.py` →
抓完改回。窗口卡死时进程内线程也会一起停，所以只能用这种外部方式。

## 3. 关闭时偶发多等（已缓解）

`bitblt_utils.try_delete_dc` 里的 `dc.DeleteDC()` 在个别驱动/窗口状态下会阻塞，导致关闭
流程停在原地，3 秒后被看门狗强杀。v3.8.25.6 起把该调用放进 daemon 线程并只等 0.5 秒，
卡住就放弃（进程即将结束，泄漏一个 DC 无实际影响）。
