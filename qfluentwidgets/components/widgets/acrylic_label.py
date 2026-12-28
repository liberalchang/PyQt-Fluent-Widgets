# coding:utf-8
from collections import OrderedDict
import importlib
import importlib.util
import queue
import sys
import threading
import time
import warnings
import weakref
from typing import Callable, Optional, Tuple, Union

from PySide6.QtCore import Qt, QObject, QPoint, QThread, QTimer, Signal, SIGNAL, QRect, QSize
from PySide6.QtGui import QBrush, QColor, QImage, QPainter, QPalette, QPixmap, QPainterPath, QRegion
from PySide6.QtWidgets import QAbstractScrollArea, QApplication, QDialog, QLabel, QLineEdit, QMenu, QWidget

from ...common.config import isDarkTheme
from ...common.screen import getCurrentScreen

_INSTALL_HINT = "pip install PySide6-Fluent-Widgets-Liber[full]"
_BLUR_DEPS = ("numpy", "PIL", "scipy")

_blur_lock = threading.Lock()
_blur_resolved = False
_blur_impl: Optional[Callable] = None
_blur_image_impl: Optional[Callable] = None
_blur_error: Optional[BaseException] = None
_blur_error_kind: Optional[str] = None  # "missing" | "init_error"
_prewarm_lock = threading.Lock()
_prewarm_thread: Optional[threading.Thread] = None
_prewarm_callbacks: list = []


def _spec_available(module_name: str) -> bool:
    """Lightweight check whether a module appears importable without executing it."""
    if module_name in sys.modules:
        return sys.modules[module_name] is not None
    try:
        return importlib.util.find_spec(module_name) is not None
    except (ImportError, ValueError, AttributeError):
        return False


def _probe_acrylic_availability() -> bool:
    """Probe blur dependency availability without importing numpy/PIL/scipy."""
    if not _spec_available(f"{__package__.rsplit('.', 2)[0]}.common.image_utils"):
        return False
    return all(_spec_available(dep) for dep in _BLUR_DEPS)


def _fallback_gaussian_blur(imagePath, blurRadius=18, brightFactor=1, blurPicSize=None):
    if isinstance(imagePath, QPixmap):
        return imagePath
    if isinstance(imagePath, QImage):
        return QPixmap.fromImage(imagePath)
    return QPixmap(imagePath)


def _fallback_gaussian_blur_image(imagePath, blurRadius=18, brightFactor=1, blurPicSize=None):
    if isinstance(imagePath, QImage):
        return imagePath.copy()
    if isinstance(imagePath, QPixmap):
        return imagePath.toImage()
    return QImage(imagePath)


def _resolve_blur_backend() -> Tuple[Optional[Callable], Optional[Callable]]:
    """Thread-safe one-time lazy resolution of image_utils blur functions."""
    global _blur_resolved, _blur_impl, _blur_image_impl, _blur_error, _blur_error_kind
    global isAcrylicAvailable

    if _blur_resolved:
        return _blur_impl, _blur_image_impl

    with _blur_lock:
        if _blur_resolved:
            return _blur_impl, _blur_image_impl
        try:
            from ...common import image_utils
            # Eagerly verify the blur backend imports cleanly on first real use
            # so initialization errors are recorded accurately instead of misreported.
            image_utils._import_pillow_image()
            image_utils._import_gaussian_backend()
            _blur_impl = image_utils.gaussianBlur
            _blur_image_impl = image_utils._gaussianBlurImage
            _blur_error = None
            _blur_error_kind = None
            isAcrylicAvailable = True
        except ModuleNotFoundError as exc:
            _blur_impl = None
            _blur_image_impl = None
            _blur_error = exc
            missing = getattr(exc, "name", "") or ""
            is_dep_missing = (
                missing in ("numpy", "PIL", "scipy", "colorthief")
                or missing.startswith(("numpy.", "PIL.", "scipy."))
                or missing.endswith(".image_utils")
            )
            _blur_error_kind = "missing" if is_dep_missing else "init_error"
            isAcrylicAvailable = False
        except ImportError as exc:
            _blur_impl = None
            _blur_image_impl = None
            _blur_error = exc
            _blur_error_kind = "missing"
            isAcrylicAvailable = False
        except Exception as exc:
            _blur_impl = None
            _blur_image_impl = None
            _blur_error = exc
            _blur_error_kind = "init_error"
            isAcrylicAvailable = False
        finally:
            _blur_resolved = True

    return _blur_impl, _blur_image_impl


def _reset_acrylic_lazy_state_for_tests():
    """Reset cached lazy resolution state (intended for tests only)."""
    global _blur_resolved, _blur_impl, _blur_image_impl, _blur_error, _blur_error_kind
    global _prewarm_thread, _prewarm_callbacks, isAcrylicAvailable
    with _blur_lock:
        _blur_resolved = False
        _blur_impl = None
        _blur_image_impl = None
        _blur_error = None
        _blur_error_kind = None
        isAcrylicAvailable = _probe_acrylic_availability()
    with _prewarm_lock:
        _prewarm_thread = None
        _prewarm_callbacks = []


def isAcrylicBackendLoaded() -> bool:
    """Return True if the lazy blur backend has already been resolved and loaded."""
    return _blur_resolved and (_blur_impl is not None)


def prewarmAcrylicBlur(
    background: bool = False,
    onFinished: Optional[Callable[[bool], None]] = None,
) -> bool:
    """Optionally prewarm the lazy gaussian-blur backend (PIL / numpy / scipy).

    Base library import and ``checkAcrylicAvailability()`` remain lightweight and
    do not load heavy image libraries. Applications that want to avoid paying the
    first-use import cost during an interactive animation can call this helper
    explicitly during startup idle time.

    Parameters
    ----------
    background: bool
        When ``False`` (default), resolves synchronously and returns whether the
        blur backend is available. When ``True``, starts a single coalesced daemon
        thread and returns ``True`` only if the backend was already ready.
    onFinished: Callable[[bool], None] | None
        Optional callback invoked once with the backend availability flag after
        resolution completes. When ``background=True``, the callback executes on
        the worker thread; marshal to the GUI thread before touching Qt widgets.
    """
    global _prewarm_thread

    if _blur_resolved:
        available = _blur_impl is not None
        if onFinished is not None:
            onFinished(available)
        return available

    if not background:
        impl, _ = _resolve_blur_backend()
        available = impl is not None
        if onFinished is not None:
            onFinished(available)
        return available

    should_start = False
    worker = None
    # Use a dedicated lock so background prewarm callers never block behind _blur_lock
    # while the worker thread is importing PIL / numpy / scipy.
    with _prewarm_lock:
        if _blur_resolved:
            available = _blur_impl is not None
            already_done = True
        else:
            already_done = False
            if onFinished is not None:
                _prewarm_callbacks.append(onFinished)
            if _prewarm_thread is None or not _prewarm_thread.is_alive():
                should_start = True

                def _run_prewarm():
                    global _prewarm_thread
                    impl, _ = _resolve_blur_backend()
                    avail = impl is not None
                    with _prewarm_lock:
                        callbacks = list(_prewarm_callbacks)
                        _prewarm_callbacks.clear()
                        _prewarm_thread = None
                    for cb in callbacks:
                        try:
                            cb(avail)
                        except Exception:
                            pass

                _prewarm_thread = threading.Thread(
                    target=_run_prewarm,
                    name="qfw-acrylic-prewarm",
                    daemon=True,
                )
                worker = _prewarm_thread

    if already_done:
        if onFinished is not None:
            onFinished(available)
        return available

    if should_start and worker is not None:
        worker.start()
    return False


def getAcrylicLoadError() -> Optional[BaseException]:
    """Return the recorded error if lazy initialization of the blur backend failed."""
    return _blur_error


def gaussianBlur(imagePath, blurRadius=18, brightFactor=1, blurPicSize=None):
    """Blur image lazily, degrading to the original image if optional deps are unavailable."""
    impl, _ = _resolve_blur_backend()
    if impl is None:
        return _fallback_gaussian_blur(imagePath, blurRadius, brightFactor, blurPicSize)
    return impl(imagePath, blurRadius, brightFactor, blurPicSize)


def _gaussianBlurImage(imagePath, blurRadius=18, brightFactor=1, blurPicSize=None) -> QImage:
    """Thread-safe QImage variant used by BlurCoverThread."""
    _, img_impl = _resolve_blur_backend()
    if img_impl is None:
        return _fallback_gaussian_blur_image(imagePath, blurRadius, brightFactor, blurPicSize)
    return img_impl(imagePath, blurRadius, brightFactor, blurPicSize)


# Lightweight availability flag evaluated without importing numpy/PIL/scipy.
isAcrylicAvailable = _probe_acrylic_availability()


def checkAcrylicAvailability():
    available = isAcrylicAvailable if not _blur_resolved else (_blur_impl is not None)
    if not available:
        if _blur_resolved and _blur_error_kind == "init_error" and _blur_error is not None:
            warnings.warn(
                f"Acrylic blur backend failed to initialize: {type(_blur_error).__name__}: {_blur_error}"
            )
        else:
            detail = f" ({_blur_error})" if (_blur_resolved and _blur_error is not None) else ""
            warnings.warn(
                f"Acrylic is not supported in current qfluentwidgets{detail}, use `{_INSTALL_HINT}` to enable it."
            )

    return available


class BlurCoverThread(QThread):
    """ Blur album cover thread """

    blurFinished = Signal(QPixmap)
    blurImageReady = Signal(int, QImage)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._state_lock = threading.Lock()
        self._generation = 0
        self._pending = None
        self.imagePath = ""
        self.blurRadius = 7
        self.maxSize = None

    def run(self):
        while True:
            with self._state_lock:
                req = self._pending
                if req is None:
                    return
                self._pending = None
                gen, image_path, blur_radius, max_size = req

            if not image_path:
                continue

            qimg = _gaussianBlurImage(image_path, blur_radius, 0.85, max_size)

            with self._state_lock:
                is_latest = (gen == self._generation)

            if is_latest:
                self.blurImageReady.emit(gen, qimg)
                if self.receivers(SIGNAL("blurFinished(QPixmap)")) > 0:
                    self.blurFinished.emit(QPixmap.fromImage(qimg))

    def blur(self, imagePath: str, blurRadius=6, maxSize: tuple = (450, 450)):
        with self._state_lock:
            self._generation += 1
            gen = self._generation
            self.imagePath = imagePath
            self.blurRadius = blurRadius
            self.maxSize = maxSize or self.maxSize
            self._pending = (gen, self.imagePath, self.blurRadius, self.maxSize)

        if not self.isRunning():
            self.start()
        return gen

    def cancel(self):
        with self._state_lock:
            self._generation += 1
            self._pending = None

    def currentGeneration(self) -> int:
        with self._state_lock:
            return self._generation


class AcrylicTextureLabel(QLabel):
    """ Acrylic texture label """

    def __init__(self, tintColor: QColor, luminosityColor: QColor, noiseOpacity=0.03, parent=None):
        """
        Parameters
        ----------
        tintColor: QColor
            RGB tint color

        luminosityColor: QColor
            luminosity layer color

        noiseOpacity: float
            noise layer opacity

        parent:
            parent window
        """
        super().__init__(parent=parent)
        self.tintColor = QColor(tintColor)
        self.luminosityColor = QColor(luminosityColor)
        self.noiseOpacity = noiseOpacity
        self.noiseImage = QImage(':/icon/images/acrylic/noise.png')
        self.setAttribute(Qt.WA_TranslucentBackground)

    def setTintColor(self, color: QColor):
        self.tintColor = color
        self.update()

    def paintEvent(self, e):
        acrylicTexture = QImage(64, 64, QImage.Format_ARGB32_Premultiplied)

        # paint luminosity layer
        acrylicTexture.fill(self.luminosityColor)

        # paint tint color
        painter = QPainter(acrylicTexture)
        painter.fillRect(acrylicTexture.rect(), self.tintColor)

        # paint noise
        painter.setOpacity(self.noiseOpacity)
        painter.drawImage(acrylicTexture.rect(), self.noiseImage)

        acrylicBrush = QBrush(acrylicTexture)
        painter = QPainter(self)
        painter.fillRect(self.rect(), acrylicBrush)


class AcrylicLabel(QLabel):
    """ Acrylic label """

    def __init__(self, blurRadius: int, tintColor: QColor, luminosityColor=QColor(255, 255, 255, 0),
                 maxBlurSize: tuple = None, parent=None):
        """
        Parameters
        ----------
        blurRadius: int
            blur radius

        tintColor: QColor
            tint color

        luminosityColor: QColor
            luminosity layer color

        maxBlurSize: tuple
            maximum image size

        parent:
            parent window
        """
        super().__init__(parent=parent)
        checkAcrylicAvailability()

        self.imagePath = ''
        self.blurPixmap = QPixmap()
        self.blurRadius = blurRadius
        self.maxBlurSize = maxBlurSize
        self._blur_generation = 0
        self._destroyed = False
        self.acrylicTextureLabel = AcrylicTextureLabel(
            tintColor, luminosityColor, parent=self)
        self.blurThread = BlurCoverThread(self)
        self.blurThread.blurImageReady.connect(self.__onBlurImageReady)
        self.destroyed.connect(self.__onDestroyed)

    def __onDestroyed(self):
        self._destroyed = True
        self.blurThread.cancel()

    def __onBlurImageReady(self, generation: int, image: QImage):
        """Convert worker QImage to QPixmap on the GUI thread, ignoring stale results."""
        if self._destroyed or generation != self._blur_generation:
            return
        self.blurPixmap = QPixmap.fromImage(image)
        self.setPixmap(self.blurPixmap)
        self.adjustSize()

    def __onBlurFinished(self, blurPixmap: QPixmap):
        """ blur finished slot (kept for compatibility) """
        if self._destroyed:
            return
        self.blurPixmap = blurPixmap
        self.setPixmap(self.blurPixmap)
        self.adjustSize()

    def setImage(self, imagePath: str):
        """ set the image to be blurred """
        self.imagePath = imagePath
        self._blur_generation = self.blurThread.blur(
            imagePath, self.blurRadius, self.maxBlurSize
        )

    def setTintColor(self, color: QColor):
        self.acrylicTextureLabel.setTintColor(color)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.acrylicTextureLabel.resize(self.size())

        if not self.blurPixmap.isNull() and self.blurPixmap.size() != self.size():
            self.setPixmap(self.blurPixmap.scaled(
                self.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation))


_GPU_SURFACE_CLASS_NAMES = frozenset({
    "QOpenGLWidget",
    "QGLWidget",
    "QWebEngineView",
    "QQuickWidget",
    "QWindowContainer",
    "VisPyWidget",
    "SceneCanvas",
    "EChartsWidget",
    "EChartsWidgetStrict",
    "HybridWidget",
    "FramelessWebEngineView",
})
_GPU_SURFACE_CLASS_KEYWORDS = ("OpenGL", "WebEngine", "QuickWidget", "Vulkan", "GLWidget")
_SAMPLING_GUARD = threading.local()


def _is_qt_valid(obj) -> bool:
    if obj is None:
        return False
    try:
        from shiboken6 import isValid
        return bool(isValid(obj))
    except Exception:
        return True


def _get_material_surface_module():
    mod = sys.modules.get("qfluentwidgets.common.material_surface")
    if mod is not None:
        return mod
    try:
        return importlib.import_module("qfluentwidgets.common.material_surface")
    except (ImportError, ModuleNotFoundError):
        return None


def _is_popup_window(widget: Optional[QWidget]) -> bool:
    if not _is_qt_valid(widget) or not isinstance(widget, QWidget):
        return False
    wtype = widget.windowFlags() & Qt.WindowType.WindowType_Mask
    if wtype in (
        Qt.WindowType.Popup,
        Qt.WindowType.ToolTip,
        Qt.WindowType.Tool,
    ):
        return True
    if isinstance(widget, (QMenu, QDialog)) and widget.parentWidget() is not None:
        return True
    return False


def _resolve_host_window(widget: Optional[QWidget], explicit_host: Optional[QWidget] = None) -> Optional[QWidget]:
    """Resolve the owning host widget/window within the same application, excluding self."""
    if _is_qt_valid(explicit_host) and isinstance(explicit_host, QWidget):
        if _is_qt_valid(widget) and (explicit_host is widget or widget.isAncestorOf(explicit_host)):
            return None
        return explicit_host

    if not _is_qt_valid(widget) or not isinstance(widget, QWidget):
        return None

    # Check explicit host reference on widget or its immediate top-level popup
    win = widget.window()
    for candidate_owner in (widget, win):
        if not _is_qt_valid(candidate_owner):
            continue
        prop_host = candidate_owner.property("fluentHostWindow")
        if isinstance(prop_host, QWidget) and _is_qt_valid(prop_host):
            if prop_host is not widget and not widget.isAncestorOf(prop_host):
                return prop_host
        host_ref = getattr(candidate_owner, "_hostWindowRef", None)
        if callable(host_ref):
            h = host_ref()
            if isinstance(h, QWidget) and _is_qt_valid(h) and h is not widget and not widget.isAncestorOf(h):
                return h

    # If widget lives inside a regular non-popup window, that window is the host
    if _is_qt_valid(win) and win is not widget and not _is_popup_window(win):
        return win

    # Walk parent / lineEdit / parentMenu chain out of popup windows to the owning host window
    visited = set()
    cur = win if _is_qt_valid(win) else widget
    while _is_qt_valid(cur) and id(cur) not in visited:
        visited.add(id(cur))
        next_w = None
        for attr in ("lineEdit", "parentMenu"):
            ref = getattr(cur, attr, None)
            if isinstance(ref, QWidget) and _is_qt_valid(ref):
                next_w = ref
                break
        if next_w is None:
            next_w = cur.parentWidget()
        if next_w is None:
            parent_obj = cur.parent()
            if isinstance(parent_obj, QWidget) and _is_qt_valid(parent_obj):
                next_w = parent_obj
        if not _is_qt_valid(next_w):
            return None
        candidate_win = next_w.window()
        if _is_qt_valid(candidate_win) and not _is_popup_window(candidate_win):
            if candidate_win is not widget and not widget.isAncestorOf(candidate_win):
                return candidate_win
        cur = candidate_win if _is_qt_valid(candidate_win) else next_w

    return None


def _sync_popup_material_property(popup: Optional[QWidget], host: Optional[QWidget] = None) -> Optional[str]:
    """Mirror host window's fluentMaterial dynamic property onto a popup if not explicitly overridden."""
    if not _is_qt_valid(popup) or not isinstance(popup, QWidget):
        return None
    target_win = popup.window() if _is_qt_valid(popup.window()) else popup
    resolved_host = _resolve_host_window(popup, explicit_host=host)
    host_mode = None
    if _is_qt_valid(resolved_host):
        host_win = resolved_host.window() if _is_qt_valid(resolved_host.window()) else resolved_host
        for w in (resolved_host, host_win):
            if _is_qt_valid(w):
                val = w.property("fluentMaterial")
                if isinstance(val, str) and val.strip():
                    host_mode = val.strip().lower()
                    break

    cur = target_win.property("fluentMaterial")
    prev_inherited = getattr(target_win, "_inheritedFluentMaterial", None)
    has_explicit = isinstance(cur, str) and cur.strip() and cur.strip().lower() != prev_inherited
    if not has_explicit:
        target_win._inheritedFluentMaterial = host_mode
        target_win.setProperty("fluentMaterial", host_mode)
        return host_mode
    return cur.strip().lower()


def _resolve_material_mode(widget: Optional[QWidget], host: Optional[QWidget] = None) -> Optional[str]:
    """Resolve effective lowercase fluentMaterial string from widget/host dynamic properties."""
    candidates = []
    if _is_qt_valid(widget):
        candidates.append(widget)
        w = widget.window()
        if _is_qt_valid(w) and w is not widget:
            candidates.append(w)
    resolved_host = _resolve_host_window(widget, explicit_host=host)
    if _is_qt_valid(resolved_host):
        candidates.append(resolved_host)
        hw = resolved_host.window()
        if _is_qt_valid(hw) and hw is not resolved_host:
            candidates.append(hw)

    for c in candidates:
        val = c.property("fluentMaterial")
        if isinstance(val, str) and val.strip():
            return val.strip().lower()

    try:
        from ...common.design_tokens import MaterialMode, designTokens
        if designTokens.effectiveMaterialMode(widget) == MaterialMode.HIGH_CONTRAST:
            return "high_contrast"
        # Respect explicit per-widget local material override if present
        cur = widget
        while _is_qt_valid(cur):
            local_map = designTokens._localOverrides.get(cur)
            if local_map and "materialMode" in local_map:
                mm = local_map["materialMode"]
                return mm.value.lower() if hasattr(mm, "value") else str(mm).lower()
            cur = cur.parentWidget()
    except Exception:
        pass

    return None


def _is_high_contrast_mode(widget: Optional[QWidget], host: Optional[QWidget] = None) -> bool:
    mode = _resolve_material_mode(widget, host=host)
    return mode == "high_contrast"


def _has_own_material_context(widget: Optional[QWidget]) -> bool:
    """Return True if widget or its popup window carries an explicit material/effect property."""
    if not _is_qt_valid(widget) or not isinstance(widget, QWidget):
        return False
    cur = widget
    seen = set()
    while _is_qt_valid(cur) and id(cur) not in seen:
        seen.add(id(cur))
        for prop in ("fluentSurfaceMaterial", "fluentEffectsAllowed", "fluentReducedTransparency", "fluentTransparencyDisabled", "fluentEffectsDisabled"):
            val = cur.property(prop)
            if val is not None:
                return True
        mat_val = cur.property("fluentMaterial")
        prev_inh = getattr(cur, "_inheritedFluentMaterial", None)
        if isinstance(mat_val, str) and mat_val.strip() and mat_val.strip().lower() != prev_inh:
            return True
        if cur.isWindow():
            break
        cur = cur.parentWidget()
    return False


def _surface_query_target(widget: Optional[QWidget], host: Optional[QWidget] = None) -> Optional[QWidget]:
    """Choose the widget to pass to material_surface (host for independent popups without own override)."""
    resolved_host = _resolve_host_window(widget, explicit_host=host)
    if not _is_qt_valid(widget):
        return resolved_host
    if _has_own_material_context(widget):
        return widget
    win = widget.window()
    if _is_qt_valid(resolved_host) and _is_qt_valid(win) and win is not resolved_host and win is not resolved_host.window():
        return resolved_host
    return widget


def _popup_effects_allowed(widget: Optional[QWidget], host: Optional[QWidget] = None) -> bool:
    """Return whether blur/translucent effects are allowed for this popup/overlay widget."""
    ms = _get_material_surface_module()
    resolved_host = _resolve_host_window(widget, explicit_host=host)
    target = _surface_query_target(widget, host=resolved_host)

    # Respect local disable flags on the popup itself even when querying host
    if _is_qt_valid(widget):
        for prop in ("fluentEffectsDisabled", "fluentReducedTransparency", "fluentTransparencyDisabled"):
            if widget.property(prop) is True:
                return False
        if widget.property("fluentEffectsAllowed") is False:
            return False

    if ms is not None and hasattr(ms, "effects_allowed"):
        try:
            if not bool(ms.effects_allowed(target)):
                return False
            if _is_qt_valid(resolved_host) and target is not resolved_host:
                if not bool(ms.effects_allowed(resolved_host)):
                    return False
            return True
        except Exception:
            pass

    mode = _resolve_material_mode(target, host=resolved_host)
    if mode in ("solid", "high_contrast"):
        return False

    if _is_qt_valid(resolved_host) and (
        resolved_host.property("fluentEffectsDisabled") is True
        or resolved_host.property("fluentEffectsAllowed") is False
        or resolved_host.property("fluentReducedTransparency") is True
        or resolved_host.property("fluentTransparencyDisabled") is True
    ):
        return False

    return True


def _popup_surface_color(widget: Optional[QWidget], role: str = "popup", state: str = "normal",
                         host: Optional[QWidget] = None) -> QColor:
    """Resolve surface color via common.material_surface when available, else lightweight fallback."""
    ms = _get_material_surface_module()
    target = _surface_query_target(widget, host=host)
    if ms is not None and hasattr(ms, "surface_color"):
        try:
            color = ms.surface_color(target, role, state=state)
            if isinstance(color, QColor) and color.isValid():
                return QColor(color)
        except Exception:
            pass

    if _is_high_contrast_mode(widget, host=host):
        pal = widget.palette() if _is_qt_valid(widget) else QApplication.palette()
        c = QColor(pal.color(QPalette.ColorRole.Window))
        c.setAlpha(255)
        return c

    try:
        from ...common.design_tokens import SemanticColor, semanticColor
        token = SemanticColor.BG_BASE if role == "base" else SemanticColor.BG_ELEVATED
        return QColor(semanticColor(token, widget=widget if _is_qt_valid(widget) else None))
    except Exception:
        return QColor(44, 44, 44) if isDarkTheme() else QColor(249, 249, 249)


def _popup_border_color(widget: Optional[QWidget], host: Optional[QWidget] = None) -> QColor:
    """Resolve crisp popup border color, ensuring high visibility in solid and high-contrast modes."""
    ms = _get_material_surface_module()
    target = _surface_query_target(widget, host=host)
    if ms is not None and hasattr(ms, "surface_border_color"):
        try:
            color = ms.surface_border_color(target, "popup")
            if isinstance(color, QColor) and color.isValid():
                return QColor(color)
        except Exception:
            pass

    if _is_high_contrast_mode(widget, host=host):
        pal = widget.palette() if _is_qt_valid(widget) else QApplication.palette()
        c = QColor(pal.color(QPalette.ColorRole.WindowText))
        c.setAlpha(255)
        return c
    try:
        from ...common.design_tokens import SemanticColor, semanticColor
        return QColor(semanticColor(SemanticColor.BORDER_DEFAULT, widget=widget if _is_qt_valid(widget) else None))
    except Exception:
        return QColor(255, 255, 255, 26) if isDarkTheme() else QColor(0, 0, 0, 26)


def _popup_mask_color(widget: Optional[QWidget], host: Optional[QWidget] = None) -> QColor:
    """Resolve modal dialog mask color from semantic tokens / high contrast."""
    if _is_high_contrast_mode(widget, host=host):
        return QColor(0, 0, 0, 170)
    try:
        from ...common.design_tokens import SemanticColor, semanticColor
        return QColor(semanticColor(SemanticColor.BG_MASK, widget=widget if _is_qt_valid(widget) else None))
    except Exception:
        return QColor(0, 0, 0, 115) if isDarkTheme() else QColor(0, 0, 0, 77)


def _qcolor_to_qss_rgba(color: QColor) -> str:
    return f"rgba({color.red()}, {color.green()}, {color.blue()}, {color.alpha()})"


def _is_sensitive_widget(widget: QWidget) -> bool:
    if isinstance(widget, QLineEdit):
        if widget.echoMode() != QLineEdit.EchoMode.Normal:
            return True
    hints = widget.inputMethodHints()
    if bool(hints & (Qt.InputMethodHint.ImhHiddenText | Qt.InputMethodHint.ImhSensitiveData)):
        return True
    if bool(widget.property("fluentSensitive")) or bool(widget.property("acrylicSensitive")) or bool(widget.property("acrylicExclude")):
        return True
    return False


def _is_gpu_or_webengine_widget(widget: QWidget) -> bool:
    if bool(widget.property("fluentGpuSurface")) or bool(widget.property("acrylicGpuSurface")):
        return True
    if widget.testAttribute(Qt.WidgetAttribute.WA_PaintOnScreen):
        return True
    for cls in type(widget).__mro__:
        name = cls.__name__
        if name in _GPU_SURFACE_CLASS_NAMES:
            return True
        for kw in _GPU_SURFACE_CLASS_KEYWORDS:
            if kw in name:
                return True
    return False


def _is_acrylic_surface_widget(widget: QWidget, own_brush=None) -> bool:
    brush = getattr(widget, "acrylicBrush", None)
    if brush is not None and brush is not own_brush:
        return True
    if isinstance(widget, (AcrylicLabel, AcrylicTextureLabel)):
        return True
    if bool(widget.property("fluentAcrylicSurface")):
        return True
    return False


def _has_nested_acrylic_ancestor(device: QWidget, own_brush) -> bool:
    owner = device
    parent = device.parentWidget()
    if isinstance(parent, QAbstractScrollArea) and parent.viewport() is device:
        owner = parent

    cur = owner.parentWidget()
    while _is_qt_valid(cur):
        if _is_acrylic_surface_widget(cur, own_brush=own_brush):
            return True
        if cur.isWindow():
            # Also check if a popup menu/flyout was opened from another acrylic popup
            parent_menu = getattr(cur, "parentMenu", None)
            if isinstance(parent_menu, QWidget) and _is_qt_valid(parent_menu):
                view = getattr(parent_menu, "view", None)
                if _is_qt_valid(view) and _is_acrylic_surface_widget(view, own_brush=own_brush):
                    return True
            break
        cur = cur.parentWidget()
    return False


def _inspect_host_region_safety(
    host: QWidget,
    sampleRect: QRect,
    excludeWidget: Optional[QWidget],
    own_brush=None,
) -> Optional[str]:
    """Inspect visible descendants of host intersecting sampleRect for sensitive/GPU/nested acrylic."""
    def _walk(widget: QWidget, clipInHost: QRect) -> Optional[str]:
        if not _is_qt_valid(widget) or not widget.isVisible():
            return None
        if widget is excludeWidget:
            return None

        if widget is host:
            wRect = host.rect()
        else:
            if widget.isWindow():
                return None
            wRect = QRect(widget.mapTo(host, QPoint(0, 0)), widget.size())

        visibleRect = wRect.intersected(clipInHost)
        if visibleRect.isEmpty() or not visibleRect.intersects(sampleRect):
            return None

        if widget is not host:
            if _is_sensitive_widget(widget):
                return "sensitive_area"
            if _is_gpu_or_webengine_widget(widget):
                return "gpu_surface"
            is_ancestor_of_excluded = (
                excludeWidget is not None
                and _is_qt_valid(excludeWidget)
                and widget.isAncestorOf(excludeWidget)
            )
            if not is_ancestor_of_excluded and _is_acrylic_surface_widget(widget, own_brush=own_brush):
                return "nested_acrylic"

        for child in widget.children():
            if isinstance(child, QWidget):
                reason = _walk(child, visibleRect)
                if reason is not None:
                    return reason
        return None

    return _walk(host, host.rect())


def _render_host_region_excluding(
    painter: QPainter,
    widget: QWidget,
    host: QWidget,
    sampleOrigin: QPoint,
    clipInHost: QRect,
    excludeWidget: Optional[QWidget],
):
    """Render host subtree within clipInHost while excluding excludeWidget cleanly without hide/show."""
    if not _is_qt_valid(widget) or not widget.isVisible():
        return
    if widget is excludeWidget:
        return

    if widget is host:
        wRect = host.rect()
    else:
        if widget.isWindow():
            return
        wRect = QRect(widget.mapTo(host, QPoint(0, 0)), widget.size())

    visibleRect = wRect.intersected(clipInHost)
    if visibleRect.isEmpty():
        return

    is_ancestor_of_excluded = (
        excludeWidget is not None
        and _is_qt_valid(excludeWidget)
        and widget.isAncestorOf(excludeWidget)
    )
    localRegion = QRegion(visibleRect.translated(-wRect.topLeft()))
    targetOffset = visibleRect.topLeft() - sampleOrigin

    if not is_ancestor_of_excluded:
        widget.render(
            painter,
            targetOffset,
            localRegion,
            QWidget.RenderFlag.DrawWindowBackground | QWidget.RenderFlag.DrawChildren,
        )
        return

    # Render this container's own background/paint without children, then recurse skipping excludeWidget
    widget.render(
        painter,
        targetOffset,
        localRegion,
        QWidget.RenderFlag.DrawWindowBackground,
    )
    for child in widget.children():
        if isinstance(child, QWidget):
            _render_host_region_excluding(painter, child, host, sampleOrigin, visibleRect, excludeWidget)


def _sample_image_signature(img: QImage) -> Tuple[bool, Tuple[int, ...], Tuple[int, int, int]]:
    """Compute a fast 4x4 grid pixel signature and detect whether image has visible texture."""
    w, h = img.width(), img.height()
    if w <= 0 or h <= 0:
        return False, (), (0, 0, 0)

    cols = min(4, w)
    rows = min(4, h)
    sig = []
    min_r = min_g = min_b = 255
    max_r = max_g = max_b = 0
    sum_r = sum_g = sum_b = 0
    count = 0

    for ry in range(rows):
        py = min(h - 1, int((ry + 0.5) * h / rows))
        for rx in range(cols):
            px = min(w - 1, int((rx + 0.5) * w / cols))
            c = img.pixelColor(px, py)
            r, g, b = c.red(), c.green(), c.blue()
            # Quantize to 4-step buckets so negligible rounding jitter stays cacheable
            sig.append(((r >> 2) << 12) | ((g >> 2) << 6) | (b >> 2))
            if r < min_r:
                min_r = r
            if r > max_r:
                max_r = r
            if g < min_g:
                min_g = g
            if g > max_g:
                max_g = g
            if b < min_b:
                min_b = b
            if b > max_b:
                max_b = b
            sum_r += r
            sum_g += g
            sum_b += b
            count += 1

    spread = max(max_r - min_r, max_g - min_g, max_b - min_b)
    has_texture = spread > 4
    avg = (sum_r // count, sum_g // count, sum_b // count) if count else (0, 0, 0)
    return has_texture, tuple(sig), avg


class _BoundedBlurImageCache:
    """Thread-safe bounded LRU cache storing owned QImages (no GDI/HBITMAP QPixmap hoarding)."""

    def __init__(self, max_entries: int = 32, max_bytes: int = 16 * 1024 * 1024):
        self._lock = threading.Lock()
        self._entries: "OrderedDict[tuple, Tuple[QImage, bool, int]]" = OrderedDict()
        self._max_entries = max(1, int(max_entries))
        self._max_bytes = max(4096, int(max_bytes))
        self._total_bytes = 0
        self._hits = 0
        self._misses = 0

    def get(self, key: tuple) -> Optional[Tuple[QImage, bool]]:
        with self._lock:
            item = self._entries.get(key)
            if item is None:
                self._misses += 1
                return None
            self._entries.move_to_end(key)
            self._hits += 1
            img, has_texture, _nbytes = item
            return img.copy(), has_texture

    def put(self, key: tuple, image: QImage, has_texture: bool):
        if image.isNull():
            return
        owned = image.copy()
        nbytes = int(owned.sizeInBytes()) if hasattr(owned, "sizeInBytes") else (owned.width() * owned.height() * 4)
        if nbytes > self._max_bytes:
            return
        with self._lock:
            old = self._entries.pop(key, None)
            if old is not None:
                self._total_bytes -= old[2]
            self._entries[key] = (owned, bool(has_texture), nbytes)
            self._total_bytes += nbytes
            self._evict_locked()

    def _evict_locked(self):
        while len(self._entries) > self._max_entries or self._total_bytes > self._max_bytes:
            if not self._entries:
                self._total_bytes = 0
                break
            _, (_, _, nbytes) = self._entries.popitem(last=False)
            self._total_bytes = max(0, self._total_bytes - nbytes)

    def clear(self):
        with self._lock:
            self._entries.clear()
            self._total_bytes = 0

    def evict_host(self, host_token: int):
        with self._lock:
            stale_keys = [k for k in self._entries if k and k[0] == host_token]
            for k in stale_keys:
                _, _, nbytes = self._entries.pop(k)
                self._total_bytes = max(0, self._total_bytes - nbytes)

    def configure(self, max_entries: Optional[int] = None, max_bytes: Optional[int] = None):
        with self._lock:
            if max_entries is not None:
                self._max_entries = max(1, int(max_entries))
            if max_bytes is not None:
                self._max_bytes = max(4096, int(max_bytes))
            self._evict_locked()

    def stats(self) -> dict:
        with self._lock:
            return {
                "entries": len(self._entries),
                "maxEntries": self._max_entries,
                "bytes": self._total_bytes,
                "maxBytes": self._max_bytes,
                "hits": self._hits,
                "misses": self._misses,
            }


_ACRYLIC_BLUR_CACHE = _BoundedBlurImageCache()
_HOST_TOKEN_LOCK = threading.Lock()
_HOST_TOKENS: "weakref.WeakKeyDictionary[QWidget, int]" = weakref.WeakKeyDictionary()
_NEXT_HOST_TOKEN = 1


def _host_cache_token(host: QWidget) -> int:
    """Return a monotonically unique token for host (never reused via id()) and evict on destroy."""
    global _NEXT_HOST_TOKEN
    with _HOST_TOKEN_LOCK:
        token = _HOST_TOKENS.get(host)
        if token is not None:
            return token
        token = _NEXT_HOST_TOKEN
        _NEXT_HOST_TOKEN += 1
        _HOST_TOKENS[host] = token

    def _on_host_gone(_obj=None, tok=token):
        _ACRYLIC_BLUR_CACHE.evict_host(tok)

    try:
        host.destroyed.connect(_on_host_gone)
    except Exception:
        weakref.finalize(host, _ACRYLIC_BLUR_CACHE.evict_host, token)
    return token


class _BoundedAcrylicBlurExecutor:
    """Bounded daemon worker pool (at most 2 threads) for async QImage Gaussian blur."""

    def __init__(self, max_workers: int = 2, max_queue: int = 24):
        self._max_workers = max(1, int(max_workers))
        self._max_queue = max(4, int(max_queue))
        self._lock = threading.Lock()
        self._queue: "queue.Queue[Optional[tuple]]" = queue.Queue()
        self._threads: list = []

    def _ensure_workers_locked(self):
        self._threads = [t for t in self._threads if t.is_alive()]
        while len(self._threads) < self._max_workers:
            idx = len(self._threads) + 1
            t = threading.Thread(
                target=self._worker_loop,
                name=f"qfw-acrylic-blur-{idx}",
                daemon=True,
            )
            t.start()
            self._threads.append(t)

    def submit(self, job: tuple):
        with self._lock:
            self._ensure_workers_locked()
            # Keep pending queue bounded by dropping oldest superseded jobs if flooded
            while self._queue.qsize() >= self._max_queue:
                try:
                    self._queue.get_nowait()
                except queue.Empty:
                    break
            self._queue.put(job)

    def activeThreadCount(self) -> int:
        with self._lock:
            self._threads = [t for t in self._threads if t.is_alive()]
            return len(self._threads)

    def _worker_loop(self):
        while True:
            job = self._queue.get()
            if job is None:
                return
            try:
                brush_ref, gen, src_img, blur_radius, crop_frac, cache_key, has_texture = job
                brush = brush_ref()
                if brush is None or not brush._isJobCurrent(gen):
                    continue
                blurred = _blur_and_crop_image(src_img, blur_radius, crop_frac)
                if not blurred.isNull() and cache_key is not None:
                    _ACRYLIC_BLUR_CACHE.put(cache_key, blurred, has_texture)
                brush = brush_ref()
                if brush is not None and brush._isJobCurrent(gen):
                    brush._deliverAsyncResult(gen, blurred, has_texture)
            except Exception:
                pass


_ACRYLIC_BLUR_EXECUTOR = _BoundedAcrylicBlurExecutor(max_workers=2, max_queue=24)


def _blur_and_crop_image(
    src_img: QImage,
    blur_radius: float,
    crop_frac: Tuple[float, float, float, float],
) -> QImage:
    """Blur an owned QImage on any thread and crop away the blur margin."""
    if src_img.isNull():
        return QImage()

    blurred = _gaussianBlurImage(src_img, max(1.0, float(blur_radius)), 1.0, None)
    if blurred.isNull():
        return QImage()

    bw, bh = blurred.width(), blurred.height()
    fx, fy, fw, fh = crop_frac
    cx = max(0, min(bw - 1, int(round(fx * bw))))
    cy = max(0, min(bh - 1, int(round(fy * bh))))
    cw = max(1, min(bw - cx, int(round(fw * bw))))
    ch = max(1, min(bh - cy, int(round(fh * bh))))
    return blurred.copy(cx, cy, cw, ch)


class _AcrylicBlurBridge(QObject):
    """GUI-thread receiver for async QImage blur completions."""

    blurReady = Signal(int, object, bool)


class AcrylicBrush:
    """ Safe host-scoped Acrylic brush with DPR cropping, async blur, and bounded cache. """

    def __init__(self, device: QWidget, blurRadius: int, tintColor=QColor(242, 242, 242, 150),
                 luminosityColor=QColor(255, 255, 255, 10), noiseOpacity=0.03):
        self.device = device
        self.blurRadius = blurRadius
        self.blurPicSize = None
        self.tintColor = QColor(tintColor)
        self.luminosityColor = QColor(luminosityColor)
        self.noiseOpacity = noiseOpacity
        self.noiseImage = QImage(':/icon/images/acrylic/noise.png')
        self.originalImage = QPixmap()
        self.image = QPixmap()

        self.clipPath = QPainterPath()

        self._hostRef = None
        self._contentGeneration = 0
        self._generation = 0
        self._stateLock = threading.Lock()
        self._blurEvent = threading.Event()
        self._blurEvent.set()
        self._disposed = False
        self._fallbackActive = False
        self._fallbackReason: Optional[str] = None
        self._hasVisibleTexture = True
        self._lastSampleRect = QRect()
        self._lastGlobalRect = QRect()
        self._lastDpr = 1.0
        self._scrolling = False
        self._scrollTimer: Optional[QTimer] = None
        self._bridge: Optional[_AcrylicBlurBridge] = None

        if _is_qt_valid(device) and isinstance(device, QWidget):
            self._bridge = _AcrylicBlurBridge(device)
            self._bridge.blurReady.connect(
                self._onAsyncBlurReady,
                Qt.ConnectionType.QueuedConnection,
            )
            brush_ref = weakref.ref(self)

            def _on_device_destroyed(_obj=None, ref=brush_ref):
                b = ref()
                if b is not None:
                    b.dispose()

            device.destroyed.connect(_on_device_destroyed)

    @property
    def fallbackReason(self) -> Optional[str]:
        return self._fallbackReason

    @property
    def isFallback(self) -> bool:
        return self._fallbackActive

    @property
    def lastSampleRect(self) -> QRect:
        return QRect(self._lastSampleRect)

    @property
    def contentGeneration(self) -> int:
        return self._contentGeneration

    def setContentGeneration(self, generation: int):
        self._contentGeneration = int(generation)

    def invalidateCache(self):
        self._contentGeneration += 1

    def setHostWidget(self, host: Optional[QWidget]):
        self._hostRef = weakref.ref(host) if (_is_qt_valid(host) and isinstance(host, QWidget)) else None

    def hostWidget(self) -> Optional[QWidget]:
        explicit = self._hostRef() if self._hostRef is not None else None
        return _resolve_host_window(self.device, explicit_host=explicit)

    @staticmethod
    def cacheStats() -> dict:
        return _ACRYLIC_BLUR_CACHE.stats()

    @staticmethod
    def clearCache():
        _ACRYLIC_BLUR_CACHE.clear()

    @staticmethod
    def configureCache(maxEntries: Optional[int] = None, maxBytes: Optional[int] = None):
        _ACRYLIC_BLUR_CACHE.configure(max_entries=maxEntries, max_bytes=maxBytes)

    @staticmethod
    def workerThreadCount() -> int:
        return _ACRYLIC_BLUR_EXECUTOR.activeThreadCount()

    def isBlurEnabled(self) -> bool:
        return _popup_effects_allowed(self.device, host=self.hostWidget())

    def cancelPendingBlur(self):
        with self._stateLock:
            self._generation += 1
            self._blurEvent.set()

    def dispose(self):
        with self._stateLock:
            self._disposed = True
            self._generation += 1
            self._blurEvent.set()
        if self._scrollTimer is not None and _is_qt_valid(self._scrollTimer):
            try:
                self._scrollTimer.stop()
            except RuntimeError:
                pass
        self._scrollTimer = None
        if self._bridge is not None and _is_qt_valid(self._bridge):
            try:
                self._bridge.blurReady.disconnect(self._onAsyncBlurReady)
            except (RuntimeError, TypeError):
                pass
        self._bridge = None
        self.originalImage = QPixmap()
        self.image = QPixmap()

    def _isJobCurrent(self, gen: int) -> bool:
        with self._stateLock:
            return (not self._disposed) and (gen == self._generation)

    def _deliverAsyncResult(self, gen: int, blurred: QImage, has_texture: bool):
        bridge = self._bridge
        if bridge is None or not _is_qt_valid(bridge) or not self._isJobCurrent(gen):
            self._blurEvent.set()
            return
        try:
            bridge.blurReady.emit(gen, blurred, has_texture)
        except RuntimeError:
            self._blurEvent.set()

    def _onAsyncBlurReady(self, gen: int, blurred: object, has_texture: bool):
        try:
            if not self._isJobCurrent(gen) or not _is_qt_valid(self.device):
                return
            if not isinstance(blurred, QImage) or blurred.isNull():
                self._setFallback("blur_failed")
                return
            pm = QPixmap.fromImage(blurred)
            if self._lastDpr > 0:
                pm.setDevicePixelRatio(self._lastDpr)
            self.image = pm
            self._hasVisibleTexture = bool(has_texture)
            self._fallbackActive = False
            self._fallbackReason = None
            self.device.update()
        finally:
            if self._isJobCurrent(gen):
                self._blurEvent.set()

    def waitForBlur(self, timeoutMs: int = 2000) -> bool:
        """Wait for any in-flight async blur and flush GUI events (primarily for tests/sync paths)."""
        deadline = time.monotonic() + max(0.0, timeoutMs / 1000.0)
        app = QApplication.instance()
        while not self._blurEvent.is_set():
            if app is not None:
                app.processEvents()
            if self._blurEvent.is_set():
                break
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return False
            self._blurEvent.wait(min(0.01, remaining))
        if app is not None:
            app.processEvents()
        return True

    def beginScroll(self):
        """Freeze fresh sampling while host/overlay scrolls; reuse existing blurred cache."""
        self._scrolling = True

    def endScroll(self):
        """Resume sampling after scroll finishes and refresh the last grabbed rect."""
        self._scrolling = False
        if not self._lastGlobalRect.isEmpty() and _is_qt_valid(self.device):
            self.grabImage(self._lastGlobalRect)

    def notifyHostScrolled(self, debounceMs: int = 120):
        """Mark scrolling active and schedule one refresh after scroll settles."""
        self._scrolling = True
        if not _is_qt_valid(self.device):
            return
        if self._scrollTimer is None or not _is_qt_valid(self._scrollTimer):
            self._scrollTimer = QTimer(self.device)
            self._scrollTimer.setSingleShot(True)
            brush_ref = weakref.ref(self)

            def _on_timeout(ref=brush_ref):
                b = ref()
                if b is not None and not b._disposed:
                    b.endScroll()

            self._scrollTimer.timeout.connect(_on_timeout)
        self._scrollTimer.start(max(16, int(debounceMs)))

    def _setFallback(self, reason: str, clear_image: bool = True):
        self.cancelPendingBlur()
        self._fallbackActive = True
        self._fallbackReason = reason
        self._hasVisibleTexture = False
        if clear_image:
            self.image = QPixmap()
            self.originalImage = QPixmap()
        if _is_qt_valid(self.device):
            self.device.update()

    def setBlurRadius(self, radius: int):
        if radius == self.blurRadius:
            return

        self.blurRadius = radius
        if not self.originalImage.isNull():
            self.setImage(self.originalImage)

    def setTintColor(self, color: QColor):
        self.tintColor = QColor(color)
        if _is_qt_valid(self.device):
            self.device.update()

    def setLuminosityColor(self, color: QColor):
        self.luminosityColor = QColor(color)
        if _is_qt_valid(self.device):
            self.device.update()

    def isAvailable(self):
        return isAcrylicAvailable if not _blur_resolved else (_blur_impl is not None)

    def _resolveOverlayRootToExclude(self, host: QWidget) -> Optional[QWidget]:
        if not _is_qt_valid(self.device) or not _is_qt_valid(host):
            return None
        if not host.isAncestorOf(self.device):
            return None
        # If device is a scroll area's viewport, exclude the scroll area itself
        cur = self.device
        parent = cur.parentWidget()
        if isinstance(parent, QAbstractScrollArea) and parent.viewport() is cur:
            cur = parent
        return cur

    def grabImage(self, rect: QRect, host: Optional[QWidget] = None, asyncBlur: bool = True):
        """Safely sample background within the owning host window or fall back to high-opacity fill.

        Never captures desktop or other application windows and protects sensitive regions.
        """
        if self._disposed or not _is_qt_valid(self.device):
            return

        self._lastGlobalRect = QRect(rect)

        if self._scrolling and not self.image.isNull():
            return

        if rect.width() <= 0 or rect.height() <= 0:
            self._setFallback("empty_rect")
            return

        # 0. Explicitly forbid targeting self or own subtree as sampling host
        if host is not None and _is_qt_valid(host) and (host is self.device or self.device.isAncestorOf(host)):
            self._setFallback("self_target")
            return

        # 1. Prevent recursive sampling / re-entrancy
        if getattr(_SAMPLING_GUARD, "active", False):
            self._setFallback("nested_acrylic")
            return

        # 2. Require a valid same-app host window before checking material rules
        #    (otherwise an unparented popup reports effects_disabled instead of no_host)
        resolved_host = _resolve_host_window(self.device, explicit_host=host)
        if resolved_host is None and self._hostRef is not None:
            resolved_host = _resolve_host_window(self.device, explicit_host=self._hostRef())

        if not _is_qt_valid(resolved_host) or not isinstance(resolved_host, QWidget):
            self._setFallback("no_host")
            return

        if resolved_host is self.device or self.device.isAncestorOf(resolved_host):
            self._setFallback("self_target")
            return

        # 3. Respect solid / high-contrast / host effect restrictions
        if not _popup_effects_allowed(self.device, host=resolved_host):
            mode = _resolve_material_mode(self.device, host=resolved_host)
            self._setFallback("high_contrast" if mode == "high_contrast" else "effects_disabled")
            return

        # 4. Check optional blur dependencies (degrade cleanly to high-opacity fill)
        if not self.isAvailable():
            checkAcrylicAvailability()
            self._setFallback("blur_unavailable")
            return

        if not resolved_host.isVisible() or resolved_host.width() <= 0 or resolved_host.height() <= 0:
            self._setFallback("host_hidden")
            return

        # 5. Protect against nested acrylic ancestors
        if _has_nested_acrylic_ancestor(self.device, own_brush=self):
            self._setFallback("nested_acrylic")
            return

        # 6. Map global rect into host-local logical coordinates and clamp to host bounds
        host_origin = resolved_host.mapToGlobal(QPoint(0, 0))
        local_rect = rect.translated(-host_origin)
        host_bounds = resolved_host.rect()
        visible_overlap = local_rect.intersected(host_bounds)
        if visible_overlap.isEmpty():
            self._setFallback("out_of_host")
            return

        margin = max(4, min(int(round(self.blurRadius * 1.5)), 48))
        sample_rect = local_rect.adjusted(-margin, -margin, margin, margin)
        clipped_rect = sample_rect.intersected(host_bounds)
        if clipped_rect.isEmpty():
            self._setFallback("out_of_host")
            return

        # 7. Inspect host region for sensitive inputs, GPU/WebEngine viewports, or nested acrylic
        exclude_widget = self._resolveOverlayRootToExclude(resolved_host)
        unsafe_reason = _inspect_host_region_safety(
            resolved_host,
            clipped_rect,
            excludeWidget=exclude_widget,
            own_brush=self,
        )
        if unsafe_reason is not None:
            self._setFallback(unsafe_reason)
            return

        # 8. Capture host region at physical DPR into an owned QImage (excluding self)
        dpr = max(1.0, float(resolved_host.devicePixelRatioF() or self.device.devicePixelRatioF() or 1.0))
        self._lastDpr = dpr
        self._lastSampleRect = QRect(clipped_rect)

        phys_w = max(1, int(round(sample_rect.width() * dpr)))
        phys_h = max(1, int(round(sample_rect.height() * dpr)))

        captured = QImage(phys_w, phys_h, QImage.Format.Format_ARGB32_Premultiplied)
        captured.setDevicePixelRatio(dpr)
        base_fill = _popup_surface_color(resolved_host, "base", host=resolved_host)
        if base_fill.alpha() == 0:
            base_fill = _popup_surface_color(resolved_host, "popup", host=resolved_host)
        base_fill.setAlpha(255)
        captured.fill(base_fill)

        _SAMPLING_GUARD.active = True
        painter = QPainter(captured)
        try:
            _render_host_region_excluding(
                painter,
                resolved_host,
                resolved_host,
                sample_rect.topLeft(),
                clipped_rect,
                exclude_widget,
            )
        finally:
            painter.end()
            _SAMPLING_GUARD.active = False

        # 9. Compute lightweight texture/content signature and check bounded LRU cache
        has_texture, sig, avg_rgb = _sample_image_signature(captured)
        host_gen = resolved_host.property("fluentContentGeneration")
        host_gen_val = int(host_gen) if isinstance(host_gen, int) else 0
        theme_key = (
            bool(isDarkTheme()),
            _resolve_material_mode(self.device, host=resolved_host),
        )
        cache_key = (
            _host_cache_token(resolved_host),
            (local_rect.x(), local_rect.y(), local_rect.width(), local_rect.height()),
            round(dpr, 2),
            int(self.blurRadius),
            theme_key,
            self._contentGeneration,
            host_gen_val,
            sig,
        )

        # Uniform solid background: skip heavy blur and suppress artificial glare
        if not has_texture:
            solid_img = QImage(2, 2, QImage.Format.Format_ARGB32_Premultiplied)
            solid_img.fill(QColor(avg_rgb[0], avg_rgb[1], avg_rgb[2], 255))
            _ACRYLIC_BLUR_CACHE.put(cache_key, solid_img, False)
            self.cancelPendingBlur()
            self.image = QPixmap.fromImage(solid_img)
            self._hasVisibleTexture = False
            self._fallbackActive = False
            self._fallbackReason = None
            self.device.update()
            return

        cached = _ACRYLIC_BLUR_CACHE.get(cache_key)
        if cached is not None:
            cached_img, cached_tex = cached
            self.cancelPendingBlur()
            pm = QPixmap.fromImage(cached_img)
            pm.setDevicePixelRatio(dpr)
            self.image = pm
            self._hasVisibleTexture = cached_tex
            self._fallbackActive = False
            self._fallbackReason = None
            self.device.update()
            return

        # 10. Downsample for fast blur and compute normalized margin-crop rectangle
        crop_frac = (
            (local_rect.left() - sample_rect.left()) / max(1, sample_rect.width()),
            (local_rect.top() - sample_rect.top()) / max(1, sample_rect.height()),
            local_rect.width() / max(1, sample_rect.width()),
            local_rect.height() / max(1, sample_rect.height()),
        )

        max_dim = 240
        if self.blurPicSize is not None:
            max_dim = max(32, min(int(self.blurPicSize[0]), int(self.blurPicSize[1])))

        scale = 1.0
        longest = max(phys_w, phys_h)
        if longest > max_dim:
            scale = max_dim / float(longest)
        elif longest > 96:
            scale = 0.5

        if scale < 0.99:
            ds_w = max(8, int(round(phys_w * scale)))
            ds_h = max(8, int(round(phys_h * scale)))
            work_img = captured.scaled(
                ds_w,
                ds_h,
                Qt.AspectRatioMode.IgnoreAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            ).copy()
        else:
            work_img = captured.copy()
        work_img.setDevicePixelRatio(1.0)
        eff_radius = max(1.0, float(self.blurRadius) * dpr * scale)

        # 11. Run async blur on bounded worker pool (or synchronous if requested)
        with self._stateLock:
            self._generation += 1
            gen = self._generation
            if asyncBlur:
                self._blurEvent.clear()

        if not asyncBlur:
            blurred = _blur_and_crop_image(work_img, eff_radius, crop_frac)
            if blurred.isNull():
                self._setFallback("blur_failed")
                return
            _ACRYLIC_BLUR_CACHE.put(cache_key, blurred, True)
            self._onAsyncBlurReady(gen, blurred, True)
            return

        # While async blur runs, keep high-opacity fallback until result arrives
        self._fallbackActive = True
        self._fallbackReason = "pending_async"
        self.image = QPixmap()
        self.device.update()

        _ACRYLIC_BLUR_EXECUTOR.submit(
            (weakref.ref(self), gen, work_img, eff_radius, crop_frac, cache_key, True)
        )

    def setImage(self, image: Union[str, QImage, QPixmap]):
        """ set blurred image explicitly """
        if self._disposed:
            return
        if isinstance(image, str):
            image = QPixmap(image)
        elif isinstance(image, QImage):
            image = QPixmap.fromImage(image)

        self.cancelPendingBlur()
        self.originalImage = image
        if not image.isNull():
            if not _popup_effects_allowed(self.device, host=self.hostWidget()):
                mode = _resolve_material_mode(self.device, host=self.hostWidget())
                self._setFallback("high_contrast" if mode == "high_contrast" else "effects_disabled", clear_image=False)
                self.image = QPixmap()
                return
            if not self.isAvailable():
                checkAcrylicAvailability()
                self._setFallback("blur_unavailable", clear_image=False)
                self.image = QPixmap()
                return

            checkAcrylicAvailability()
            self.image = gaussianBlur(image, self.blurRadius, blurPicSize=self.blurPicSize)
            self._fallbackActive = False
            self._fallbackReason = None
            self._hasVisibleTexture = True
        else:
            self.image = QPixmap()

        if _is_qt_valid(self.device):
            self.device.update()

    def setClipPath(self, path: QPainterPath):
        self.clipPath = path
        if _is_qt_valid(self.device):
            self.device.update()

    def setBlurPicSize(self, size: QSize):
        self.blurPicSize = (size.width(), size.height())

    def textureImage(self):
        texture = QImage(64, 64, QImage.Format_ARGB32_Premultiplied)
        if self._hasVisibleTexture:
            texture.fill(self.luminosityColor)
        else:
            # Suppress artificial luminosity flare on uniform solid backgrounds
            lum = QColor(self.luminosityColor)
            lum.setAlpha(min(lum.alpha(), 8))
            texture.fill(lum)

        # paint tint color
        painter = QPainter(texture)
        painter.fillRect(texture.rect(), self.tintColor)

        # paint noise only when underlying texture exists
        if self._hasVisibleTexture and self.noiseOpacity > 0 and not self.noiseImage.isNull():
            painter.setOpacity(self.noiseOpacity)
            painter.drawImage(texture.rect(), self.noiseImage)
        painter.end()

        return texture

    def _fallbackFillColor(self) -> QColor:
        color = _popup_surface_color(self.device, "popup", host=self.hostWidget())
        if _is_high_contrast_mode(self.device, host=self.hostWidget()) or not _popup_effects_allowed(self.device, host=self.hostWidget()):
            color.setAlpha(255)
            return color
        # High-opacity fallback for sensitive/GPU/no-host/unavailable/pending states
        if self._fallbackReason in ("sensitive_area", "gpu_surface", "blur_unavailable", "no_host"):
            color.setAlpha(255)
        else:
            color.setAlpha(max(color.alpha(), 246))
        return color

    def paint(self, painter: Optional[QPainter] = None):
        if self._disposed or not _is_qt_valid(self.device):
            return
        if getattr(_SAMPLING_GUARD, "active", False):
            return

        device = self.device
        owns_painter = painter is None
        if owns_painter:
            painter = QPainter(device)
        else:
            painter.save()

        try:
            painter.setRenderHints(
                QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform
            )

            if not self.clipPath.isEmpty():
                painter.setClipPath(self.clipPath)

            effects_ok = _popup_effects_allowed(device, host=self.hostWidget())
            use_fallback = (not effects_ok) or self._fallbackActive or self.image.isNull()

            if use_fallback:
                painter.fillRect(device.rect(), self._fallbackFillColor())
                return

            # Draw blurred image smoothly across device rect (DPR-safe, no per-paint copy)
            painter.drawPixmap(device.rect(), self.image)

            # Paint acrylic texture overlay
            painter.fillRect(device.rect(), QBrush(self.textureImage()))
        finally:
            if owns_painter:
                painter.end()
            else:
                painter.restore()
