"""启动时的低风险清理：旧日志 + 影子数量汇报（P0-2）。

旧的「每次启动换 seed」会让日志文件名每启一次换一个，宿主日志的午夜轮转
只能管住同名文件，于是 logs 目录里堆了几十个 random-xxxx.log 及备份。
现在 log_basename 按安装稳定，宿主自带的 TimedRotating 正常滚动（保留 7 份）；
这里把历史遗留的随机命名日志删掉，并报告当前影子数量。
"""

from __future__ import annotations

import logging
import os
import re

from stealthfw import naming

logger = logging.getLogger("stealthfw.maintenance")

# 历史 naming 池：runtime/session/service/activity/console-<4hex>.log[.YYYY-MM-DD]
_LOG_RE = re.compile(r"^(runtime|session|service|activity|console)-[0-9a-f]{4}(?:\.\d{4}-\d{2}-\d{2})?\.log$")
_KEEP_DAYS = 7          # 与宿主 TimedRotating backupCount=7 一致
_MAX_LOG_FILES = 12     # 当前日志基名最多保留 1 个现行 + 若干备份


def _app_root(app_root: str | None = None) -> str:
    return app_root or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def cleanup_logs(app_root: str | None = None) -> dict:
    """删掉旧随机命名日志与超量备份；返回统计。只碰 logs 目录里符合命名规则的文件。"""
    root = _app_root(app_root)
    logs = os.path.join(root, "logs")
    current = (naming.get("log_basename") or "") + ".log"
    removed = 0
    kept = 0
    if not os.path.isdir(logs):
        return {"removed": 0, "kept": 0, "current": current}
    entries = []
    try:
        with os.scandir(logs) as it:
            for entry in it:
                if not entry.is_file(follow_symlinks=False):
                    continue
                name = entry.name
                if not _LOG_RE.match(name):
                    continue
                if name == current or name.startswith(current + "."):
                    entries.append((entry.stat().st_mtime, entry.path))
                    continue
                # 历史随机名（或其它基名的旧日志）：稳定命名启用后不再有用
                try:
                    os.unlink(entry.path)
                    removed += 1
                except OSError:
                    pass
    except OSError:
        return {"removed": 0, "kept": 0, "current": current}
    entries.sort(reverse=True)
    # 当前基名：保留最新 N 份（宿主自身只维护 7 份，这里给旧版本多留一点余量不作恶）
    for _mtime, path in entries[:_MAX_LOG_FILES]:
        kept += 1
    for _mtime, path in entries[_MAX_LOG_FILES:]:
        try:
            os.unlink(path)
            removed += 1
        except OSError:
            kept += 1
    return {"removed": removed, "kept": kept, "current": current}


def cleanup_and_report(app_root: str | None = None) -> str:
    result = cleanup_logs(app_root)
    return f"removed={result['removed']} kept={result['kept']}"
