"""Workshop-side team code plumbing for OKWW-GB.

ok-ww v3.8.4 (commit 52e80b9d) removed the "character code" feature together with
the Tacet Elimination task. 队伍工坊 still edits the same files under
``configs/custom_teams``, so the plugin restores the reader/loader pieces it needs
without editing anything in the ok-ww folder:

1. loader: keep the host modules if present, otherwise execute the vendored copies
   as ``src.char.CustomCharLoader`` / ``src.char.TeamDetails`` / ``src.char.TeamVariants``
   (coco-ww v4.0.18 semantics: team.json ``details``, custom_team_variants archive,
   shared-module inline/collapse, builtin code history; v1.4.0);
2. helper: attach ``apply_team_char_classes`` to ``src.char.CharFactory`` for the
   workshop page's own code-state/read/write helpers;
3. hook: disabled by default since v1.2.8.  OKWW-GB + ok_coco_battle v3.0.0 move
   all combat to the coco engine, which applies imported team code through its own
   loader (``coco_src.char.CustomCharLoader``).  The host ok-ww tasks keep their
   built-in characters; injecting coco team code into them crashes/misbehaves
   because the two character APIs differ.  ``ensure_load_hook`` is kept only for
   explicit opt-in tests/diagnostics.
"""
import functools
import importlib
import importlib.util
import inspect
import sys
from pathlib import Path

from ok import Logger

logger = Logger.get_logger(__name__)

HOOK_MARKER = '_ok_team_workshop_team_code_hook'
HELPER_MARKER = '_ok_team_workshop_team_code_helper'
LOADER_NAME = 'src.char.CustomCharLoader'
VENDOR_DIR = Path(__file__).with_name('vendor')
VENDOR_LOADER = VENDOR_DIR / 'CustomCharLoader.py'
LOADER_REQUIRED = (
    'load_team_char_class', 'normalize_team', 'save_team_code_as_import',
    'team_code_state', 'TEAM_CODE_MODE_IMPORT', 'TEAM_CODE_STATE_NONE',
    # v1.4.0 升到 coco-ww v4.0.18：缺这些说明加载到的还是旧内置副本
    'read_folder_char_code', 'inline_shared_modules', 'collapse_shared_modules',
    'export_custom_team', 'team_runs_custom_code',
)
# 依赖顺序：TeamDetails 不依赖别人，CustomCharLoader 要 TeamDetails，TeamVariants 要 CustomCharLoader
TEAM_MODULES = ('TeamDetails', 'CustomCharLoader', 'TeamVariants')


def find_tab_class(source):
    """Return the page class a plugin module defines (a CustomTab subclass).

    ``source`` is a module or its ``globals()`` dict, so callers work even when
    the module was executed by path without being registered in ``sys.modules``.
    """
    from ok.ui.qt.widget.CustomTab import CustomTab
    namespace = source if isinstance(source, dict) else vars(source)
    module_name = None if isinstance(source, dict) else getattr(source, '__name__', None)
    for value in namespace.values():
        if (isinstance(value, type) and value is not CustomTab
                and issubclass(value, CustomTab)
                and (module_name is None or value.__module__ == module_name)):
            return value
    return None


def load_sibling(name):
    """Load a module that ships next to this page, once per process."""
    module_name = 'ok_team_workshop_' + name.lower()
    module = sys.modules.get(module_name)
    if module is not None:
        return module
    path = Path(__file__).with_name(f'{name}.py')
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f'cannot load {path}')
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(module_name, None)
        raise
    return module


def _load_vendored_module(name):
    """把 vendor/<name>.py 装成 src.char.<name>；宿主没有这个模块时用。"""
    path = VENDOR_DIR / f'{name}.py'
    module_name = f'src.char.{name}'
    if not path.is_file():
        raise ImportError(f'no vendored character module at {path}')
    importlib.import_module('src.char')
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f'cannot load vendored module {path}')
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    try:
        spec.loader.exec_module(module)
        if name == 'CustomCharLoader':
            missing = [item for item in LOADER_REQUIRED if not hasattr(module, item)]
            if missing:
                raise ImportError(f'vendored character code loader lacks {missing}')
    except BaseException:
        sys.modules.pop(module_name, None)
        raise
    setattr(sys.modules['src.char'], name, module)
    return module


def ensure_team_module(name):
    """返回 src.char.<name>：宿主有就用宿主的，没有就给内置副本（与 coco-ww v4.0.18 同源）。"""
    module_name = f'src.char.{name}'
    module = sys.modules.get(module_name)
    if module is None:
        try:
            module = importlib.import_module(module_name)
            state = 'host'
        except ImportError:
            module = _load_vendored_module(name)
            logger.info(f'ok-workshop: hosting {module_name} from {VENDOR_DIR / (name + ".py")}')
            state = 'vendored'
    parent = sys.modules.get('src.char')
    if parent is not None and getattr(parent, name, None) is not module:
        setattr(parent, name, module)
    return state


def ensure_loader():
    """装好工坊要用的 src.char.TeamDetails / CustomCharLoader / TeamVariants。

    返回 ``vendored``（加载器用内置副本）或 ``host``（宿主自带加载器）。"""
    loader_state = None
    for name in TEAM_MODULES:
        state = ensure_team_module(name)
        if name == 'CustomCharLoader':
            loader_state = state
    return loader_state


def _make_apply_helper(char_dict, load_team_char_class, normalize_team):
    def apply_team_char_classes(task, chars):
        """Apply imported code once the complete three-character team is known."""
        if len(chars) != 3 or any(char is None for char in chars):
            return chars
        infos = [char_dict.get(char.char_name) for char in chars]
        if any(info is None for info in infos):
            return chars
        builtin_classes = [info['cls'] for info in infos]
        try:
            team = normalize_team(builtin_classes)
        except ValueError:
            return chars
        for index, (char, builtin_cls) in enumerate(zip(chars, builtin_classes)):
            try:
                desired_cls = load_team_char_class(builtin_cls, team)
                if type(char) is desired_cls:
                    continue
                replacement = desired_cls(
                    task,
                    char.index,
                    char_name=char.char_name,
                    confidence=char.confidence,
                    ring_index=char.ring_index,
                    char_type=char.char_type,
                    buff_time=char.buff_time,
                )
                replacement.__dict__.update(char.__dict__)
                chars[index] = replacement
            except Exception as error:
                logger.error(f'ok-workshop: imported code for {builtin_cls.__name__} not applied', error)
        return chars

    setattr(apply_team_char_classes, HELPER_MARKER, True)
    return apply_team_char_classes


def ensure_apply_helper():
    """Return how imported classes get applied: the host helper or an attached one."""
    factory = importlib.import_module('src.char.CharFactory')
    helper = getattr(factory, 'apply_team_char_classes', None)
    if helper is not None:
        return 'attached' if getattr(helper, HELPER_MARKER, False) else 'host'
    loader = importlib.import_module(LOADER_NAME)
    factory.apply_team_char_classes = _make_apply_helper(
        factory.char_dict, loader.load_team_char_class, loader.normalize_team)
    logger.info('ok-workshop: attached apply_team_char_classes to src.char.CharFactory')
    return 'attached'


def _apply_imported_team_code(task):
    chars = getattr(task, 'chars', None)
    if not chars or len(chars) != 3 or any(char is None for char in chars):
        return
    try:
        importlib.import_module('src.char.CharFactory').apply_team_char_classes(task, chars)
        # v3.8.3 applied the classes before the reset loop; mirror that order so a
        # custom class's own reset_state() runs on the replacement objects too.
        current = [char.is_current_char for char in chars]
        for char, is_current in zip(chars, current):
            char.reset_state()
            char.is_current_char = is_current
    except Exception as error:
        logger.error('ok-workshop: apply imported team code failed', error)


def _wrap_load_chars(load_chars):
    @functools.wraps(load_chars)
    def load_chars_with_team_code(self, *args, **kwargs):
        result = load_chars(self, *args, **kwargs)
        # load_chars returns None when it did not read a team from the screen, so
        # only touch the characters after a successful read.
        if result:
            _apply_imported_team_code(self)
        return result

    setattr(load_chars_with_team_code, HOOK_MARKER, True)
    return load_chars_with_team_code


def _code_mentions_apply(code):
    """字节码级检测：函数体内（含嵌套函数）是否引用 apply_team_char_classes。

    替代 inspect.getsource（2026-12-17）：getsource 读源码文本，框架字节码化
    （发行包删 .py 留 .pyc）后不可得——改为查 code 对象的 co_names/co_consts，
    源码形态与字节码形态下行为完全一致。
    """
    target = 'apply_team_char_classes'
    if target in code.co_names or target in code.co_consts:
        return True
    for const in code.co_consts:
        if hasattr(const, 'co_code') and _code_mentions_apply(const):
            return True
    return False


def _host_applies_team_code(load_chars):
    try:
        return _code_mentions_apply(load_chars.__code__)
    except AttributeError:
        return False


def ensure_load_hook():
    """Return how a fresh combat gets imported code: host, wrapped or already installed."""
    base_combat_task = importlib.import_module('src.task.BaseCombatTask').BaseCombatTask
    if getattr(base_combat_task, HOOK_MARKER, False):
        return 'already-installed'
    load_chars = base_combat_task.load_chars
    if _host_applies_team_code(load_chars):
        setattr(base_combat_task, HOOK_MARKER, True)
        return 'host'
    base_combat_task.load_chars = _wrap_load_chars(load_chars)
    setattr(base_combat_task, HOOK_MARKER, True)
    logger.info('ok-workshop: wrapped BaseCombatTask.load_chars for imported team code')
    return 'wrapped'


def install(hooks=False):
    """Install compatibility pieces; safe to call more than once.

    hooks=False（v1.2.8 起默认）: 只装 loader/helper（工坊页面自身读写/校验/切换状态
    依赖），跳过 ensure_load_hook() 的全局注入。OKWW-GB + ok_coco_battle v3.0.0 起战斗
    统一由 coco 引擎执行并在 coco 任务里加载队伍代码；宿主的 ok-ww 任务只用内置角色，
    不再接受 coco 队伍代码（接口不同，注入会 AttributeError / 乱轴）。
    """
    status = {
        'loader': ensure_loader(),
        'modules': [f'src.char.{name}' for name in TEAM_MODULES if f'src.char.{name}' in sys.modules],
        'helper': ensure_apply_helper(),
        'hook': ensure_load_hook() if hooks else 'disabled',
    }
    logger.info(f'ok-workshop compatibility: {status}')
    return status
