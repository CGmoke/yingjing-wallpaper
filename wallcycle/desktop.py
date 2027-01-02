"""GNOME wallpaper and per-user XDG login integration."""

from pathlib import Path

from gi.repository import Gio, GLib
from PyQt5.QtCore import QObject, pyqtSignal

from .library import atomic_write, config_home


APP_ID = "io.github.yingjing.Wallpaper"
ROOT = Path(__file__).resolve().parent.parent
ICON = ROOT / "wallcycle" / "icon.svg"
STARTUP = config_home() / "autostart" / (APP_ID + ".desktop")
CONFIG = config_home() / "yingjing" / "library.json"


def desktop_entry(root, *, autostart=False):
    script = str(Path(root) / "yingjing.py")
    for char in ('\\', '"', '`', '$'):
        script = script.replace(char, '\\' + char)
    script = script.replace("%", "%%").replace('\\', '\\\\')
    flag = " --autoplay" if autostart else ""
    return f"""[Desktop Entry]
Type=Application
Name=映景 · 桌面壁纸轮播
GenericName=壁纸播放器
Comment=静音循环播放视频、GIF 和本地图片壁纸
Exec="{script}"{flag}
Icon={Path(root) / 'wallcycle' / 'icon.svg'}
StartupWMClass=yingjing
Terminal=false
Categories=Utility;
Keywords=壁纸;桌面;动态壁纸;视频;轮播;Wallpaper;Yingjing;
X-GNOME-Autostart-enabled=true
"""


def set_startup(enabled):
    if enabled:
        atomic_write(STARTUP, desktop_entry(ROOT, autostart=True))
    else:
        STARTUP.unlink(missing_ok=True)


def startup_enabled():
    if not STARTUP.exists():
        return False
    try:
        entry = GLib.KeyFile()
        entry.load_from_file(str(STARTUP), GLib.KeyFileFlags.NONE)
        group = "Desktop Entry"
        keys = entry.get_keys(group)[0]
        return (not ("Hidden" in keys and entry.get_boolean(group, "Hidden"))
                and ("X-GNOME-Autostart-enabled" not in keys
                     or entry.get_boolean(group, "X-GNOME-Autostart-enabled")))
    except GLib.Error:
        return False


class Desktop(QObject):
    background_changed = pyqtSignal()
    SCHEMA = "org.gnome.desktop.background"

    def __init__(self):
        super().__init__()
        src = Gio.SettingsSchemaSource.get_default()
        schema = src and src.lookup(self.SCHEMA, True)
        if not schema:
            raise RuntimeError("系统中找不到 GNOME 桌面背景设置。请在 Ubuntu GNOME 中运行。")
        self.settings = Gio.Settings.new(self.SCHEMA)
        self.keys = [k for k in ("picture-uri", "picture-uri-dark", "picture-options")
                     if schema.has_key(k)]
        self.settings.delay()
        self.handler = self.settings.connect("changed", self._changed)
        # GSettings only notifies subscribers about keys read after connecting.
        self.snapshot()

    def _changed(self, settings, key):
        if key in self.keys:
            self.background_changed.emit()

    def snapshot(self):
        return {key: self.settings.get_string(key) for key in self.keys}

    def write(self, values):
        # delay() batches the backend write, but set_string emits local signals
        # synchronously while light and dark URIs are still being assembled.
        with self.settings.handler_block(self.handler):
            self._apply(values)

    def _apply(self, values):
        try:
            for key in self.keys:
                if key in values and not self.settings.set_string(key, values[key]):
                    raise RuntimeError("桌面壁纸设置已被系统锁定，请检查 GNOME 设置权限。")
            self.settings.apply()
            Gio.Settings.sync()
        except Exception:
            self.settings.revert()
            raise

    def wallpaper(self, path):
        uri = Path(path).as_uri()
        values = {"picture-uri": uri, "picture-uri-dark": uri, "picture-options": "zoom"}
        return {key: values[key] for key in self.keys}

    def show(self, path):
        self.write(self.wallpaper(path))
