"""工坊导入队伍代码时的 COCO 引擎干跑预检（v1.2.9）。

OKWW-GB v4.0.1.13 起自动战斗 / 刷 4C 由 ok_coco_battle 插件的 COCO 引擎任务执行，
队伍代码在 coco 引擎里加载；加载失败时引擎按设计回退内置角色（只在日志里记一条
错误），玩家要等开打才发现宏没生效。这里在「导入前」用 coco 引擎自己的加载器
（rewrite_team_code_imports + BaseChar 继承校验）试加载每个角色的代码，缺角色/
缺模块/语法错/类名错/继承错当场列出来给用户看。

预检能拦：语法错、import 不存在的 coco 模块或角色、类名不对、未继承
coco_src.char.BaseChar、角色不在 COCO 引擎角色表里、导入期执行出错。
预检拦不住：只在实战运行时才触发的属性/方法调用错误（如旧宏调用已改名的方法）。
"""
import sys
import tempfile
from pathlib import Path

SKIPPED_REASON = 'ok_coco_battle 插件未加载，跳过 COCO 引擎预检'


def _engine():
    """返回 coco 引擎的加载器/基类/角色表；插件未加载或导入失败返回 None。"""
    if 'coco_src' not in sys.modules:
        return None
    try:
        from coco_src.char import CustomCharLoader
        from coco_src.char.BaseChar import BaseChar
        from coco_src.char.CharFactory import char_dict
    except Exception:  # noqa: BLE001 预检依赖的引擎不可用就跳过，不拦导入
        return None
    return CustomCharLoader, BaseChar, char_dict


def check_codes(codes, class_names=None):
    """用 coco 引擎加载器干跑一遍队伍代码，返回预检结果。

    codes: {类名: 源码文本}；class_names: 队伍成员类名列表（缺省取 codes 的键）。
    返回 {'status': 'ok' | 'issues' | 'skipped', 'issues': [(类名, 错误文案)],
          'engine': 'coco_src' | None, 'reason': 可选说明}。
    """
    result = {'status': 'ok', 'issues': [], 'engine': None}
    engine = _engine()
    if engine is None:
        result['status'] = 'skipped'
        result['reason'] = SKIPPED_REASON
        return result
    loader, base_char, char_dict = engine
    result['engine'] = 'coco_src'
    registered = {info['cls'].__name__: info['cls'] for info in char_dict.values()}
    names = list(class_names) if class_names else list(codes or {})
    codes = codes or {}
    with tempfile.TemporaryDirectory(prefix='ok_workshop_precheck_') as temp_dir:
        for name in names:
            code = codes.get(name)
            if not isinstance(code, str) or not code.strip():
                result['issues'].append((name, '缺少该角色的代码'))
                continue
            if name not in registered:
                result['issues'].append((name, f'COCO 引擎没有角色 {name}（不在 coco_src 角色表里）'))
                continue
            path = Path(temp_dir) / f'{name}.py'
            try:
                path.write_text(code.replace('\r\n', '\n').replace('\r', '\n'), encoding='utf-8')
                # 与 coco 引擎真实加载路径一致：src→coco_src 改写 + 类名/BaseChar 继承校验；
                # 不写 custom_teams、不进引擎缓存，只做一次性的试加载。
                loader._load_class_from_file(registered[name], path, f'ok_workshop_precheck_{name}')
            except Exception as error:  # noqa: BLE001 代码本身的问题按条列出
                result['issues'].append((name, f'{type(error).__name__}: {error}'))
    if result['issues']:
        result['status'] = 'issues'
    return result
