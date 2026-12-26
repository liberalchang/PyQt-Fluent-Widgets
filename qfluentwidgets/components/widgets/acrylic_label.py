# coding:utf-8
import importlib.util
import sys
import threading
import warnings
from typing import Callable, Optional, Tuple, Union

from PySide6.QtCore import Qt, QThread, Signal, SIGNAL, QRect, QSize
from PySide6.QtGui import QBrush, QColor, QImage, QPainter, QPixmap, QPainterPath
from PySide6.QtWidgets import QLabel, QApplication, QWidget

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


class AcrylicBrush:
    """ Acrylic brush """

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

    def setBlurRadius(self, radius: int):
        if radius == self.blurRadius:
            return

        self.blurRadius = radius
        self.setImage(self.originalImage)

    def setTintColor(self, color: QColor):
        self.tintColor = QColor(color)
        self.device.update()

    def setLuminosityColor(self, color: QColor):
        self.luminosityColor = QColor(color)
        self.device.update()

    def isAvailable(self):
        return isAcrylicAvailable if not _blur_resolved else (_blur_impl is not None)

    def grabImage(self, rect: QRect):
        """ grab image from screen

        Parameters
        ----------
        rect: QRect
            grabbed region
        """
        screen = getCurrentScreen()
        if not screen:
            screen = QApplication.screens()[0]

        x, y, w, h = rect.x(), rect.y(), rect.width(), rect.height()
        x -= screen.geometry().x()
        y -= screen.geometry().y()
        self.setImage(screen.grabWindow(0, x, y, w, h))

    def setImage(self, image: Union[str, QImage, QPixmap]):
        """ set blurred image """
        if isinstance(image, str):
            image = QPixmap(image)
        elif isinstance(image, QImage):
            image = QPixmap.fromImage(image)

        self.originalImage = image
        if not image.isNull():
            checkAcrylicAvailability()

            self.image = gaussianBlur(image, self.blurRadius, blurPicSize=self.blurPicSize)

        self.device.update()

    def setClipPath(self, path: QPainterPath):
        self.clipPath = path
        self.device.update()

    def setBlurPicSize(self, size: QSize):
        self.blurPicSize = (size.width(), size.height())

    def textureImage(self):
        texture = QImage(64, 64, QImage.Format_ARGB32_Premultiplied)
        texture.fill(self.luminosityColor)

        # paint tint color
        painter = QPainter(texture)
        painter.fillRect(texture.rect(), self.tintColor)

        # paint noise
        painter.setOpacity(self.noiseOpacity)
        painter.drawImage(texture.rect(), self.noiseImage)

        return texture

    def paint(self):
        device = self.device

        painter = QPainter(device)
        painter.setRenderHints(QPainter.Antialiasing)

        if not self.clipPath.isEmpty():
            painter.setClipPath(self.clipPath)

        # paint image
        image = self.image.scaled(device.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
        painter.drawPixmap(0, 0, image)

        # paint acrylic texture
        painter.fillRect(device.rect(), QBrush(self.textureImage()))
