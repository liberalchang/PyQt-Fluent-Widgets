# coding: utf-8
from typing import List, Optional
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication, QWidget

from .config import qconfig


def setFontFamilies(families: List[str], save: bool = False) -> None:
    """ set the font families used by all widgets

    Parameters
    ----------
    families: List[str]
        font family names, the default value is `['Segoe UI', 'Microsoft YaHei', 'PingFang SC']`

    save: bool
        whether to save the change to config file
    """
    qconfig.set(qconfig.fontFamilies, families, save)


def fontFamilies() -> List[str]:
    """ Returns the font families used by all widgets """
    return qconfig.get(qconfig.fontFamilies).copy()


def setFont(widget: QWidget, fontSize: int = 14, weight: QFont.Weight = QFont.Normal) -> None:
    """ set the font of widget

    Parameters
    ----------
    widget: QWidget
        the widget to set font

    fontSize: int
        font pixel size

    weight: `QFont.Weight`
        font weight
    """
    widget.setFont(getFont(fontSize, weight))


def getFont(fontSize: int = 14, weight: QFont.Weight = QFont.Normal) -> QFont:
    """ create font

    Parameters
    ----------
    fontSize: int
        逻辑字号（按 96 DPI 下的 px 语义传入，内部转为 pointSize）。
        使用 pointSize 而非 pixelSize，避免 pointSize()==-1 时
        Qt/样式回写 setPointSize(-1) 产生告警。

    weight: `QFont.Weight`
        font weight
    """
    font = QFont()
    font.setFamilies(qconfig.get(qconfig.fontFamilies))
    # 96 DPI 下 1px ≈ 0.75pt；保证 pointSize > 0
    font.setPointSizeF(max(1.0, float(fontSize) * 72.0 / 96.0))
    font.setWeight(weight)
    return font


def fontPixelSize(font: QFont, widget: Optional[QWidget] = None, default: int = 14) -> int:
    """Return a strictly positive pixel font size for both pixel- and point-sized fonts.

    Falls back to ``pointSizeF() * logicalDpiY / 72`` when ``font.pixelSize() <= 0``
    (which is always the case for fonts created via ``getFont()`` / ``setPointSizeF()``).
    """
    px = font.pixelSize()
    if px > 0:
        return px

    pt = font.pointSizeF()
    if pt <= 0:
        pt = float(font.pointSize())

    if pt > 0:
        dpi = 96.0
        if widget is not None:
            try:
                wdpi = float(widget.logicalDpiY())
                if wdpi > 0:
                    dpi = wdpi
            except Exception:
                pass
        else:
            app = QApplication.instance()
            if app is not None:
                screen = app.primaryScreen()
                if screen is not None:
                    sdpi = float(screen.logicalDotsPerInchY())
                    if sdpi > 0:
                        dpi = sdpi
        return max(1, int(round(pt * dpi / 72.0)))

    return max(1, int(default))


def fontStyleSheet(font: QFont) -> str:
    """ Returns the style sheet of font """
    families = []
    for family in font.families():
        families.append(f"'{family}'")

    # 优先 pixelSize；若为 -1（pointSize 字体）则用 pointSize pt
    px = font.pixelSize()
    if px > 0:
        sizePart = f"{px}px"
    else:
        sizePart = f"{max(1, font.pointSize())}pt"

    qss = f"font: {sizePart} {','.join(families)}"
    return qss