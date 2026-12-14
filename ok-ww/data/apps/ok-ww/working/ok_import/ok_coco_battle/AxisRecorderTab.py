import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
try:
    from coco_finder import install_finder, scan_ok_src
    scan_ok_src(_os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))))
    install_finder()
except Exception:
    pass

"""「跑轴复盘」页的插件入口。

页面实现留在 src/recorder/RecorderTab.py —— 它依赖 src.recorder 包里十几个
兄弟模块（recorder / AxisRecorder / live / media / runs / screenrec / rawinput /
latency / diagnostics / feedback / manual），整包搬进插件目录会破坏这些相对导入。
所以这里只做入口转发：插件目录在，页面在；插件目录删掉，页面一起消失。
"""

from src.recorder.RecorderTab import AxisRecorderTab  # noqa: F401

__all__ = ['AxisRecorderTab']