"""低风险行为节奏层：等待双侧有界抖动 + 非战斗档偶发停顿。

设计边界（2026-12-24 维护者批准"先做低风险代码层"）：
* 只处理任务衔接等待 ``TaskExecutor.sleep`` 的时长——本就等待的流程；
* **短档/微档（战斗内技能间隔、转身缓冲）绝不提前**（early=0），保持原有只加不减；
* 只有中档（2~5s）与超长档（>=5s，纯流程间隔）允许"小幅提前 + 较大延后"双侧分布：
  方向 50/50，提前幅度受 early 上限约束且不低于原时长的 50%；延后沿用 Beta(1.2,4) 重尾；
* 偶发停顿/周期长停顿只加在中档/超长档（非战斗流程），不改变关键动作顺序、不注入错点；
* 所有参数 ``behavior.*`` 可调，0 关闭；异常不影响正常 sleep。
"""
from __future__ import annotations

import math as _math
import random

_FLOW_SLEEPS = 0  # 中档/超长档等待计数（用于"每隔一段时间较长停顿"）


def reset_counters() -> None:
    global _FLOW_SLEEPS
    _FLOW_SLEEPS = 0


def flow_sleep_count() -> int:
    return _FLOW_SLEEPS


def beta_factor(rng: random.Random) -> float:
    """截断 Beta(1.2, 4) 重尾（多数偏小、偶发顶到上限），沿用 v3.8.31.06 分布。"""
    return min(rng.betavariate(1.2, 4.0) * 0.6, 1.0)


def _get(key: str, default):
    try:
        from stealthfw import setting
        value = setting("behavior." + key)
    except Exception:  # noqa: BLE001
        value = None
    return default if value is None else value


def _float(key: str, default: float) -> float:
    try:
        return float(_get(key, default))
    except (TypeError, ValueError):
        return default


def _int(key: str, default: int) -> int:
    try:
        return int(float(_get(key, default)))
    except (TypeError, ValueError):
        return default


def _pair_ms(key: str, default) -> tuple[float, float]:
    raw = _get(key, default)
    try:
        low, high = float(raw[0]), float(raw[1])
    except (TypeError, ValueError, IndexError):
        low, high = float(default[0]), float(default[1])
    low = max(0.0, low)
    high = max(low, high)
    return low, high


def _lognormal_ms(rng: random.Random, low_ms: float, high_ms: float) -> float:
    """在 [low_ms, high_ms] 内按对数正态（几何中心为中位数）取一个毫秒值。"""
    if high_ms <= 0:
        return 0.0
    low = max(0.0, min(low_ms, high_ms))
    high = max(low, high_ms)
    median = max((max(low, 1.0) * max(high, 1.0)) ** 0.5, 1.0)
    value = rng.lognormvariate(_math.log(median), 0.55)
    return min(max(value, max(low, 0.5)), high)


def adjust_wait(timeout: float, rng: random.Random | None = None,
                cfg: dict | None = None) -> tuple[float, dict]:
    """返回 (调整后的等待秒数, 元信息)。meta 供 behavior_stats 记录。

    支持 ``cfg`` 显式传参（测试/离线评估用）；缺省从 stealthfw behavior 配置读取。
    """
    global _FLOW_SLEEPS
    rng = rng or random
    # 先读配置（None 检查，0 是合法值）
    if cfg is not None:
        min_wait = float(cfg.get("task_wait_min_wait", 2.0))
        max_extra = float(cfg.get("task_wait_max_extra", 0.30))
        long_min = float(cfg.get("task_wait_long_min", 5.0))
        long_extra = float(cfg.get("task_wait_long_extra", 0.35))
        short_extra = float(cfg.get("task_wait_short_extra", 0.25))
        micro_min = float(cfg.get("task_wait_micro_min", 0.05))
        micro_extra = float(cfg.get("task_wait_micro_extra", 0.10))
        medium_early = float(cfg.get("task_wait_medium_early", 0.03))
        long_early = float(cfg.get("task_wait_long_early", 0.06))
        pause_prob = float(cfg.get("pause_prob", 0.06))
        pause_low, pause_high = (list(map(float, cfg.get("pause_ms", [100, 700]))) + [0, 0])[:2]
        rest_every = int(cfg.get("rest_every", 25) or 0)
        rest_low, rest_high = (list(map(float, cfg.get("rest_ms", [400, 1200]))) + [0, 0])[:2]
    else:
        min_wait = _float("task_wait_min_wait", 2.0)
        max_extra = _float("task_wait_max_extra", 0.30)
        long_min = _float("task_wait_long_min", 5.0)
        long_extra = _float("task_wait_long_extra", 0.35)
        short_extra = _float("task_wait_short_extra", 0.25)
        micro_min = _float("task_wait_micro_min", 0.05)
        micro_extra = _float("task_wait_micro_extra", 0.10)
        medium_early = _float("task_wait_medium_early", 0.03)
        long_early = _float("task_wait_long_early", 0.06)
        pause_prob = _float("pause_prob", 0.06)
        pause_low, pause_high = _pair_ms("pause_ms", [100, 700])
        rest_every = _int("rest_every", 25)
        rest_low, rest_high = _pair_ms("rest_ms", [400, 1200])
    pause_low, pause_high = max(0.0, pause_low), max(0.0, pause_high)
    if pause_high < pause_low:
        pause_low, pause_high = pause_high, pause_low
    rest_low, rest_high = max(0.0, rest_low), max(0.0, rest_high)
    if rest_high < rest_low:
        rest_low, rest_high = rest_high, rest_low

    meta = {"tier": "none", "early": False, "late": False, "jitter_s": 0.0,
            "pause_s": 0.0, "rest": False, "rest_s": 0.0}
    if timeout <= 0 or timeout < micro_min:
        return timeout, meta

    if timeout >= long_min:
        tier, late_cap, early_cap = "long", long_extra, long_early
    elif timeout >= min_wait:
        tier, late_cap, early_cap = "medium", max_extra, medium_early
    elif timeout >= min_wait / 4.0:
        tier, late_cap, early_cap = "short", short_extra, 0.0
    else:
        tier, late_cap, early_cap = "micro", micro_extra, 0.0
    meta["tier"] = tier
    late_cap = max(0.0, late_cap)
    early_cap = max(0.0, early_cap)

    adjusted = timeout
    if early_cap > 0 and rng.random() < 0.5:
        magnitude = beta_factor(rng) * early_cap
        adjusted = max(timeout * 0.5, timeout * (1.0 - magnitude))
        meta["early"] = True
    elif late_cap > 0:
        magnitude = beta_factor(rng) * late_cap
        adjusted = timeout * (1.0 + magnitude)
        meta["late"] = True
    meta["jitter_s"] = adjusted - timeout

    if tier in ("long", "medium"):
        _FLOW_SLEEPS += 1
        if pause_prob > 0 and rng.random() < pause_prob:
            pause_s = _lognormal_ms(rng, pause_low, pause_high) / 1000.0
            adjusted += pause_s
            meta["pause_s"] = pause_s
        if rest_every > 0 and rest_high > 0 and _FLOW_SLEEPS % rest_every == 0:
            rest_s = _lognormal_ms(rng, rest_low, rest_high) / 1000.0
            adjusted += rest_s
            meta["rest"] = True
            meta["rest_s"] = rest_s
    return adjusted, meta
