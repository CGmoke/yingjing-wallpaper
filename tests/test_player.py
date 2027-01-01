from pathlib import Path

import pytest
from PyQt5.QtTest import QTest, QSignalSpy

from wallcycle.desktop import Desktop
from wallcycle.library import Library
from wallcycle.player import Player


@pytest.fixture
def player(app, images, tmp_path):
    lib = Library()
    lib.add(images)
    obj = Player(lib, Desktop(), tmp_path / "config.json")
    yield obj
    obj.pause()


def test_both_wallpapers_and_restore(player, images):
    old = player.desktop.snapshot()
    player.play(images[7])
    assert player.running
    assert player.lib.original == old
    for key in ("picture-uri", "picture-uri-dark"):
        if key in player.desktop.keys:
            assert player.desktop.snapshot()[key] == Path(images[7]).as_uri()
    player.step()
    assert player.lib.current == images[0]
    player.restore()
    assert not player.running
    assert not player.lib.original
    assert player.desktop.snapshot() == old


def test_edit_while_playing(player, images):
    player.play(images[6])
    player.lib.set_count(3)
    player.edited()
    assert player.lib.current == images[0]
    player.lib.remove([images[0]])
    player.edited()
    assert player.lib.current == images[1]
    player.lib.chosen.clear()
    player.edited()
    assert not player.running


def test_skip_broken_and_missing(player, images):
    Path(images[0]).unlink()
    Path(images[1]).write_bytes(b"not an image")
    player.play()
    assert player.lib.current == images[2]
    player.lib.set_count(2)
    spy = QSignalSpy(player.notice)
    player.edited()
    assert not player.running and len(spy) == 1


def test_reschedule_pause_and_timeout(player, images):
    player.lib.amount = 999
    player.lib.unit = 2
    player.play()
    assert player.timer.isActive()
    assert player.remaining > 3_000_000
    player.lib.amount = 1
    player.lib.unit = 0
    player.schedule()
    QTest.qWait(1130)
    assert player.lib.current == images[1]
    player.pause()
    assert not player.timer.isActive()
    player.step()
    assert player.preview == images[2]
    assert player.lib.current == images[1]
