# coding:utf-8
from enum import Enum

_HYBRID_TYPES_REGISTERED = False


class HybridQml(Enum):
    """ Hybrid QML Resource Paths """
    TITLE_BAR = "qrc:/qml/TitleBar.qml"
    SIDE_NAV = "qrc:/qml/SideNavigation.qml"
    SPLASH = "qrc:/qml/Splash.qml"

    @property
    def path(self):
        return self.value


def ensure_hybrid_qml_types_registered() -> None:
    """Register Hybrid custom QML types once per process before engine creation.

    Note: Per-window `CommunicationBridge` instances are exposed via each
    `QQuickWidget.rootContext().setContextProperty("bridge", ...)` rather than
    `qmlRegisterSingletonInstance`, avoiding Qt 6.12 metatype/QML module
    corruption when a singleton is registered after a `QQmlEngine` already exists
    as well as cross-window/dangling-pointer issues.
    """
    global _HYBRID_TYPES_REGISTERED
    if _HYBRID_TYPES_REGISTERED:
        return

    from PySide6.QtQml import qmlRegisterType
    from .svg_icon_item import SvgIconItem

    qmlRegisterType(SvgIconItem, "FluentUI", 1, 0, "SvgIcon")
    _HYBRID_TYPES_REGISTERED = True
