#!/usr/bin/python3
"""Ubuntu GNOME wallpaper player."""

import argparse
import os
import sys

from PyQt5.QtCore import QObject, QTimer, Qt, pyqtSlot
from PyQt5.QtDBus import QDBusConnection, QDBusMessage
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import QApplication, QMessageBox

from wallcycle.desktop import APP_ID, CONFIG, ICON, Desktop
from wallcycle.library import Library
from wallcycle.player import Player
from wallcycle.style import STYLE
from wallcycle.window import MainWindow


class Commands(QObject):
    @pyqtSlot(str)
    def command(self, name):
        if name == "open":
            self.window.present()
        elif name == "quit":
            self.window.quit()
        elif name == "autoplay":
            if not self.window.player.running:
                self.window.player.play()
            if not self.window.player.running:
                self.window.present()


def main():
    parser = argparse.ArgumentParser(description="映景 · 桌面壁纸轮播")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--autoplay", action="store_true", help="在后台开始轮播")
    group.add_argument("--quit", action="store_true", help="退出当前映景实例")
    args = parser.parse_args()
    command = "autoplay" if args.autoplay else "quit" if args.quit else "open"
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication(["yingjing"])
    app.setApplicationDisplayName("映景")
    app.setDesktopFileName(APP_ID)
    app.setWindowIcon(QIcon(str(ICON)))
    app.setStyleSheet(STYLE)
    app.setQuitOnLastWindowClosed(False)
    bus = QDBusConnection.sessionBus()
    if not bus.isConnected():
        QMessageBox.critical(None, "映景", "无法连接桌面会话，请在 Ubuntu 桌面中运行。")
        return 1
    if not bus.registerService(APP_ID):
        call = QDBusMessage.createMethodCall(APP_ID, "/Player", "", "command")
        call.setArguments([command])
        reply = bus.call(call)
        if reply.type() == QDBusMessage.ErrorMessage:
            print(reply.errorMessage(), file=sys.stderr)
            return 1
        return 0
    if args.quit:
        return 0
    try:
        desktop = Desktop()
        library = Library.load(CONFIG)
    except (RuntimeError, ValueError, TypeError, OSError) as exc:
        QMessageBox.critical(None, "映景", f"启动失败，配置文件已保留。\n{CONFIG}\n{exc}")
        return 1
    commands = Commands()
    commands.window = MainWindow(Player(library, desktop, CONFIG))
    bus.registerObject("/Player", commands, QDBusConnection.ExportAllSlots)
    QTimer.singleShot(0, lambda: commands.command(command))
    result = app.exec_()
    if commands.window.restart:
        bus.unregisterService(APP_ID)
        os.execv(sys.executable, [sys.executable, os.path.realpath(__file__),
                                  *(["--autoplay"] if commands.window.resume else [])])
    return result


if __name__ == "__main__":
    sys.exit(main())
