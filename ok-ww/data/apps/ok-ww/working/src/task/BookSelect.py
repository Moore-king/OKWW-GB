"""F2 素材获取列表的稳健选择（按序号数行，不依赖写死的列表总数/固定行号）。

修复旧 click_on_book_target 的两个问题（2026-12-24 群友实测 v3.8.37.03）：
1. 列表里加了「限时提前开放」和分组标题后，按总数 20 算的滚动位置整体错位，
   选第 7 个会点到第 8 个；
2. 第 5、6 个依赖 _first_scroll_target 的固定 4 行间距校验，一遇到分组标题就
   抛「滚动后仍找不到前往挑战按钮」。

做法来自 coco-ww v2.0.10（id 2026-12-24 同步）：OCR 读每行 Boss 名、模板认右侧
按钮，每个按钮归给它上方最近的名字；分组标题/提示条没有按钮自动不算；翻页优先
点列表滚动条，滚不动再换位置滚轮；按从上到下的顺序数第 N 个能点的名字。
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
_LEARNED = {}


def _new_book_scan(keep=None):
    scan = {'seen': [], 'nests': set(), 'reads': {}, 'no_button': set(), 'fixed_y': [],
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


def _scan_book_page(task, scan, category, frames=1):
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
            if not any(BossBook.same_name(row.name, s) for s in scan['seen']):
                scan['seen'].append(row.name)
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


def _pick_serial_row(rows, category, serial, scan):
    eligible = [s for s in scan['seen'] if not (category == 'mengyan' and BossBook.norm(s) in scan['nests'])]
    if serial < 1 or len(eligible) < serial:
        return None
    want = eligible[serial - 1]
    return next((row for row in rows if row.btn is not None and BossBook.same_name(row.name, want)), None)


def click_book_target_by_serial(task, category, serial, max_pages=30):
    """按从上到下的第 serial 个 Boss（跳过分组标题；梦魇聚落不计入特异梦魇序号）点击。

    点完照旧等地图/队伍界面；返回 True=进了队伍/等级界面（挑战入口），False=地图传送入口。
    """
    task.sleep(0.5)
    scan = _new_book_scan()
    page = _scan_book_page(task, scan, category, frames=2)
    hit = _pick_serial_row(page.rows, category, serial, scan)
    if hit is None:
        moved, sig = _scroll_book_to_top(task, scan, page)
        if moved:
            logger.info('boss book: list was not at top, scrolled up and read again')
            scan = _new_book_scan(keep=scan)
            page = _scan_book_page(task, scan, category, frames=2)
        hit = _pick_serial_row(page.rows, category, serial, scan)
    sig = page.sig
    budget = max_pages * BOOK_SCROLL_TICKS
    while hit is None and budget > 0:
        ticks = min(_book_scroll_ticks(page), budget)
        budget -= ticks
        _scroll_book(task, scan, page, -ticks)
        new = _scan_book_page(task, scan, category)
        if new.sig == sig:
            new = _scroll_book_retry(task, scan, page, -ticks,
                                     lambda: _scan_book_page(task, scan, category)) or new
        page = new
        hit = _pick_serial_row(page.rows, category, serial, scan)
        if hit is None and page.sig == sig:
            break
        sig = page.sig
    if hit is None:
        names = '、'.join(BossBook.display_name(s) for s in scan['seen'])
        raise Exception(task.tr('boss book: #{serial} not found, list has: {names}').format(
            serial=serial, names=names or '-'))
    task.log_info(task.tr('boss book: clicked #{serial} {name}').format(
        serial=serial, name=BossBook.display_name(hit.name)))
    logger.info(f'boss book: serial={serial} row={hit.name} y={hit.y:.3f} kind={hit.kind} box={hit.btn}')
    task.click(hit.btn, after_sleep=1)
    feature = task.wait_feature(['fast_travel_custom', 'gray_teleport', 'remove_custom', *TEAM_SCREENS],
                                time_out=10, settle_time=0.5, raise_if_not_found=False)
    if not feature:
        button = BossBook.BUTTON_LABEL.get(hit.kind, '按钮')
        raise Exception(task.tr('boss book: clicked {button}, but neither map nor challenge screen opened').format(
            button=button))
    return feature.name in TEAM_SCREENS
