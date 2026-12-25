"""工坊导入队伍代码时的 COCO 引擎预检（v1.2.9 干跑 + v1.3.0 静态属性检查）。

OKWW-GB v4.0.1.13 起自动战斗 / 刷 4C 由 ok_coco_battle 插件的 COCO 引擎任务执行，
队伍代码在 coco 引擎里加载；加载失败时引擎按设计回退内置角色（只在日志里记一条
错误），玩家要等开打才发现宏没生效。这里在「导入前」分两层预检：

1. 干跑（v1.2.9）：用 coco 引擎自己的加载器（rewrite_team_code_imports + 类名 +
   BaseChar 继承校验）试加载每个角色的代码，抓语法错、import 不存在的 coco 模块/
   角色、类名不对、未继承 coco_src.char.BaseChar、角色不在引擎角色表里、导入期异常。
2. 静态属性检查（v1.3.0）：不执行代码，只用 AST 看宏里读取的 `self.<属性/方法>`
   是否在类内或任一基类（BaseChar / 原生角色 / MacroKit 等）里真实存在——旧宏
   调用已改名/删除的基类成员（`AttributeError: 'X' object has no attribute '...'`）
   只在实战 perform 时才触发，干跑加载成功是拦不住的，这一层正好补上。
   动态属性（`setattr(self, ...)` / `self.__dict__` / `__getattr__`）视为已定义，
   宁可漏报不误报；结果仅列出并让用户确认「仍然导入 / 取消」，不阻断导入。

预检拦不住：只有在实战运行期、依赖真实游戏状态才会走到的错误（条件分支没走到、
状态不符等），仍由引擎日志暴露。
"""
import ast
import inspect
import sys
import tempfile
from pathlib import Path

SKIPPED_REASON = 'ok_coco_battle 插件未加载，跳过 COCO 引擎预检'
MAX_STATIC_ISSUES = 8  # 每个角色最多列几条静态问题，避免刷屏

# 基类源码的属性集合缓存（(文件, 类名) -> set）；按进程持有，源码文件不变
_ATTR_CACHE = {}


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


def _parse_class_node(source, class_name):
    """解析源码里名为 class_name 的类定义节点；语法错返回 None（干跑阶段已报）。"""
    try:
        tree = ast.parse(source.replace('\r\n', '\n').replace('\r', '\n'))
    except SyntaxError:
        return None
    for item in tree.body:
        if isinstance(item, ast.ClassDef) and item.name == class_name:
            return item
    for item in ast.walk(tree):
        if isinstance(item, ast.ClassDef) and item.name == class_name:
            return item
    return None


def _walk_own_class(node):
    """遍历类内部节点，但不进入嵌套类定义（嵌套类的 self 是另一套属性）。"""
    stack = list(ast.iter_child_nodes(node))
    while stack:
        current = stack.pop()
        if isinstance(current, ast.ClassDef):
            continue
        yield current
        stack.extend(ast.iter_child_nodes(current))


def _add_target_self_names(target, names):
    """把 `self.x = ...` / `self.x, self.y = ...` 这类赋值目标里的属性名收进 names。"""
    if isinstance(target, ast.Attribute):
        if isinstance(target.value, ast.Name) and target.value.id == 'self':
            names.add(target.attr)
    elif isinstance(target, (ast.Tuple, ast.List)):
        for element in target.elts:
            _add_target_self_names(element, names)
    elif isinstance(target, ast.Starred):
        _add_target_self_names(target.value, names)


def _dynamic_attribute_names(node):
    """动态设置属性时拿不准具体名字，按已定义处理（宁可漏报不误报）。"""
    names = set()
    for current in _walk_own_class(node):
        if isinstance(current, ast.Call):
            func = current.func
            # setattr(self, 'name', value)
            if (isinstance(func, ast.Name) and func.id == 'setattr' and len(current.args) >= 2
                    and isinstance(current.args[0], ast.Name) and current.args[0].id == 'self'
                    and isinstance(current.args[1], ast.Constant) and isinstance(current.args[1].value, str)):
                names.add(current.args[1].value)
            # self.__dict__.update({'name': value, ...})
            if (isinstance(func, ast.Attribute) and func.attr == 'update'
                    and _is_self_dict(func.value) and current.args
                    and isinstance(current.args[0], ast.Dict)):
                for key in current.args[0].keys:
                    if isinstance(key, ast.Constant) and isinstance(key.value, str):
                        names.add(key.value)
        elif isinstance(current, ast.Subscript) and _is_self_dict(current.value):
            key = current.slice
            if isinstance(key, ast.Constant) and isinstance(key.value, str):
                names.add(key.value)
    return names


def _is_self_dict(node):
    return (isinstance(node, ast.Attribute) and node.attr == '__dict__'
            and isinstance(node.value, ast.Name) and node.value.id == 'self')


def _defined_attrs(node):
    """类节点里定义的属性/方法名：类体成员 + 所有 `self.x =` 赋值 + 动态属性。"""
    names = set()
    for item in node.body:
        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
            names.add(item.name)
        elif isinstance(item, ast.Assign):
            for target in item.targets:
                if isinstance(target, ast.Name):
                    names.add(target.id)
        elif isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
            names.add(item.target.id)
    for current in _walk_own_class(node):
        if isinstance(current, ast.Assign):
            for target in current.targets:
                _add_target_self_names(target, names)
        elif isinstance(current, ast.AnnAssign):
            _add_target_self_names(current.target, names)
        elif isinstance(current, ast.AugAssign):
            _add_target_self_names(current.target, names)
    names |= _dynamic_attribute_names(node)
    return names


def _source_defined_attrs(cls):
    """从基类源码里收集它实例化时挂在 self 上的属性与类体成员。"""
    try:
        file = inspect.getsourcefile(cls)
    except (TypeError, OSError):
        file = None
    if not file:
        return set()
    key = (file, cls.__name__)
    if key in _ATTR_CACHE:
        return _ATTR_CACHE[key]
    attrs = set()
    try:
        source = Path(file).read_text(encoding='utf-8-sig')
    except OSError:
        source = ''
    if source:
        node = _parse_class_node(source, cls.__name__)
        if node is not None:
            attrs = _defined_attrs(node)
    _ATTR_CACHE[key] = attrs
    return attrs


def _self_attribute_reads(node):
    """类里所有 `self.<属性>` 读取位置（按行号排序）。"""
    reads = []
    for current in _walk_own_class(node):
        if (isinstance(current, ast.Attribute) and isinstance(current.ctx, ast.Load)
                and isinstance(current.value, ast.Name) and current.value.id == 'self'):
            reads.append((getattr(current, 'lineno', 0), current.attr))
    reads.sort()
    return reads


def static_self_attribute_issues(custom_cls, source):
    """静态检查：宏代码里的 `self.<属性/方法>` 是否真在类内或任一基类里存在。

    返回问题文案列表（空列表 = 没发现问题或拿不准）。只做 AST 检查、不执行代码；
    基类若有 `__getattr__` 动态代理、或类内用 setattr/__dict__ 动态设属性时按已定义
    处理，宁可漏报不误报。消息里的行号与源码（导入包里的原始行）一致。
    """
    node = _parse_class_node(source, custom_cls.__name__)
    if node is None:
        return []
    mro = getattr(custom_cls, '__mro__', (custom_cls,))
    for base in mro:
        if '__getattr__' in getattr(base, '__dict__', {}):
            return []  # 基类可动态响应任意属性名，静态判断无意义
    known = set()
    for base in mro:
        if base is object:
            continue
        known.update(name for name in dir(base) if isinstance(name, str))
        known.update(_source_defined_attrs(base))
    known.update(_defined_attrs(node))

    missing = []
    seen = set()
    for lineno, attr in _self_attribute_reads(node):
        if attr in known or attr in seen:
            continue
        if attr.startswith('__') and attr.endswith('__'):
            continue
        seen.add(attr)
        missing.append((lineno, attr))
    lines = [f'静态检查：第 {lineno} 行读取了未定义的 self.{attr}'
             f'（类内与基类均无此属性/方法；常见于旧宏调用了已改名或删除的基类成员）'
             for lineno, attr in missing[:MAX_STATIC_ISSUES]]
    if len(missing) > MAX_STATIC_ISSUES:
        lines.append(f'静态检查：另有 {len(missing) - MAX_STATIC_ISSUES} 个未定义属性未列出')
    return lines


def check_codes(codes, class_names=None):
    """用 coco 引擎加载器干跑 + 静态属性检查队伍代码，返回预检结果。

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
                custom_cls = loader._load_class_from_file(
                    registered[name], path, f'ok_workshop_precheck_{name}')
            except Exception as error:  # noqa: BLE001 代码本身的问题按条列出
                result['issues'].append((name, f'{type(error).__name__}: {error}'))
                continue
            try:
                for message in static_self_attribute_issues(custom_cls, code):
                    result['issues'].append((name, message))
            except Exception as error:  # noqa: BLE001 静态检查自身故障不能拦导入
                result.setdefault('static_error', f'{type(error).__name__}: {error}')
    if result['issues']:
        result['status'] = 'issues'
    return result
