"""Shared painting primitives, icons and application palette."""

from functools import lru_cache

from PyQt5.QtCore import QRectF, QSize, Qt
from PyQt5.QtGui import QColor, QFont, QPainter, QPainterPath, QPixmap, QIcon
from PyQt5.QtSvg import QSvgRenderer
from PyQt5.QtWidgets import QAbstractButton, QPushButton, QWidget, QLineEdit, QHBoxLayout
from PyQt5.QtGui import QIntValidator


PURPLE = "#654EE9"
INK = "#202137"
MUTED = "#70758C"
DANGER = "#CD3856"

PATHS = {
    "plus": "M5 12h14M12 5v14",
    "minus": "M5 12h14",
    "left": "M15 5l-7 7 7 7",
    "right": "M9 5l7 7-7 7",
    "down": "M6 9l6 6 6-6",
    "up": "M6 15l6-6 6 6",
    "expand": "M4 10V4h6m4 0h6v6m0 4v6h-6m-4 0H4v-6",
    "play": "M6.5 4.5q0-2 2-1l12 7.5q1.5 1 0 2l-12 7.5q-2 1-2-1z",
    "pause": "M6 4h3v16H6zM15 4h3v16h-3z",
    "loop": "M2.7 10V8a2.8 2.8 0 0 1 3-3H20m-3-3 3 3-3 3M21.3 14v2a2.8 2.8 0 0 1-3 3H4m3 3-3-3 3-3",
    "shuffle": "M3 5h2c6.5 0 7.5 14 14 14h2m-3-3 3 3-3 3M3 19h2q3 0 5-4m4-6q2-4 5-4h2m-3-3 3 3-3 3",
    "check": "M4.5 12.5l5 5 10-11",
    "trash": "M3 6h18M9 6V3h6v3M5.5 6l1 13q0 2 2 2h7q2 0 2-2l1-13M10 10v7m4-7v7",
    "close": "M6 6l12 12M6 18 18 6",
    "more": "M5 12h.1M12 12h.1M19 12h.1",
    "restore": "M4 10a8.5 8.5 0 1 1 1 7M4 4v6h6",
    "folder": "M2 7V5a2 2 0 0 1 2-2h5l3 3h8a2 2 0 0 1 2 2v11a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V7M2 10h20",
    "picture": "M5 3h14q2 0 2 2v14q0 2-2 2H5q-2 0-2-2V5q0-2 2-2zM3 17l5-5 4 4 4-6 5 7M8 8a1 1 0 1 0 2 0 1 1 0 1 0-2 0",
    "manage": "M4 3h16q1 0 1 1v16q0 1-1 1H4q-1 0-1-1V4q0-1 1-1zM7.5 12l3 3 6-6",
    "skip": "M5 5l10 7-10 7zM19 5v14",
    "exit": "M10 3H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h5M9 12h12m-5-5 5 5-5 5",
    "sound": "M4 10v5m5-10v14m6-11v9m5-7v4",
    "help": "M12 2a10 10 0 1 0 .01 0M9 9a3 3 0 1 1 4 3q-1 .5-1 2m0 3h.1",
}

@lru_cache(maxsize=128)
def icon(name, color=INK, size=20):
    stroke = 3.6 if name == "more" else 2.3 if name in ("check", "sound") else 1.85
    fill = color if name in ("play", "pause") else "none"
    xml = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
           f'<path d="{PATHS[name]}" fill="{fill}" stroke="{color}" stroke-width="{stroke}" '
           'stroke-linecap="round" stroke-linejoin="round"/></svg>')
    pic = QPixmap(size * 2, size * 2)
    pic.fill(Qt.transparent)
    painter = QPainter(pic)
    QSvgRenderer(xml.encode()).render(painter)
    painter.end()
    pic.setDevicePixelRatio(2)
    return QIcon(pic)


def font(size, bold=False):
    f = QFont("Noto Sans CJK SC")
    f.setPixelSize(size)
    f.setWeight(QFont.DemiBold if bold else QFont.Normal)
    return f


def button(label, action=None, glyph="", color=INK, style="secondary", size=18):
    b = QPushButton(label)
    b.setObjectName(style)
    b.setCursor(Qt.PointingHandCursor)
    if glyph:
        b.setIcon(icon(glyph, color, size))
        b.setIconSize(QSize(size, size))
    if action:
        b.clicked.connect(lambda: action())
    return b


def cover(p, rect, pixmap, radius):
    """Fill the rectangle without stretching portrait or wide images."""
    ratio = min(pixmap.width() / rect.width(), pixmap.height() / rect.height())
    w, h = rect.width() * ratio, rect.height() * ratio
    source = QRectF((pixmap.width()-w)/2, (pixmap.height()-h)/2, w, h)
    clip = QPainterPath()
    clip.addRoundedRect(QRectF(rect), radius, radius)
    p.save()
    p.setClipPath(clip)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.drawPixmap(QRectF(rect), pixmap, source)
    p.restore()


class Switch(QAbstractButton):
    def __init__(self):
        super().__init__()
        self.setCheckable(True)
        self.setFixedSize(47, 29)
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName("登录时自动轮播")

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QColor("#B5A7FF") if self.hasFocus() else Qt.NoPen)
        p.setBrush(QColor(PURPLE if self.isChecked() else "#C5C8D6"))
        p.drawRoundedRect(2, 3, 43, 23, 12, 12)
        p.setPen(Qt.NoPen)
        p.setBrush(Qt.white)
        p.drawEllipse(25 if self.isChecked() else 5, 6, 17, 17)


class Stepper(QWidget):
    def __init__(self, name, callback):
        super().__init__()
        self.setObjectName("step")
        self.setAttribute(Qt.WA_StyledBackground)
        self.callback = callback
        self.minimum = 1
        self.maximum = 999
        self.value = 1
        self.setFixedHeight(38)
        row = QHBoxLayout(self)
        row.setContentsMargins(3, 2, 3, 2)
        row.setSpacing(0)
        self.edit = QLineEdit()
        self.edit.setMinimumWidth(32)
        self.edit.setAlignment(Qt.AlignCenter)
        self.edit.setAccessibleName(name)
        self.edit.setValidator(QIntValidator(0, 999999, self))
        self.edit.editingFinished.connect(self.finish)
        self.less = button("", lambda: self.change(self.value - 1), "minus", "#46495F", "stepButton")
        self.more = button("", lambda: self.change(self.value + 1), "plus", "#46495F", "stepButton")
        for b, verb in [(self.less, "减少"), (self.more, "增加")]:
            b.setFixedSize(31, 31)
            b.setAutoRepeat(True)
            b.setAccessibleName(verb + name)
        row.addWidget(self.less)
        row.addWidget(self.edit, 1)
        row.addWidget(self.more)

    def finish(self):
        text = self.edit.text()
        self.change(int(text) if text.isdecimal() else self.value)

    def change(self, n):
        n = max(self.minimum, min(n, self.maximum))
        changed = self.value != n
        self.update_value(n)
        if changed:
            self.callback(n)

    def update_value(self, n):
        self.value = n
        self.edit.setText(str(n))
        self.less.setEnabled(n > self.minimum)
        self.more.setEnabled(n < self.maximum)


STYLE = """
QWidget { font-family: "Noto Sans CJK SC"; font-size: 14px; color: #24263D; }
QMainWindow, QWidget#root { background: #F5F6FB; }
QWidget#panel { background: white; border: 1px solid #E6E7F0; border-radius: 18px; }
QLabel { background: transparent; }
QLabel#heading { font-size: 20px; font-weight: 600; color: #1D2037; }
QLabel#muted { color: #73788E; font-size: 13px; }
QLabel#setting { color: #494D66; font-size: 14px; }
QPushButton { background: white; border: 1px solid #DFE1EB; border-radius: 9px; padding: 0 14px;
             min-height: 36px; font-weight: 500; }
QPushButton:hover { background: #F1F0FD; color: #503BCE; }
QPushButton:pressed { background: #E5E2FF; }
QPushButton#primary { border: 0; color: white; background: #654EE9; border-radius: 11px;
                        font-size: 16px; font-weight: 600; min-height: 46px; }
QPushButton#primary:hover { background: #5842DA; }
QPushButton#primary:pressed { background: #4935C4; }
QPushButton#primary:disabled { background: #ABA3DC; color: #FCFCFF; }
QPushButton#add, QPushButton#extra { color: #5941DA; background: #EAE7FF; border: 0;
                                  border-top-right-radius: 0; border-bottom-right-radius: 0; min-height: 38px; }
QPushButton#extra { border-radius: 0; border-top-right-radius: 9px; border-bottom-right-radius: 9px;
                     padding: 0 8px; border-left: 1px solid #D8D1FA; }
QPushButton#add:hover, QPushButton#extra:hover { background: #DEDAFF; }
QPushButton#remove { color: #BC2646; background: #FFE3EA; border-color: #FFD6E0; }
QPushButton#remove:disabled, QPushButton:disabled { color: #A4A7B8; background: #ECEEF5; }
QPushButton#transparent, QPushButton#stepButton, QPushButton#segment, QPushButton#unit {
    border: 1px solid transparent; min-height: 0; padding: 0; background: transparent; border-radius: 7px; }
QPushButton#transparent:hover, QPushButton#stepButton:hover { background: #ECEAFB; }
QWidget#step, QPushButton#unit { border: 1px solid #DFE2EC; background: #FAFBFF; border-radius: 9px; }
QPushButton#unit:hover { border-color: #B0A5EE; }
QLineEdit { background: transparent; border: 0; font-family: "Lato", "Ubuntu Sans"; font-weight: 600;
            font-size: 16px; padding: 0; selection-background-color: #654EE9; }
QLineEdit:focus { background: #EDE9FF; border-radius: 4px; }
QWidget#segments { background: #F1F2F8; border-radius: 10px; }
QPushButton#segment { color: #61657E; }
QPushButton#segment:hover { color: #4930CA; }
QPushButton#segment:checked { background: white; border-color: #E6E6F0; color: #6046DC; font-weight: 600; }
QPushButton#glass { border: 1px solid rgba(255,255,255,30); border-radius: 18px;
                    min-height: 0; padding: 0; background: rgba(14,19,38,108); color: white; }
QPushButton#glass:hover { background: rgba(14,19,38,195); }
QPushButton:focus, QPushButton#segment:focus, QPushButton#stepButton:focus,
QPushButton#transparent:focus, QPushButton#unit:focus { border: 1px solid #9F8AEA; }
QPushButton#glass:focus { border: 1px solid white; }
QListView { background: transparent; border: none; outline: none; }
QScrollBar:vertical { width: 8px; margin: 4px 0; background: transparent; }
QScrollBar::handle:vertical { background: #C9CBDB; border-radius: 4px; min-height: 35px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QMenu { background: #FFFFFF; padding: 6px; border: 1px solid #DEDDE8; border-radius: 9px; }
QMenu::item { padding: 7px 20px 7px 14px; border-radius: 5px; }
QMenu::item:selected { background: #EEEBFE; color: #543ACC; }
QMenu::item:disabled { color: #9697A9; }
QMenu::separator { height: 1px; background: #ECEDF3; margin: 5px; }
QToolTip { color: white; background: #2B2C45; border: 0; padding: 4px 6px; }
QLabel#notice { background: #272944; color: white; padding: 9px 18px; border-radius: 10px; }
"""
