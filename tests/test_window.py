from pathlib import Path
import time

import pytest
from PyQt5.QtCore import QPoint, Qt, QTimer
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QMessageBox

from wallcycle import desktop
from wallcycle.gallery import check_rect, inside
from wallcycle.library import Library
from wallcycle.player import Player
from wallcycle.window import MainWindow


def wait_for(condition):
    end = time.monotonic() + 3
    while not condition() and time.monotonic() < end:
        QTest.qWait(20)
    assert condition()


@pytest.fixture
def window(tmp_path, app, images):
    desktop.set_startup(False)
    player = Player(Library(), desktop.Desktop(), tmp_path / "library.json")
    win = MainWindow(player, tray=False)
    win.resize(1100, 812)
    win.show()
    win.add([str(Path(images[0]).parent)])
    wait_for(lambda: len(win.lib.paths) == 8 and not win.pictures.pending)
    QTest.qWait(80)
    yield win
    win.player.pause()
    win.pictures.pool.waitForDone()
    win.hide()
    win.deleteLater()
    app.processEvents()


def click(widget, pos=QPoint()):
    QTest.mouseClick(widget, Qt.LeftButton, pos=pos)
    QApplication.processEvents()


def test_click_select_browse_settings(window, images):
    w = window
    assert w.lib.paths == images
    view = w.gallery
    assert view.verticalScrollBar().maximum() == 0
    idx = view.model().index(4)
    cell = view.visualRect(idx)
    assert cell.height() > 120
    click(view.viewport(), cell.center())
    assert w.player.preview == images[4]
    click(view.viewport(), check_rect(inside(cell)).center())
    assert images[4] not in w.lib.chosen and w.count.value == 7
    click(w.count.less)
    assert len(w.lib.chosen) == 6
    click(w.all)
    assert w.lib.playlist == images
    w.count.edit.setFocus()
    w.count.edit.selectAll()
    QTest.keyClicks(w.count.edit, "3")
    QTest.keyClick(w.count.edit, Qt.Key_Return)
    assert w.lib.playlist == images[:3]
    click(w.interval.more)
    click(w.modes.button(1))
    assert w.lib.shuffle and w.lib.seconds == 31
    click(w.login)
    assert desktop.startup_enabled() and "--autoplay" in desktop.STARTUP.read_text()
    click(w.login)
    assert not desktop.startup_enabled()
    click(w.play)
    assert w.player.running and w.lib.current == images[0]
    w.close()
    assert w.player.running and not w.isVisible()
    w.present()
    click(w.play)
    assert not w.player.running
    assert Library.load(w.player.config) == w.lib


def test_manage_cancel_and_remove(window, images):
    w = window
    click(w.play)
    click(w.manage)
    for row in (0, 2):
        rect = w.gallery.visualRect(w.gallery.model().index(row))
        click(w.gallery.viewport(), rect.center())
    assert w.gallery.marked == {images[0], images[2]}

    def answer(role):
        dialog = QApplication.activeModalWidget()
        for item in dialog.buttons():
            if dialog.buttonRole(item) == role:
                item.click()
                return

    QTimer.singleShot(5, lambda: answer(QMessageBox.RejectRole))
    click(w.delete)
    assert w.lib.paths == images
    QTimer.singleShot(5, lambda: answer(QMessageBox.DestructiveRole))
    click(w.delete)
    assert len(w.lib.paths) == 6 and w.lib.current == images[1]
    assert all(Path(p).is_file() for p in images)
    click(w.manage)
    click(w.select_all)
    QTimer.singleShot(5, lambda: answer(QMessageBox.DestructiveRole))
    click(w.delete)
    assert not w.lib.paths and not w.player.running and not w.play.isEnabled()
    assert w.empty.isVisible()
    assert all(Path(p).is_file() for p in images)


def test_resize_and_move(window, images):
    w = window
    w.resize(820, 565)
    QTest.qWait(80)
    assert w.gallery.verticalScrollBar().maximum() > 0
    assert w.gallery.visualRect(w.gallery.model().index(3)).y() == 0
    w.gallery.setFocus()
    w.gallery.setCurrentIndex(w.gallery.model().index(1))
    QTest.keyClick(w.gallery, Qt.Key_Left, Qt.ControlModifier)
    assert w.lib.playlist[:2] == [images[1], images[0]]
    w.resize(1100, 812)
    QTest.qWait(80)
    assert w.gallery.verticalScrollBar().maximum() == 0


def test_system_change_pauses_hidden_player(window, images):
    w = window
    click(w.play)
    w.close()
    external = desktop.Desktop()
    external.show(images[4])
    wait_for(lambda: not w.player.running)
    w.present()
    assert w.preview.status_text() == "已暂停"
    assert w.play.text().strip() == "继续轮播"
    assert not w.player.timer.isActive()
    assert external.snapshot()["picture-uri"] == Path(images[4]).as_uri()
    click(w.play)
    assert w.player.running
    click(w.play)
    assert w.preview.status_text() == "已暂停"
