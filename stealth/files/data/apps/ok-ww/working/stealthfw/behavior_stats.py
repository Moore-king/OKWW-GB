"""行为观测（低风险代码层）：把每次运行的节奏统计落盘，先能看见"规律性"再调参。

只做只读观测与本地统计，不参与任务决策、不改任何等待行为：
* 会话：开始时间、持续时长；
* 任务顺序：任务切换时按序记录任务名（上限 200 个，去重相邻连续）；
* 等待：分档（long/medium/short/micro）次数、请求/实际秒数、提前/延后次数、停顿次数；
* 操作间隔：相邻两次任务等待的间隔、相邻两次输入消息的间隔（count/mean/median/p95/max）；
* 输入：消息总数。

落盘位置：``<working>/logs/behavior_stats.jsonl``（每会话一行 JSON，保留最近 N 行；
可用 ``behavior.stats_enabled=false`` 完全关闭）。用户数据区文件，不进更新清单。
"""
from __future__ import annotations

import atexit
import json
import os
import threading
import time
import uuid
from collections import deque

_MAX_SAMPLES = 4000
_lock = threading.RLock()
_transport = {
    "installed": False,
    "enabled": True,
    "path": None,
    "atexit": False,
    "session_id": None,
    "max_sessions": 200,
    "last_flush": 0.0,
}


def _new_session() -> dict:
    return {
        "id": uuid.uuid4().hex[:12],
        "started_at": time.time(),
        "started_mono": time.monotonic(),
        "tasks": [],
        "last_task": None,
        "sleep_count": 0,
        "requested_s": 0.0,
        "applied_s": 0.0,
        "early": 0,
        "late": 0,
        "pause_count": 0,
        "pause_s": 0.0,
        "rest_count": 0,
        "rest_s": 0.0,
        "by_tier": {},
        "sleep_intervals": deque(maxlen=_MAX_SAMPLES),
        "last_sleep_mono": None,
        "input_count": 0,
        "input_intervals": deque(maxlen=_MAX_SAMPLES),
        "last_input_mono": None,
    }


_session = _new_session()


def _setting(key: str, default):
    try:
        from stealthfw import setting
        value = setting(key)
    except Exception:  # noqa: BLE001
        value = None
    return default if value is None else value


def install(working_dir: str | None = None, enabled: bool | None = None,
            max_sessions: int | None = None) -> str:
    """在应用启动时调用一次；注册退出 flush。重复调用安全。"""
    try:
        if working_dir is None:
            from stealthfw import app_dir
            working_dir = app_dir()
        if enabled is None:
            enabled = bool(_setting("behavior.stats_enabled", True))
        if max_sessions is None:
            try:
                max_sessions = int(_setting("behavior.stats_max_sessions", 200))
            except (TypeError, ValueError):
                max_sessions = 200
        with _lock:
            _transport.update({
                "installed": True,
                "enabled": bool(enabled),
                "path": os.path.join(working_dir, "logs", "behavior_stats.jsonl"),
                "max_sessions": max(1, int(max_sessions)),
                "session_id": _session["id"],
                "last_flush": time.monotonic(),
            })
            if enabled and not _transport["atexit"]:
                atexit.register(flush)
                _transport["atexit"] = True
        return "enabled" if enabled else "disabled"
    except Exception:  # noqa: BLE001 - 观测绝不影响启动
        return "skipped"


def reset_session() -> None:
    """测试/新会话用：清空统计（保留传输配置）。"""
    global _session
    with _lock:
        _session = _new_session()
        if _transport.get("installed"):
            _transport["session_id"] = _session["id"]


def record_sleep(requested: float, applied: float, meta: dict | None,
                 task_name: str | None = None) -> None:
    if not _transport.get("installed") or not _transport.get("enabled"):
        return
    try:
        meta = meta or {}
        now = time.monotonic()
        with _lock:
            s = _session
            s["sleep_count"] += 1
            s["requested_s"] += max(0.0, float(requested or 0.0))
            s["applied_s"] += max(0.0, float(applied or 0.0))
            tier = str(meta.get("tier") or "none")
            cell = s["by_tier"].get(tier)
            if cell is None:
                cell = {"count": 0, "requested_s": 0.0, "applied_s": 0.0,
                        "early": 0, "late": 0}
                s["by_tier"][tier] = cell
            cell["count"] += 1
            cell["requested_s"] += max(0.0, float(requested or 0.0))
            cell["applied_s"] += max(0.0, float(applied or 0.0))
            if meta.get("early"):
                s["early"] += 1
                cell["early"] += 1
            if meta.get("late"):
                s["late"] += 1
                cell["late"] += 1
            if meta.get("pause_s"):
                s["pause_count"] += 1
                s["pause_s"] += float(meta["pause_s"])
            if meta.get("rest"):
                s["rest_count"] += 1
                s["rest_s"] += float(meta.get("rest_s") or 0.0)
            if s["last_sleep_mono"] is not None:
                s["sleep_intervals"].append(max(0.0, now - s["last_sleep_mono"]))
            s["last_sleep_mono"] = now
            if task_name and task_name != s["last_task"]:
                s["last_task"] = task_name
                if len(s["tasks"]) < 200:
                    s["tasks"].append(str(task_name))
            if now - float(_transport.get("last_flush") or 0.0) >= 900.0:
                _flush_locked()
    except Exception:  # noqa: BLE001
        pass


def record_input() -> None:
    if not _transport.get("installed") or not _transport.get("enabled"):
        return
    try:
        now = time.monotonic()
        with _lock:
            s = _session
            s["input_count"] += 1
            if s["last_input_mono"] is not None:
                s["input_intervals"].append(max(0.0, now - s["last_input_mono"]))
            s["last_input_mono"] = now
    except Exception:  # noqa: BLE001
        pass


def _stats(values, scale: float = 1.0, digits: int = 4) -> dict:
    data = sorted(float(v) * scale for v in values)
    n = len(data)
    if not n:
        return {"count": 0, "mean": None, "median": None, "p95": None, "max": None}

    def pct(p: float) -> float:
        idx = min(n - 1, max(0, int(round((n - 1) * p))))
        return data[idx]

    return {
        "count": n,
        "mean": round(sum(data) / n, digits),
        "median": round(pct(0.5), digits),
        "p95": round(pct(0.95), digits),
        "max": round(data[-1], digits),
    }


def snapshot() -> dict:
    with _lock:
        s = _session
        now = time.monotonic()
        by_tier = {}
        for tier, cell in s["by_tier"].items():
            by_tier[tier] = {
                "count": cell["count"],
                "requested_s": round(cell["requested_s"], 3),
                "applied_s": round(cell["applied_s"], 3),
                "early": cell["early"],
                "late": cell["late"],
            }
        return {
            "session_id": s["id"],
            "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
            "duration_s": round(now - s["started_mono"], 1),
            "tasks": list(s["tasks"]),
            "sleeps": {
                "count": s["sleep_count"],
                "requested_s": round(s["requested_s"], 3),
                "applied_s": round(s["applied_s"], 3),
                "early": s["early"],
                "late": s["late"],
                "pause_count": s["pause_count"],
                "pause_s": round(s["pause_s"], 3),
                "rest_count": s["rest_count"],
                "rest_s": round(s["rest_s"], 3),
            },
            "by_tier": by_tier,
            "sleep_interval_s": _stats(s["sleep_intervals"]),
            "inputs": {
                "count": s["input_count"],
                "interval_ms": _stats(s["input_intervals"], scale=1000.0, digits=2),
            },
        }


def _flush_locked() -> None:
    if not _transport.get("installed") or not _transport.get("enabled"):
        return
    path = _transport.get("path")
    if not path:
        return
    payload = snapshot()
    sid = payload["session_id"]
    lines: list[str] = []
    if os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8") as fh:
                for raw in fh:
                    raw = raw.strip()
                    if not raw:
                        continue
                    try:
                        if json.loads(raw).get("session_id") == sid:
                            continue
                    except ValueError:
                        pass
                    lines.append(raw)
        except OSError:
            lines = []
    lines.append(json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    keep = max(1, int(_transport.get("max_sessions") or 200))
    lines = lines[-keep:]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")
    os.replace(tmp, path)
    _transport["last_flush"] = time.monotonic()


def flush() -> bool:
    try:
        with _lock:
            _flush_locked()
        return True
    except Exception:  # noqa: BLE001
        return False
