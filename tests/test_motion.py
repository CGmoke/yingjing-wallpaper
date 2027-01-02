from pathlib import Path
import shutil
import subprocess
import time

import pytest
from PIL import Image
from PyQt5.QtCore import Qt
from PyQt5.QtTest import QSignalSpy, QTest

from wallcycle import motion
from wallcycle.desktop import Desktop
from wallcycle.images import read_image, scan
from wallcycle.library import Library
from wallcycle.player import Player
from wallcycle.window import MainWindow

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg required")


def until(predicate, timeout=5):
    end = time.monotonic() + timeout
    while time.monotonic() < end and not predicate():
        QTest.qWait(20)
    assert predicate()


@pytest.fixture
def clip(tmp_path):
    path = tmp_path / "动态 测试 #1.MP4"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i",
                    "testsrc2=size=160x90:rate=12:duration=0.5", "-threads", "1",
                    "-c:v", "mpeg4", str(path)], check=True)
    return str(path)


@pytest.fixture
def player(tmp_path, app, clip, images, monkeypatch):
    monkeypatch.setattr(motion, "supported", lambda: True)
    lib = Library(amount=1)
    lib.add([clip, images[0]])
    obj = Player(lib, Desktop(), tmp_path / "config.json")
    yield obj
    obj.pause()
    app.processEvents()


def test_scan_and_poster(clip, images):
    folder = Path(clip).parent
    (folder / "损坏.webm").write_bytes(b"bad")
    animation = folder / "动画.gif"
    Image.new("RGB", (30, 20), "red").save(animation, save_all=True, duration=150,
        append_images=[Image.new("RGB", (30, 20), "blue")], loop=0)
    items, invalid, dup = scan([folder, clip, images[0]], [])
    assert set(items) == {clip, str(animation), images[0]}
    assert (invalid, dup) == (1, 1)
    for item in items:
        image, _ = read_image(item, 100, 60)
        assert not image.isNull() and image.width() <= 100 and image.height() <= 60


def test_single_loop_switch_and_external_pause(player, clip, images):
    d = player.motion.decoder
    initial = player.desktop.snapshot()
    player.play_only(clip)
    proc = d.process
    until(lambda: bool(player.motion.windows))
    assert player.desktop.snapshot() == initial
    assert all(w.windowFlags() & Qt.WindowTransparentForInput for w in player.motion.windows.values())
    first = d.pixmap.toImage()
    until(lambda: d.pixmap.toImage() != first)
    QTest.qWait(1150)
    assert player.running and d.process is proc
    player.lib.set_count(2)
    player.edited()
    player.step()
    assert player.lib.current == images[0]
    assert not player.motion.windows and d.process is None
    player.step()
    until(lambda: bool(player.motion.windows))
    other = Desktop()
    other.show(images[3])
    until(lambda: player.paused)
    assert d.process is None and not player.motion.windows
    assert other.snapshot() == other.wallpaper(images[3])


def test_preview_pause_and_remove(player, clip, images):
    win = MainWindow(player, tray=False)
    win.show()
    try:
        until(lambda: win.preview.try_video.isVisible())
        QTest.mouseClick(win.preview.try_video, Qt.LeftButton)
        until(lambda: not win.preview.sample.pixmap.isNull())
        assert not player.running and not player.motion.windows
        QTest.mouseClick(win.play, Qt.LeftButton)
        until(lambda: bool(player.motion.windows))
        assert not win.preview.sample.path
        win.close()
        assert player.running and player.motion.windows
        player.pause()
        assert not player.motion.windows and player.motion.decoder.process is None
        player.toggle()
        until(lambda: bool(player.motion.windows))
        player.lib.remove([clip])
        player.edited()
        assert player.lib.current == images[0] and not player.motion.windows
        assert Path(clip).exists()
    finally:
        player.pause()
        win.pictures.pool.waitForDone()
        win.hide()
        win.deleteLater()


def test_decode_failure_skips_to_next(player, clip, images):
    Path(clip).write_bytes(b"invalid video")
    spy = QSignalSpy(player.notice)
    player.play()
    until(lambda: player.lib.current == images[0])
    assert player.running and spy and not player.motion.windows


def test_wayland_preview_only(player, clip, monkeypatch):
    monkeypatch.setattr(motion, "supported", lambda: False)
    spy = QSignalSpy(player.notice)
    player.play_only(clip)
    assert not player.running and not player.motion.windows
    assert "X11" in spy[-1][0]

    player.lib.set_count(2)
    player.play(clip)
    assert player.running and player.lib.current != clip and not player.motion.windows
