"""F2 素材获取列表的稳健选择：按 Boss 名称找行，按实际行数兜底。

背景（2026-12-24 群友实测 v3.8.37.03 + 维护者补充机制）：
- 游戏每版会提前开放新/复刻角色材料首领，排在列表最上面的「限时提前开放」分组
  （按钮是「直接挑战」）；玩家去过该副本解锁传送点后，该分组消失，首领回到地区
  默认顺序。所以列表的行数、分组、同一 Boss 的位置都会随账号状态变化；
- 旧 click_on_book_target 按写死的 total_number=20 和固定行距推算滚动位置，遇到
  「限时提前开放」/地区分组整体错位：选第 7 个点到第 8 个、第 5/6 个报「滚动后
  仍找不到前往挑战按钮」。
- 现在优先按名字模糊匹配（容 OCR 错 1 字；同一 Boss 若在「限时提前开放」和地区各
  出现一行，取可点的、最像的、靠上的那行），名字为空 / 外文客户端才按实际显示的
  第 N 个可点 Boss 数（跳过分组标题；梦魇聚落不计入特异梦魇序号）。

做法来自 coco-ww v2.0.10（id 2026-12-24 同步）：OCR 读每行 Boss 名、模板认右侧
按钮，每个按钮归给它上方最近的名字；分组标题/提示条没有按钮自动不算；翻页优先
点列表滚动条，滚不动再换位置滚轮。

2026-12-25 补「限时提前开放」两条路径（对齐上游 PR #1962 思路）：
- 点「直接挑战」后游戏可能先弹「提前到达目标位置可能影响剧情体验，是否确认前往？」
  （中文客户端，OCR 文案 + 左取消右确认核对后才点确认，点前重读一帧）；
- 确认后讨伐强敌可能直接加载进副本、跳过地图和编队界面（FarmEchoTask.wait_book_destination
  检测到已进副本返回 DIRECT_REALM）；列表还开着时用 boss_proceed 挡住会误匹配的界面特征。
"""

from __future__ import annotations

from collections import namedtuple

import numpy as np

from ok import Logger

from src.task import BossBook

logger = Logger.get_logger(__name__)

BookRow = namedtuple('BookRow', 'name y btn nest kind')
BookButton = namedtuple('BookButton', 'cy box kind')
BookPage = namedtuple('BookPage', 'rows sig text_ys')
BookBar = namedtuple('BookBar', 'top bottom track_top')

# 右边整块列表（避开左侧分类菜单）
BOOK_NAME_BOX = (0.40, 0.10, 0.80, 0.97)
BOOK_BUTTON_BOX = (0.86, 0.10, 0.985, 0.97)
BOOK_LABEL_BOX = (0.84, 0.10, 0.985, 0.97)
BOOK_ROW_SPAN = 0.095
BOOK_BUTTON_MERGE = 0.03
BOOK_SCROLL_TICKS = 10
BOOK_TICK_H = 0.0244
BOOK_ROW_FULL_H = 0.10
BOOK_FIXED_DY = 0.003
BOOK_SCROLL_XS = (0.56, 0.42)
BOOK_BAR_X = 2491.5 / 2560
BOOK_BAR_END = 1277 / 1440
BOOK_BAR_LAST = 1268 / 1440
BOOK_BAR_SLACK = 8 / 1440
TEAM_SCREENS = ('team_start_challenge', 'team_close')


def _new_book_scan(keep=None):
    scan = {'seen': [], 'nests': set(), 'reads': {}, 'screens': {}, 'no_button': set(), 'fixed_y': [],
            'prev': None, 'scroll_xs': list(BOOK_SCROLL_XS)}
    if keep:
        scan['no_button'] |= keep['no_button']
        for key in ('fixed_y', 'prev', 'scroll_xs'):
            scan[key] = keep[key]
    return scan


def _read_book_buttons(task):
    found = [BookButton((b.y + b.height / 2) / task.height, b, None)
             for b in task.find_feature('boss_proceed', box=task.box_of_screen(*BOOK_BUTTON_BOX),
                                        threshold=0.8) or []]
    for t in task.ocr(*BOOK_LABEL_BOX, name='boss_book_buttons') or []:
        kind = BossBook.button_kind(t.name)
        if kind is None:
            continue
        cy = (t.y + t.height / 2) / task.height
        i = next((i for i, b in enumerate(found) if abs(b.cy - cy) <= BOOK_BUTTON_MERGE), None)
        if i is None:
            found.append(BookButton(cy, t, kind))
        else:
            found[i] = found[i]._replace(kind=kind)
    return sorted(found, key=lambda b: b.cy)


def _note_fixed_texts(task, scan, names, buttons):
    cur = [(BossBook.norm(t.name), t.y / task.height) for t in names]
    cur_buttons = tuple(round(b.cy, 3) for b in buttons)
    prev = scan.get('prev')
    scan['prev'] = (cur, cur_buttons)
    if not prev or not prev[1] or not cur_buttons or cur_buttons == prev[1]:
        return
    for text, y in cur:
        if any(abs(y - py) <= BOOK_FIXED_DY and BossBook.similar_text(text, ptext) for ptext, py in prev[0]):
            if not any(abs(y - fy) <= BOOK_FIXED_DY for fy in scan['fixed_y']):
                scan['fixed_y'].append(y)
                logger.info(f'boss book: text at y={y:.3f} does not scroll ({text}), not a boss row')


def _read_book_rows(task, scan=None):
    texts = sorted(task.ocr(*BOOK_NAME_BOX, name='boss_book_names') or [], key=lambda b: b.y)
    buttons = _read_book_buttons(task)
    cjk_only = task.game_lang == 'zh_CN'
    fixed_y = []
    if scan is not None:
        _note_fixed_texts(task, scan, [t for t in texts if BossBook.is_candidate_text(t.name, cjk_only)], buttons)
        fixed_y = scan['fixed_y']
    texts = [t for t in texts if not any(abs(t.y / task.height - fy) <= BOOK_FIXED_DY for fy in fixed_y)]
    progress = [t.y / task.height for t in texts
                if BossBook.is_progress_text(t.name) and not BossBook.is_banner_text(t.name)]
    names = [t for t in texts if BossBook.is_candidate_text(t.name, cjk_only) and not BossBook.is_banner_text(t.name)]
    owner = {}
    for button in buttons:
        above = [i for i, t in enumerate(names) if 0 <= button.cy - t.y / task.height <= BOOK_ROW_SPAN]
        if above:
            owner.setdefault(max(above, key=lambda i: names[i].y), button)
    rows = []
    for i, t in enumerate(names):
        ty = t.y / task.height
        button = owner.get(i)
        nest = '聚落' in t.name or any(0.03 <= py - ty <= 0.10 for py in progress)
        rows.append(BookRow(t.name, ty, button.box if button else None, nest, button.kind if button else None))
    sig = (tuple(round(b.cy, 2) for b in buttons),
           tuple(BossBook.norm(r.name) for r in rows if r.btn is not None))
    return BookPage(rows, sig, [t.y / task.height for t in texts if not BossBook.is_banner_text(t.name)])


def _book_scroll_y(page):
    ys = [r.y for r in page.rows if r.btn is not None] or [r.y for r in page.rows]
    if not ys:
        return 0.6
    return min(0.92, (min(ys) + max(ys)) / 2 + 0.04)


def _book_scroll_ticks(page):
    ys = [r.y for r in page.rows if r.btn is not None] or [r.y for r in page.rows]
    if not ys or not page.text_ys:
        return BOOK_SCROLL_TICKS
    shown = max(page.text_ys) - min(ys)
    return max(2, min(BOOK_SCROLL_TICKS, int((shown - BOOK_ROW_FULL_H) / BOOK_TICK_H)))


def _target_rows(rows, category, target):
    """本页名字对得上 target 的行 [(距离, 行)]。只差一个字的另一个 Boss 不算。"""
    others = [n for n in BossBook.known_names(category) if not BossBook.same_name(n, target)]
    hits = []
    for row in rows:
        d = BossBook.match_distance(row.name, target)
        if d is None or (d > 0 and BossBook.nearer_to_other(row.name, d, others)):
            continue
        hits.append((d, row))
    return hits


def _scan_book_page(task, scan, category, target='', frames=1):
    first = None
    for i in range(frames):
        if i:
            task.sleep(0.3)
        task.next_frame()
        page = _read_book_rows(task, scan)
        first = first or page
        for row in page.rows:
            if row.btn is None:
                continue
            key = BossBook.norm(row.name)
            if row.nest:
                scan['nests'].add(key)
            scan['reads'][key] = scan['reads'].get(key, 0) + 1
            scan['screens'].setdefault(key, set()).add(page.sig[0] if page.sig else ())
            if not any(BossBook.same_name(row.name, s) for s in scan['seen']):
                scan['seen'].append(row.name)
        if target:
            # 看到目标行但没按钮（多半没解锁），且它下面还有别的可点行 → 报错时说清楚
            for _, row in _target_rows(page.rows, category, target):
                if row.btn is None and any(r.btn is not None and r.y > row.y for r in page.rows):
                    scan['no_button'].add(BossBook.display_name(row.name))
    return first


def _book_bar(task):
    frame = task.frame
    if frame is None:
        return None
    h, w = frame.shape[:2]

    def strip(x1, x2):
        part = frame[:int(BOOK_BAR_END * h), round(x1 * w / 2560):round(x2 * w / 2560), :3]
        return part.astype(np.float32).mean(axis=(1, 2))

    middle, side = strip(2490, 2494), np.minimum(strip(2480, 2485), strip(2499, 2504))
    thumb = (middle > 200) & (middle < 232) & (middle - side > 25)
    edges = np.flatnonzero(np.diff(np.concatenate(([0], thumb.astype(np.int8), [0]))))
    if not len(edges):
        return None
    top, bottom = max(zip(edges[::2], edges[1::2]), key=lambda r: r[1] - r[0])
    if bottom - top < 0.015 * h:
        return None
    track, y = top, top
    while y > 0 and track - y < 3:
        y -= 1
        if side[y] - middle[y] > 8:
            track = y
    return BookBar(float(top / h), float(bottom / h), float(track / h))


def _book_bar_target(task, up):
    bar = _book_bar(task)
    if bar is None:
        return None
    if up:
        return bar.track_top + 5 / 1440 if bar.top - bar.track_top > BOOK_BAR_SLACK else None
    if bar.bottom > BOOK_BAR_LAST - BOOK_BAR_SLACK:
        return None
    view = BOOK_BAR_END - bar.track_top
    step = max(0.1, (view - BOOK_ROW_FULL_H) / 2.2 / view) * (bar.bottom - bar.top)
    return min(BOOK_BAR_LAST, bar.bottom + step)


def _scroll_book(task, scan, page, ticks, x=None):
    bar_y = _book_bar_target(task, ticks > 0) if x is None else None
    if bar_y is not None:
        task.click_relative(BOOK_BAR_X, bar_y)
    else:
        task.scroll_relative(x or scan['scroll_xs'][0], _book_scroll_y(page), ticks)
    task.sleep(0.6)


def _scroll_book_retry(task, scan, page, ticks, read):
    alt = scan['scroll_xs'][1]
    logger.info(f'boss book: list did not move, scroll again at x={alt}')
    _scroll_book(task, scan, page, ticks, x=alt)
    new = read()
    if new.sig == page.sig:
        return None
    scan['scroll_xs'].reverse()
    return new


def _scroll_book_to_top(task, scan, page, max_scrolls=8):
    def at_top():
        bar = _book_bar(task)
        return bar is not None and bar.top - bar.track_top <= BOOK_BAR_SLACK

    def read():
        task.next_frame()
        return _read_book_rows(task, scan)

    moved = False
    if at_top():
        return moved, page.sig
    for _ in range(max_scrolls):
        _scroll_book(task, scan, page, BOOK_SCROLL_TICKS * 3)
        new = read()
        if new.sig == page.sig and not moved:
            new = _scroll_book_retry(task, scan, page, BOOK_SCROLL_TICKS * 3, read) or new
        if new.sig == page.sig:
            break
        moved, page = True, new
        if at_top():
            break
    return moved, page.sig


def _pick_book_row(rows, category, target, serial, scan):
    """本页能点的目标行 BookRow，没有返回 None。"""
    if target:
        # 同一 Boss 可能出现两次（「限时提前开放」一行 + 地区一行）：取有按钮的、最像的、靠上的
        hits = [(d, row) for d, row in _target_rows(rows, category, target) if row.btn is not None]
        return min(hits, key=lambda h: (h[0], h[1].y))[1] if hits else None
    eligible = [s for s in scan['seen']
                if not (category == 'mengyan' and BossBook.norm(s) in scan['nests'])]
    if serial < 1 or len(eligible) < serial:
        return None
    want = eligible[serial - 1]
    return next((row for row in rows if row.btn is not None and BossBook.same_name(row.name, want)), None)


def _learn_book_names(task, category, scan):
    if task.game_lang != 'zh_CN':
        return
    # 学新名字：同一滚动位置连读两帧只算同一屏；要跨不同滚动位置都读到才学；2 字名要多屏才认（防「日日」这类误读）。
    stable = []
    for s in scan['seen']:
        key = BossBook.norm(s)
        if not key or key in scan['nests']:
            continue
        need = 2 if len(key) >= 3 else 3
        if len(scan.get('screens', {}).get(key, ())) >= need:
            stable.append(s)
    new_names = BossBook.learn_names(category, stable)
    if new_names:
        logger.info(f'boss book: new bosses found {new_names}, restart to pick them')


def _click_hit(task, category, hit):
    label = BossBook.option_label(category, BossBook.display_name(hit.name))
    button = BossBook.BUTTON_LABEL.get(hit.kind, '按钮')
    task.log_info(task.tr('boss book: clicked {name} ({button})').format(name=label, button=button))
    logger.info(f'boss book: row {hit.name} y={hit.y:.3f} kind={hit.kind} box={hit.btn}')
    draw = getattr(task, 'draw_boxes', None)
    if callable(draw):
        try:
            draw(boxes=hit.btn, color='red')
        except Exception:
            pass
    task.click(hit.btn, after_sleep=1)
    waiter = getattr(task, 'wait_book_destination', None)
    if callable(waiter):
        result = waiter(hit)
        if result is not None:
            return result
    feature = task.wait_feature(['fast_travel_custom', 'gray_teleport', 'remove_custom', *TEAM_SCREENS],
                                time_out=10, settle_time=0.5, raise_if_not_found=False)
    if not feature:
        raise Exception(task.tr('boss book: clicked {button}, but neither map nor challenge screen opened').format(
            button=button))
    return feature.name in TEAM_SCREENS


def click_book_target_by_name(task, category, target='', serial=0, max_pages=30):
    """在已打开的素材获取分类里找 Boss 点击。

    target 非空：按名字模糊匹配（不受「限时提前开放」置顶/移回原地区影响）；
    target 为空：按从上到下第 serial 个可点 Boss 数（首页数起，跳过分组标题；
    梦魇聚落不计入特异梦魇序号；外文客户端走这条）。
    点完等地图/队伍界面；返回 True=进了队伍/等级界面（挑战入口），False=地图传送入口；
    讨伐强敌「限时提前开放」确认提示后直达副本时返回 FarmEchoTask.DIRECT_REALM（视为已进副本）。
    """
    serial = serial if isinstance(serial, int) and serial >= 1 else 1
    task.sleep(0.5)
    scan = _new_book_scan()
    # 最上面两行只在第一屏出现，多读一帧凑够 2 次（新 Boss 一般排在最上面）
    page = _scan_book_page(task, scan, category, target, frames=2)
    hit = _pick_book_row(page.rows, category, target, serial, scan)
    if hit is None:
        moved, sig = _scroll_book_to_top(task, scan, page)
        if moved:
            logger.info('boss book: list was not at top, scrolled up and read again')
            scan = _new_book_scan(keep=scan)
            page = _scan_book_page(task, scan, category, target, frames=2)
        hit = _pick_book_row(page.rows, category, target, serial, scan)
    sig = page.sig
    budget = max_pages * BOOK_SCROLL_TICKS
    while hit is None and budget > 0:
        ticks = min(_book_scroll_ticks(page), budget)
        budget -= ticks
        _scroll_book(task, scan, page, -ticks)
        new = _scan_book_page(task, scan, category, target)
        if new.sig == sig:
            new = _scroll_book_retry(task, scan, page, -ticks,
                                     lambda: _scan_book_page(task, scan, category, target)) or new
        page = new
        hit = _pick_book_row(page.rows, category, target, serial, scan)
        if hit is None and page.sig == sig:
            break
        sig = page.sig
    _learn_book_names(task, category, scan)
    if hit is not None:
        return _click_hit(task, category, hit)
    wanted = BossBook.option_label(category, BossBook.realm_of(target)) if target else f'#{serial}'
    if scan['no_button']:
        raise Exception(task.tr('boss book: {wanted} is in the list but has no Go/Challenge button').format(
            wanted=wanted))
    names = '、'.join(BossBook.option_label(category, BossBook.display_name(s)) for s in scan['seen'])
    if target and BossBook.forget_name(category, BossBook.realm_of(target)):
        logger.info(f'boss book: forgot learned name {BossBook.realm_of(target)!r}, not in the list')
    raise Exception(task.tr('boss book: {wanted} not found, list has: {names}').format(
        wanted=wanted, names=names or '-'))


def click_book_target_by_serial(task, category, serial, max_pages=30):
    """兼容旧调用：按从上到下第 serial 个可点 Boss 点（等价于 target 为空）。"""
    return click_book_target_by_name(task, category, target='', serial=serial, max_pages=max_pages)
