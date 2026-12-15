"""首次使用守则弹窗（应用目录里的自有模块，ok 之外）。

职责只有一件事：首次启动（或守则版本更新后首次启动）弹出使用守则，
用户明确同意才继续启动；不同意则立即结束进程。

- 弹窗用 Win32 MessageBoxW（Qt 的 QApplication 在 ok 框架内部才创建，
  这里不能依赖 Qt），置顶显示；
- 同意记录写入 configs/usage_agreement.flag（gitignore 覆盖的用户数据目录，
  不会进仓库）；删掉该文件即可重新弹出；
- 改动守则内容时把 AGREEMENT_VERSION 加一，老用户会重新看到弹窗。

接入方式（两个入口 main.py / stealth_main.py 均已接入）::

    from usage_agreement import ensure_agreement
    if not ensure_agreement():
        os._exit(0)  # 不同意：立即结束进程，不启动框架
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

# 守则内容或口径变更时 +1，已同意过的用户会重新看到弹窗
AGREEMENT_VERSION = "1.0"

_MARKER = os.path.join(HERE, "configs", "usage_agreement.flag")

AGREEMENT_TEXT = (
    "使用守则（首次使用必读）\n\n"
    "1. 本软件是本地画面识别自动化工具：通过截图识别与模拟后台按键操作本机游戏，"
    "不注入、不读取、不修改游戏进程与网络数据。\n\n"
    "2. 使用本软件可能违反游戏用户协议，由此产生的账号限制、封禁等一切后果由使用者本人承担。\n\n"
    "3. 请遵守以下使用守则，降低对游戏环境与他人的影响：\n"
    "    - 不要 7×24 小时挂机：把自动打本安排在你平时玩游戏的时段，不要通宵挂机；\n"
    "    - 用量节制：按自己的实际需求使用，不要长时间高频重复同一玩法；\n"
    "    - 小号先行：先用小号熟悉软件行为，确认无误再考虑用于其他账号；\n"
    "    - 接受残余风险：没有任何方法能保证账号绝对安全，谨防任何声称可以规避检测的说法。\n\n"
    "4. 本软件不提供、也不应被用于对抗游戏防护系统或破坏他人游戏体验的用途。\n\n"
    "5. 软件更新请只从官方发布渠道获取，谨防第三方捆绑。\n\n"
    "是否已阅读并同意以上守则？\n"
    "（同意后开始使用；不同意将退出软件。）"
)


def _marker_accepted():
    try:
        with open(_MARKER, "r", encoding="utf-8") as f:
            return json.load(f).get("version") == AGREEMENT_VERSION
    except (OSError, ValueError):
        return False


def _write_marker():
    os.makedirs(os.path.dirname(_MARKER), exist_ok=True)
    import time
    with open(_MARKER, "w", encoding="utf-8") as f:
        json.dump({"version": AGREEMENT_VERSION,
                   "accepted_at": int(time.time())}, f)


def _ask_native(title, text):
    """Win32 原生弹窗，返回 True=同意(IDYES)。不依赖 Qt，框架启动前可用。"""
    import ctypes
    MB_YESNO = 0x4
    MB_ICONWARNING = 0x30
    MB_TOPMOST = 0x40000
    MB_SETFOREGROUND = 0x10000
    r = ctypes.windll.user32.MessageBoxW(
        None, text, title, MB_YESNO | MB_ICONWARNING | MB_TOPMOST | MB_SETFOREGROUND)
    return r == 6  # IDYES


def ensure_agreement(quiet=False):
    """未同意过守则时弹窗询问。同意返回 True；不同意返回 False（调用方应立即退出进程）。

    quiet=True 时只检查不弹窗（供自检脚本使用）。
    """
    if _marker_accepted():
        return True
    if quiet:
        return False
    if _ask_native("OKWW-GB 使用守则 v%s" % AGREEMENT_VERSION, AGREEMENT_TEXT):
        _write_marker()
        return True
    return False


if __name__ == "__main__":
    ok = ensure_agreement()
    print("同意:", ok)
    if not ok:
        sys.exit(1)
