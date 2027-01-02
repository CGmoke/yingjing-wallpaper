"""Playback controller. GUI and tray controls use the same timeline."""

import math
import time
from pathlib import Path

from PIL import Image
from PyQt5.QtCore import QObject, QTimer, Qt, pyqtSignal

from .library import Sequence
from .motion import Motion, animated
from . import motion


class Player(QObject):
    changed = pyqtSignal()
    notice = pyqtSignal(str)

    def __init__(self, library, desktop, config):
        super().__init__()
        self.lib = library
        self.desktop = desktop
        self.config = config
        self.motion = Motion(self)
        self.motion.decoder.failed.connect(self._video_failed)
        self.queue = Sequence()
        self.preview = library.current or next(iter(library.paths), "")
        self.timer = QTimer(self, singleShot=True, timerType=Qt.PreciseTimer)
        self.timer.timeout.connect(self._timeout)
        self.deadline = 0
        self.running = False
        self.paused = bool(library.current)
        self.expected = {}
        self.desktop.background_changed.connect(self._background_changed)
        self.unavailable = set()
        self._last_choices = []

    @property
    def remaining(self):
        return max(0, math.ceil(self.deadline - time.monotonic())) if self.running else 0

    def save(self):
        try:
            self.lib.save(self.config)
        except OSError as exc:
            self.notice.emit(f"无法保存设置，请检查配置目录的权限和磁盘空间。{exc}")

    def schedule(self):
        self.timer.stop()
        if self.running:
            self.deadline = time.monotonic() + self.lib.seconds
            # QTimer only accepts a signed 32-bit millisecond interval.
            self._wait()

    def _timeout(self):
        if not self.running:
            return
        if time.monotonic() < self.deadline:
            self._wait()
        elif self.motion.decoder.path and len(self._choices()) == 1:
            if not self._background_changed():
                self.schedule()
        else:
            self.step()

    def _wait(self):
        self.timer.start(min(2_147_483_647, max(1, math.ceil(
            (self.deadline - time.monotonic()) * 1000))))

    def _choices(self):
        choices = [p for p in self.lib.playlist if p not in self.unavailable]
        if self._last_choices != choices:
            self.queue.reset()
            self._last_choices = choices
        return choices

    def play(self, preferred=None):
        self.unavailable.clear()
        self.queue.reset()
        choices = self._choices()
        path = preferred if preferred in choices else self.preview
        self._display(path if path in choices else next(iter(choices), ""))

    def play_only(self, path):
        if path in self.lib.paths:
            self.lib.chosen = {path}
            self.play(path)

    def _background_changed(self):
        if not self.running or self.desktop.snapshot() == self.expected:
            return False
        # The next playback session should restore the user's new wallpaper.
        self.lib.original = {}
        self.pause()
        self.save()
        self.notice.emit("系统壁纸已更换，映景已暂停轮播。")
        return True

    def _video_failed(self):
        if self.running:
            self.unavailable.add(self.lib.current)
            self.notice.emit("动态壁纸解码失败，已跳过。请检查视频文件。")
            self.step()

    def _display(self, path):
        # Check the next file right before use. A removable drive can disappear
        # between two ticks, even if its thumbnail is still visible.
        while path:
            movie = animated(path)
            if movie and not motion.supported():
                self.unavailable.update(entry for entry in self.lib.playlist if animated(entry))
                path = next(iter(self._choices()), "")
                if not path:
                    self.pause()
                    self.notice.emit("动态桌面需要 X11，请在登录时选择「Ubuntu on Xorg」。")
                    return
                self.notice.emit("动态桌面需要 X11，当前会话只轮播静态壁纸。")
                continue
            try:
                if movie:
                    if not Path(path).is_file():
                        raise FileNotFoundError(path)
                else:
                    with Image.open(path) as image:
                        image.verify()
            except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
                self.unavailable.add(path)
                remaining = self._choices()
                if not remaining:
                    break
                pivot = self.lib.paths.index(path)
                path = next((p for p in self.lib.paths[pivot+1:] if p in self.lib.chosen
                             and p not in self.unavailable), remaining[0])
                continue
            try:
                # A timer can fire before the pending GSettings notification.
                if self._background_changed():
                    return
                if not self.lib.original:
                    self.lib.original = self.desktop.snapshot()
                if movie:
                    # Keep GNOME's own wallpaper underneath the animated layer.
                    self.expected = self.desktop.snapshot()
                    self.motion.start(path)
                else:
                    self.desktop.show(path)
                    self.expected = self.desktop.wallpaper(path)
                    self.motion.stop()
            except (RuntimeError, OSError, ValueError) as exc:
                self.pause()
                self.notice.emit(f"无法切换壁纸。{exc}")
                return
            self.lib.current = self.preview = path
            self.running = True
            self.paused = False
            if self._background_changed():
                return
            self.schedule()
            self.save()
            self.changed.emit()
            return
        self.pause()
        if self.lib.chosen:
            self.notice.emit("找不到可用的壁纸，已暂停。请检查原文件位置后重新开始。")

    def pause(self):
        self.paused = self.paused or self.running
        self.running = False
        self.motion.stop()
        self.timer.stop()
        self.changed.emit()

    def toggle(self):
        if self.running:
            self.pause()
        else:
            self.play()

    def browse(self, path):
        if self.running and path in self.lib.chosen:
            self.play(path)
        else:
            self.preview = path
            self.changed.emit()

    def step(self, direction=1):
        if self.running:
            choices = self._choices()
            path = self.queue.step(choices, self.lib.current, direction, self.lib.shuffle)
            self._display(path)
        elif self.lib.paths:
            paths = self.lib.playlist if self.preview in self.lib.chosen else self.lib.paths
            self.preview = self.queue.step(paths, self.preview, direction, False)
            self.changed.emit()

    def edited(self):
        """Reconcile the running wallpaper after a change to the library."""
        self.queue.reset()
        self.unavailable.clear()
        if self.preview not in self.lib.paths:
            self.preview = self.lib.current or next(iter(self.lib.paths), "")
        self.save()
        if self.running and self.lib.current not in self.lib.chosen:
            self.play()
        else:
            self.changed.emit()

    def restore(self):
        self.pause()
        if self.lib.original:
            try:
                self.desktop.write(self.lib.original)
            except (RuntimeError, OSError, ValueError) as exc:
                self.notice.emit(f"无法恢复壁纸。{exc}")
                return
            self.lib.original = {}
            self.lib.current = ""
            self.paused = False
            self.save()
            self.changed.emit()
            self.notice.emit("已恢复轮播前的桌面壁纸。")
