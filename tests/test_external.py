from pathlib import Path

import pytest
from gi.repository import Gio
from PyQt5.QtTest import QTest

from wallcycle.desktop import Desktop
from wallcycle.library import Library
from wallcycle.player import Player


@pytest.mark.parametrize("key", ["picture-uri", "picture-uri-dark", "picture-options"])
def test_external_change_wins_even_before_timeout(app, images, tmp_path, key):
    desktop = Desktop()
    if key not in desktop.keys:
        pytest.skip("Key unavailable in this version of GNOME")
    lib = Library()
    lib.add(images)
    player = Player(lib, desktop, tmp_path / "config.json")
    player.play()
    player.step()
    QTest.qWait(30)
    assert player.running
    external = Gio.Settings.new(Desktop.SCHEMA)
    value = "centered" if key == "picture-options" else Path(images[5]).as_uri()
    # Simulate the timer being dispatched before the change notification.
    with desktop.settings.handler_block(desktop.handler):
        assert external.set_string(key, value)
    assert player.running
    player.deadline = 0
    player._timeout()
    assert not player.running
    assert not player.timer.isActive()
    assert desktop.snapshot()[key] == value
    player.toggle()
    assert player.running
    player.restore()
    assert desktop.snapshot()[key] == value
