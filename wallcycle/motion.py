"""Muted local video decoding, shared between previews and X11 desktops."""

import os
import shutil
import struct
import subprocess
from pathlib import Path

from PyQt5.QtCore import QObject, QProcess, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QImage, QPainter, QPixmap
from PyQt5.QtWidgets import QApplication, QWidget

from .style import cover


MOVIES = {".mp4", ".m4v", ".mov", ".webm", ".mkv", ".gif"}


def animated(path):
    return Path(path).suffix.lower() in MOVIES


def supported():
    return (QApplication.platformName() == "xcb" and
            os.environ.get("XDG_SESSION_TYPE", "x11").lower() != "wayland")


def arguments(path, width, height, loop):
    # Accept local video containers only. Ignore audio, subtitles and attachments.
    args = ["-nostdin", "-loglevel", "error", "-threads", "2", "-filter_threads", "2",
            "-protocol_whitelist", "file", "-format_whitelist", "mov,matroska,gif"]
    if loop:
        args += ["-stream_loop", "-1", "-re"]
    args += ["-i", str(Path(path).absolute()), "-map", "0:V:0", "-an", "-sn", "-dn"]
    scale = (f"scale=min(iw\\,{width}):min(ih\\,{height}):"
             "force_original_aspect_ratio=decrease:flags=fast_bilinear")
    if not loop:
        args += ["-frames:v", "1"]
    return args + ["-vf", ("fps=24," if loop else "") + scale, "-pix_fmt", "bgr24",
                   "-threads:v", "1", "-c:v", "bmp", "-f", "image2pipe", "pipe:1"]


def poster(path, width, height):
    """Called only on an import/thumbnail worker thread."""
    try:
        result = subprocess.run(["ffmpeg", *arguments(path, width, height, False)],
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                check=True, timeout=10)
        return QImage.fromData(result.stdout, "BMP")
    except (OSError, subprocess.SubprocessError):
        return QImage()


class Decoder(QObject):
    frame = pyqtSignal()
    failed = pyqtSignal()

    def __init__(self, parent):
        super().__init__(parent)
        self.path = ""
        self.pixmap = QPixmap()
        self.process = None
        self.buffer = bytearray()
        self.watchdog = QTimer(self, singleShot=True, interval=10000)
        self.watchdog.timeout.connect(self._fail)
        QApplication.instance().aboutToQuit.connect(self.stop)

    def start(self, path, width=1920, height=1080):
        if path == self.path:
            return
        self.stop()
        self.path = path
        proc = self.process = QProcess(self)
        proc.readyReadStandardOutput.connect(self._read)
        proc.errorOccurred.connect(self._terminated)
        proc.finished.connect(self._terminated)
        self.watchdog.start()
        proc.start("ffmpeg", arguments(path, width, height, True))

    def _read(self):
        if self.sender() is not self.process:
            return
        self.buffer.extend(self.process.readAllStandardOutput().data())
        # Each BMP carries its own length. Pipe reads can split a header or
        # contain multiple frames. Drop stale frames when the UI falls behind.
        latest = None
        offset = 0
        while len(self.buffer) - offset >= 6:
            magic, size = struct.unpack_from("<2sI", self.buffer, offset)
            if magic != b"BM" or not 54 <= size <= 8 * 1024 * 1024:
                self._fail()
                return
            if len(self.buffer) - offset < size:
                break
            latest = offset, offset + size
            offset += size
        if latest:
            image = QImage.fromData(bytes(self.buffer[slice(*latest)]), "BMP")
            del self.buffer[:offset]
            if image.isNull():
                self._fail()
                return
            self.watchdog.start()
            self.pixmap = QPixmap.fromImage(image)
            self.frame.emit()

    def _terminated(self, *args):
        if self.sender() is self.process:
            self._fail()

    def _fail(self):
        self.stop()
        self.failed.emit()

    def stop(self):
        self.watchdog.stop()
        proc, self.process = self.process, None
        if proc:
            if proc.state() != QProcess.NotRunning:
                proc.kill()
                proc.waitForFinished(1000)
            proc.deleteLater()
        self.path = ""
        self.buffer.clear()
        self.pixmap = QPixmap()


class Surface(QWidget):
    """A desktop-type window with an empty input region, one per monitor."""

    def __init__(self, screen):
        super().__init__(None, Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnBottomHint
                         | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput)
        self.setWindowTitle("映景动态壁纸")
        self.setAttribute(Qt.WA_X11NetWmWindowTypeDesktop)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.NoFocus)
        self.pixmap = QPixmap()
        self.setGeometry(screen.geometry())
        screen.geometryChanged.connect(self.setGeometry)

    def paintEvent(self, event):
        painter = QPainter(self)
        if not self.pixmap.isNull():
            cover(painter, self.rect(), self.pixmap, 0)
        else:
            painter.fillRect(self.rect(), Qt.black)


class Motion(QObject):
    def __init__(self, parent):
        super().__init__(parent)
        self.decoder = Decoder(self)
        self.decoder.frame.connect(self._paint)
        self.windows = {}
        self.icons = QTimer(self, interval=2000)
        self.icons.timeout.connect(self._icons)
        app = QApplication.instance()
        app.screenAdded.connect(self._screens)
        app.screenRemoved.connect(self._screens)
        app.aboutToQuit.connect(self.stop)

    def start(self, path):
        if not supported():
            raise RuntimeError("动态桌面需要 X11，请在登录时选择「Ubuntu on Xorg」。")
        if not shutil.which("ffmpeg"):
            raise RuntimeError("动态壁纸需要 FFmpeg，请安装 ffmpeg。")
        self.decoder.start(path)

    def _screens(self, *args):
        if not self.decoder.pixmap.isNull():
            self._paint()

    def _icons(self):
        if not self.windows or QApplication.platformName() != "xcb":
            return
        try:
            from .icons import refresh_icons
            refresh_icons(self.windows.values())
        except (ImportError, ValueError):
            self.icons.stop()

    def _paint(self):
        screens = QApplication.screens()
        for screen in list(self.windows):
            if screen not in screens:
                self.windows.pop(screen).deleteLater()
        added = False
        for screen in screens:
            if screen not in self.windows:
                self.windows[screen] = Surface(screen)
                added = True
            surface = self.windows[screen]
            surface.pixmap = self.decoder.pixmap
            if not surface.isVisible():
                surface.show()
                surface.lower()
            surface.update()
        if added and supported():
            self.icons.start()
            QTimer.singleShot(120, self._icons)

    def stop(self):
        self.icons.stop()
        self.decoder.stop()
        for surface in self.windows.values():
            surface.hide()
            surface.deleteLater()
        self.windows.clear()
