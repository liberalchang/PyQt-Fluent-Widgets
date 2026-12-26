# coding:utf-8
"""
M12.4 可复用组件脚手架与结构校验工具（仅依赖标准库）。

依据 `docs/设计文档/M12核心架构与兼容迁移使用指南.md` 第 3 节规范生成：
- 公开入口与显式 ``__all__``（不修改顶层 ``qfluentwidgets/__init__.py``）
- 轻量纯数据类型（``models.py``，无 Qt / 重依赖）
- 可选第三方依赖边界适配器（``adapter.py``，按需解析、缺失时显式报错或确定性回退）
- 控件骨架（``widget.py``，订阅 ``designTokens``、``isValid`` 守卫、幂等 ``shutdown()``）
- 可运行最小示例（``example_<slug>.py``，支持离屏）
- 中文指南（``README.md``，含资源所有权矩阵与降级说明）
- 单元测试（``test_<slug>.py``，含 30 次创建销毁无订阅泄漏验证）

用法：
    python -B scripts/scaffold_component.py --name status_banner --class-name StatusBanner --out-dir tmp_banner
    python -B scripts/scaffold_component.py --validate tmp_banner --name status_banner
"""

from __future__ import annotations

import argparse
import ast
import keyword
from pathlib import Path
import re
import sys
from typing import Dict, List, Optional

_SNAKE_RE = re.compile(r"^[a-z][a-z0-9_]*$")
_CAMEL_RE = re.compile(r"^[A-Z][A-Za-z0-9]*$")
_FORBIDDEN_HEAVY_IMPORTS = (
    "numpy",
    "scipy",
    "vispy",
    "open3d",
    "PIL",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebEngineCore",
)


def _validate_names(slug: str, class_name: str) -> None:
    if not _SNAKE_RE.match(slug) or keyword.iskeyword(slug):
        raise ValueError(f"组件包名必须是合法的小写蛇形标识符，当前为: {slug!r}")
    if not _CAMEL_RE.match(class_name) or keyword.iskeyword(class_name):
        raise ValueError(f"组件类名必须是合法的 PascalCase 标识符，当前为: {class_name!r}")


def _to_pascal_case(slug: str) -> str:
    return "".join(part.capitalize() for part in slug.split("_") if part)


def _render_files(slug: str, class_name: str, optional_dep: str) -> Dict[str, str]:
    dep_key = optional_dep.strip() or "numpy"
    dep_pkg = dep_key.split(".")[0]

    init_py = f'''# coding:utf-8
"""{class_name} 组件公开入口（遵循 M12.4 显式导出规范）。"""

from .adapter import OptionalDependencyError, compute_summary, is_optional_backend_available
from .models import {class_name}Item, {class_name}Options, {class_name}State
from .widget import {class_name}

__all__ = [
    "{class_name}",
    "{class_name}Item",
    "{class_name}Options",
    "{class_name}State",
    "OptionalDependencyError",
    "compute_summary",
    "is_optional_backend_available",
]
'''

    models_py = f'''# coding:utf-8
"""{class_name} 轻量纯数据类型（无 Qt / 画布 / 第三方重依赖）。"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, Tuple


class {class_name}State(str, Enum):
    """组件显示状态枚举。"""

    IDLE = "idle"
    READY = "ready"
    DEGRADED = "degraded"


@dataclass(frozen=True)
class {class_name}Options:
    """组件配置选项。"""

    title: str = "{class_name}"
    refresh_interval_ms: int = 0
    allow_optional_backend: bool = True

    def normalized_interval(self) -> int:
        interval = int(self.refresh_interval_ms)
        if interval < 0:
            raise ValueError(f"refresh_interval_ms 必须 >= 0，当前为 {{self.refresh_interval_ms}}")
        return interval


@dataclass
class {class_name}Item:
    """轻量条目数据对象。"""

    item_id: str
    label: str
    values: Tuple[float, ...] = ()
    metadata: Dict[str, str] = field(default_factory=dict)
'''

    adapter_py = f'''# coding:utf-8
"""{class_name} 可选依赖边界适配器。

第三方依赖（示例：{dep_key!r}）仅在调用时按需解析，基础导入阶段不扫描也不导入。
"""

import importlib
import math
from typing import Any, Dict, Sequence


class OptionalDependencyError(RuntimeError):
    """缺少可选依赖时抛出的结构化异常。"""

    def __init__(self, dependency: str, hint: str = "") -> None:
        self.dependency = dependency
        self.hint = hint or f"请执行: pip install {{dependency}}"
        super().__init__(f"缺少可选依赖 {{dependency}}（建议：{{self.hint}}）")


def _load_optional_backend(dependency: str = "{dep_key}") -> Any:
    """按需导入可选依赖；缺失时抛出结构化异常。"""
    try:
        return importlib.import_module(dependency)
    except ImportError as exc:
        raise OptionalDependencyError(dependency) from exc


def is_optional_backend_available(dependency: str = "{dep_key}") -> bool:
    """检查可选依赖是否可用（仅在显式调用时探测）。"""
    try:
        _load_optional_backend(dependency)
    except OptionalDependencyError:
        return False
    return True


def compute_summary(
    values: Sequence[float],
    *,
    allow_optional_backend: bool = True,
    strict: bool = False,
) -> Dict[str, Any]:
    """计算轻量统计摘要。

    当可选后端不可用且 ``strict=False`` 时，走确定性纯 Python 回退路径；
    当 ``strict=True`` 时抛出 ``OptionalDependencyError``。
    """
    clean = [float(v) for v in values]
    if not clean:
        return {{"count": 0, "mean": 0.0, "backend": "python-fallback"}}

    if any(not math.isfinite(v) for v in clean):
        raise ValueError("values 不能包含 NaN 或 Inf")

    if allow_optional_backend:
        try:
            mod = _load_optional_backend()
            if hasattr(mod, "asarray") and hasattr(mod, "mean"):
                arr = mod.asarray(clean, dtype=float)
                return {{
                    "count": int(arr.size),
                    "mean": float(mod.mean(arr)),
                    "backend": "{dep_pkg}",
                }}
        except OptionalDependencyError:
            if strict:
                raise

    return {{
        "count": len(clean),
        "mean": sum(clean) / len(clean),
        "backend": "python-fallback",
    }}
'''

    widget_py = f'''# coding:utf-8
"""{class_name} 控件骨架（遵守 M12.4 生命周期与订阅清理规范）。"""

from typing import Optional

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from qfluentwidgets.common.design_tokens import SemanticColor, designTokens, semanticColor

from .models import {class_name}Options, {class_name}State


def _is_qt_valid(obj: Optional[object]) -> bool:
    if obj is None:
        return False
    try:
        from shiboken6 import isValid

        return bool(isValid(obj))
    except Exception:
        return True


class {class_name}(QWidget):
    """符合 M12.4 资源所有权与销毁规范的最小控件模板。"""

    stateChanged = Signal(str)

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        options: Optional[{class_name}Options] = None,
    ) -> None:
        super().__init__(parent=parent)
        self._options = options or {class_name}Options()
        self._state = {class_name}State.IDLE
        self._is_shutdown = False
        self._generation = 0

        layout = QVBoxLayout(self)
        self._title_label = QLabel(self._options.title, self)
        layout.addWidget(self._title_label)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._on_tick)
        interval = self._options.normalized_interval()
        if interval > 0:
            self._timer.start(interval)

        designTokens.subscribe(self, self._apply_design_tokens)
        self._apply_design_tokens()

    @property
    def state(self) -> {class_name}State:
        return self._state

    @property
    def title_label(self) -> QLabel:
        return self._title_label

    def set_state(self, state: {class_name}State) -> None:
        """更新组件状态；已销毁或已 shutdown 时安全忽略。"""
        if self._is_shutdown or not _is_qt_valid(self):
            return
        if state == self._state:
            return
        self._state = state
        self.stateChanged.emit(state.value)

    def set_summary_text(self, text: str) -> None:
        """更新文本显示；已 shutdown 时拒绝迟到更新。"""
        if self._is_shutdown or not _is_qt_valid(self._title_label):
            return
        self._title_label.setText(text)

    def _on_tick(self) -> None:
        if self._is_shutdown or not _is_qt_valid(self):
            return
        self._apply_design_tokens()

    def _apply_design_tokens(self) -> None:
        if self._is_shutdown or not _is_qt_valid(self) or not _is_qt_valid(self._title_label):
            return
        fg = semanticColor(SemanticColor.TEXT_PRIMARY, widget=self).name()
        self._title_label.setStyleSheet(f"color: {{fg}};")

    def shutdown(self) -> None:
        """幂等、非阻塞的资源清理入口。

        清理顺序遵循 M12.4：
        1. 标记失效并递增代次，拒绝迟到回调；
        2. 停止自有定时器并断开回调；
        3. 取消全局设计令牌订阅。
        """
        if self._is_shutdown:
            return
        self._is_shutdown = True
        self._generation += 1

        if _is_qt_valid(self._timer):
            self._timer.stop()
            try:
                self._timer.timeout.disconnect(self._on_tick)
            except (TypeError, RuntimeError):
                pass

        designTokens.unsubscribe(self, self._apply_design_tokens)
'''

    example_py = f'''# coding:utf-8
"""{class_name} 最小可运行示例（支持 QT_QPA_PLATFORM=offscreen）。"""

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication

from {slug} import {class_name}, {class_name}Options, {class_name}State, compute_summary


def main() -> int:
    parser = argparse.ArgumentParser(description="{class_name} 示例")
    parser.add_argument("--once", action="store_true", help="创建并验证一帧后立即退出")
    args = parser.parse_args()

    app = QApplication.instance() or QApplication([])
    summary = compute_summary([1.0, 2.0, 3.0], allow_optional_backend=True, strict=False)
    widget = {class_name}(options={class_name}Options(title=f"{class_name} ({{summary['backend']}})"))
    widget.set_state({class_name}State.READY)
    widget.set_summary_text(f"count={{summary['count']}}, mean={{summary['mean']:.2f}}")
    widget.show()
    app.processEvents()

    if args.once or os.environ.get("QT_QPA_PLATFORM") == "offscreen":
        widget.shutdown()
        widget.close()
        widget.deleteLater()
        app.processEvents()
        return 0
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
'''

    readme_md = f'''# {class_name} 组件（M12.4 模板生成）

本目录由 `scripts/scaffold_component.py` 生成，演示符合 M12.4 规范的组件目录与生命周期边界。生成后不会自动修改顶层 `qfluentwidgets/__init__.py` 公开导出清单。

## 目录职责

| 文件 | 职责 | 依赖边界 |
|---|---|---|
| `{slug}/__init__.py` | 公开入口与显式 `__all__` | 仅显式重导出子模块，禁止 `import *` |
| `{slug}/models.py` | 轻量数据类型（`@dataclass` / `Enum`） | 无 Qt、无画布、无重依赖 |
| `{slug}/adapter.py` | 可选依赖适配器（示例：`{dep_key}`） | 仅调用时按需导入，缺失时结构化报错或回退 |
| `{slug}/widget.py` | Qt 控件骨架 | 显式导入 `designTokens`，提供幂等 `shutdown()` |
| `example_{slug}.py` | 可运行最小示例 | 支持 `--once` 与 `QT_QPA_PLATFORM=offscreen` |
| `test_{slug}.py` | 单元测试与生命周期回归 | 纯逻辑 + 30 次创建销毁零订阅泄漏 |

## 资源所有权矩阵

| 资源 | 所有者 | 销毁行为 |
|---|---|---|
| `_title_label` | `{class_name}` | 随 Qt 父子对象树自动销毁 |
| `_timer` | `{class_name}` | `shutdown()` 内停止并断开 `timeout` |
| `designTokens` 订阅 | `{class_name}` | `shutdown()` 主动 `unsubscribe`，同时依赖弱引用自动清理 |

## 降级表现与已知限制

- 可选依赖 `{dep_key}` 缺失时，`compute_summary(..., strict=False)` 回退到纯 Python 计算并返回 `backend="python-fallback"`；`strict=True` 抛出带安装建议的 `OptionalDependencyError`。
- 本模板不包含多屏 DPI、原生输入法或屏幕阅读器实机验证逻辑，业务接入后需补齐对应验收。

## 运行与测试

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
python -B example_{slug}.py --once
python -B -m unittest discover -s . -p "test_{slug}.py" -v
```
'''

    test_py = f'''# coding:utf-8
"""{class_name} 模板单元测试（纯逻辑 + 离屏 Qt 生命周期）。"""

import os
from pathlib import Path
import sys
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QCoreApplication, QEvent, SIGNAL
from PySide6.QtWidgets import QApplication

from qfluentwidgets.common.design_tokens import designTokens, resetDesignTokens

from {slug} import (
    {class_name},
    {class_name}Options,
    {class_name}State,
    OptionalDependencyError,
    compute_summary,
)


def _get_app():
    return QApplication.instance() or QApplication([])


def _flush_events():
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    _get_app().processEvents()


class Test{class_name}(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _get_app()

    def setUp(self):
        resetDesignTokens()
        _flush_events()

    def tearDown(self):
        resetDesignTokens()
        _flush_events()

    def test_options_and_adapter_fallback(self):
        with self.assertRaises(ValueError):
            {class_name}Options(refresh_interval_ms=-1).normalized_interval()

        with mock.patch("importlib.import_module", side_effect=ImportError("missing")):
            summary = compute_summary([2.0, 4.0], allow_optional_backend=True, strict=False)
            self.assertEqual(summary["backend"], "python-fallback")
            self.assertAlmostEqual(summary["mean"], 3.0)
            with self.assertRaises(OptionalDependencyError):
                compute_summary([2.0, 4.0], allow_optional_backend=True, strict=True)

    def test_lifecycle_and_30x_create_destroy(self):
        baseline_receivers = designTokens.receivers(SIGNAL("tokensChanged()"))
        baseline_subscribers = len(designTokens._subscribers)
        for _ in range(30):
            widget = {class_name}(options={class_name}Options(refresh_interval_ms=25))
            widget.set_state({class_name}State.READY)
            self.assertEqual(widget.state, {class_name}State.READY)
            widget.shutdown()
            # 幂等再次调用
            widget.shutdown()
            widget.set_summary_text("ignored after shutdown")
            widget.close()
            widget.deleteLater()
            _flush_events()

        designTokens.tokensChanged.emit()
        _flush_events()
        self.assertLessEqual(designTokens.receivers(SIGNAL("tokensChanged()")), baseline_receivers)
        self.assertLessEqual(len(designTokens._subscribers), baseline_subscribers)


if __name__ == "__main__":
    unittest.main()
'''

    return {
        f"{slug}/__init__.py": init_py,
        f"{slug}/models.py": models_py,
        f"{slug}/adapter.py": adapter_py,
        f"{slug}/widget.py": widget_py,
        f"example_{slug}.py": example_py,
        "README.md": readme_md,
        f"test_{slug}.py": test_py,
    }


def generate_component(
    slug: str,
    class_name: str,
    out_dir: Path,
    *,
    optional_dep: str = "numpy",
    force: bool = False,
) -> List[Path]:
    """在 ``out_dir`` 下生成符合 M12.4 规范的最小组件骨架。"""
    _validate_names(slug, class_name)
    files = _render_files(slug, class_name, optional_dep)
    written: List[Path] = []
    for rel_path, content in files.items():
        target = out_dir / rel_path
        if target.exists() and not force:
            raise FileExistsError(f"目标文件已存在（如需覆盖请传 --force）: {target}")
    for rel_path, content in files.items():
        target = out_dir / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        written.append(target)
    return written


def validate_component_layout(root_dir: Path, slug: str) -> List[str]:
    """校验组件目录是否符合 M12.4 模板结构、显式导出与依赖边界约定。"""
    errors: List[str] = []
    if not _SNAKE_RE.match(slug) or keyword.iskeyword(slug):
        return [f"非法的组件包名: {slug!r}"]

    required_files = [
        f"{slug}/__init__.py",
        f"{slug}/models.py",
        f"{slug}/adapter.py",
        f"{slug}/widget.py",
        f"example_{slug}.py",
        "README.md",
        f"test_{slug}.py",
    ]
    for rel in required_files:
        if not (root_dir / rel).is_file():
            errors.append(f"缺少必需文件: {rel}")

    if errors:
        return errors

    # 校验 __init__.py 显式 __all__ 且不含星号导入
    init_file = root_dir / slug / "__init__.py"
    init_tree = ast.parse(init_file.read_text(encoding="utf-8"), filename=str(init_file))
    has_all = False
    for node in ast.walk(init_tree):
        if isinstance(node, ast.ImportFrom) and any(alias.name == "*" for alias in node.names):
            errors.append(f"{slug}/__init__.py 禁止通配导入 (from ... import *)")
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "__all__":
                    has_all = True
                    try:
                        val = ast.literal_eval(node.value)
                        if not isinstance(val, (list, tuple)) or not val:
                            errors.append(f"{slug}/__init__.py 的 __all__ 必须为非空列表或元组")
                    except (ValueError, SyntaxError):
                        errors.append(f"{slug}/__init__.py 的 __all__ 应为静态字面量列表/元组")
    if not has_all:
        errors.append(f"{slug}/__init__.py 缺少显式 __all__")

    # 校验 models.py / adapter.py / widget.py 顶层不导入重依赖，且 models.py 不导入 Qt
    for rel in (f"{slug}/models.py", f"{slug}/adapter.py", f"{slug}/widget.py"):
        py_file = root_dir / rel
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in tree.body:
            imported: List[str] = []
            if isinstance(node, ast.Import):
                imported = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                imported = [node.module or ""]
            for mod in imported:
                for heavy in _FORBIDDEN_HEAVY_IMPORTS:
                    if mod == heavy or mod.startswith(f"{heavy}."):
                        errors.append(f"{rel} 顶层禁止直接导入重依赖 {mod}")
                if rel.endswith("models.py") and (mod == "PySide6" or mod.startswith("PySide6.")):
                    errors.append(f"{rel} 作为轻量数据模型禁止导入 {mod}")

    return errors


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="M12.4 可复用组件模板生成与校验工具")
    parser.add_argument("--name", required=True, help="组件包名（小写蛇形，如 status_banner）")
    parser.add_argument("--class-name", help="组件类名（PascalCase，默认由 --name 推导）")
    parser.add_argument("--out-dir", type=Path, help="生成目标目录")
    parser.add_argument("--optional-dep", default="numpy", help="adapter.py 演示的可选依赖名")
    parser.add_argument("--force", action="store_true", help="允许覆盖已有文件")
    parser.add_argument("--validate", type=Path, help="仅校验指定目录是否符合 M12.4 结构")
    args = parser.parse_args(argv)

    if args.validate is not None:
        errs = validate_component_layout(args.validate, args.name)
        if errs:
            for e in errs:
                print(f"[错误] {e}")
            return 1
        print(f"组件模板校验通过: {args.validate} ({args.name})")
        return 0

    if args.out_dir is None:
        parser.error("生成模式必须指定 --out-dir（或使用 --validate）")

    class_name = args.class_name or _to_pascal_case(args.name)
    files = generate_component(
        args.name,
        class_name,
        args.out_dir,
        optional_dep=args.optional_dep,
        force=args.force,
    )
    errs = validate_component_layout(args.out_dir, args.name)
    if errs:
        for e in errs:
            print(f"[错误] {e}")
        return 1
    print(f"已生成 {len(files)} 个文件并校验通过: {args.out_dir}")
    for path in files:
        print(f"  - {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
