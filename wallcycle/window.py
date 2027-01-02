import shutil
from pathlib import Path

from PyQt5.QtCore import QStandardPaths, Qt, QTimer, QSize
from PyQt5.QtGui import QKeySequence
from PyQt5.QtWidgets import (QApplication, QButtonGroup, QFileDialog, QHBoxLayout, QLabel,
                             QMainWindow, QMenu, QMessageBox, QShortcut, QSystemTrayIcon,
                             QVBoxLayout, QWidget)

from . import desktop, VERSION
from .updates import Updates, DISABLED
from .gallery import Gallery, Preview
from .images import EXTENSIONS, Pictures
from .motion import MOVIES, animated, supported
from .style import DANGER, MUTED, PURPLE, Stepper, Switch, button, icon


def label(text, style):
    item = QLabel(text)
    item.setObjectName(style)
    return item


def row(spacing=0):
    box = QHBoxLayout()
    box.setContentsMargins(0, 0, 0, 0)
    box.setSpacing(spacing)
    return box


class MainWindow(QMainWindow):
    def __init__(self, player, tray=True):
        super().__init__()
        self.setWindowTitle("映景 · 桌面壁纸轮播")
        self.setMinimumSize(820, 565)
        self.setAcceptDrops(True)
        self.player, self.lib = player, player.lib
        self.pictures = Pictures(self)
        self.pictures.imported.connect(self.imported)
        self.pending_imports = 0
        self.folder = QStandardPaths.writableLocation(QStandardPaths.PicturesLocation)
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(26, 24, 26, 16)
        layout.setSpacing(0)
        self.upper = QWidget()
        top = row(22)
        self.upper.setLayout(top)
        self.preview = Preview(player, self.pictures, self.choose_files)
        top.addWidget(self.preview, 2)
        self.settings = self.settings_panel()
        top.addWidget(self.settings, 1)
        layout.addWidget(self.upper)
        layout.addSpacing(20)
        layout.addLayout(self.library_bar())
        layout.addSpacing(9)
        self.gallery = Gallery(player, self.pictures)
        self.gallery.files.connect(self.add)
        self.gallery.remove_request.connect(self.remove)
        self.gallery.marked_changed.connect(self.update_bar)
        self.gallery.open_preview.connect(self.preview.fullscreen)
        layout.addWidget(self.gallery, 1)
        self.empty = label("拖入图片、视频或文件夹\n支持 MP4、WebM、MOV、MKV、GIF 和常用图片格式", "muted")
        self.empty.setStyleSheet("background: #EFF0F8; border: 2px dashed #DADCEA; border-radius: 15px;")
        self.empty.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.empty, 1)
        self.notice = label("", "notice")
        self.notice.setParent(self)
        self.notice.setTextFormat(Qt.PlainText)
        self.notice_timer = QTimer(self, singleShot=True, interval=3600)
        self.notice_timer.timeout.connect(self.notice.hide)
        self.notice.hide()
        self.updates = Updates(self)
        self.updates.message.connect(self.message)
        self.restart = False
        self.tray = None
        if tray and QSystemTrayIcon.isSystemTrayAvailable():
            self.make_tray()
        player.changed.connect(self.refresh)
        player.notice.connect(self.message)
        for key, action in [("Ctrl+O", self.choose_files), ("Ctrl+Shift+O", self.choose_folder),
                            ("Ctrl+P", self.player.toggle), ("Ctrl+Q", self.quit),
                            ("F11", self.preview.fullscreen), ("Esc", self.cancel_manage)]:
            QShortcut(QKeySequence(key), self, activated=action)
        self.refresh()
        available = QApplication.primaryScreen().availableGeometry()
        self.resize(min(1100, available.width()-60), min(812, available.height()-86))

    def resizeEvent(self, event):
        if hasattr(self, "upper"):
            self.upper.setFixedHeight(max(330, min(round((self.width()-74)*.375),
                                                   self.height()-239, 500)))
        super().resizeEvent(event)

    def settings_panel(self):
        panel = QWidget()
        panel.setObjectName("panel")
        panel.setMinimumWidth(310)
        box = QVBoxLayout(panel)
        box.setContentsMargins(23, 17, 23, 20)
        box.setSpacing(3)

        title = row()
        title.addWidget(label("轮播设置", "heading"))
        title.addStretch()
        self.more = button("", self.options_menu, "more", MUTED, "transparent", 22)
        self.more.setFixedSize(32, 30)
        self.more.setAccessibleName("更多选项")
        self.more.setToolTip("更多选项")
        title.addWidget(self.more)
        box.addLayout(title)

        def setting(name):
            level = row(8)
            level.addWidget(label(name, "setting"))
            level.addStretch()
            box.addStretch()
            box.addLayout(level)
            return level

        count = setting("播放数量")
        self.count = Stepper("播放数量", self.set_count)
        self.count.minimum = 0
        self.count.setFixedWidth(119)
        self.count.setToolTip("增加时按顺序勾选，减少时从最后一张取消勾选")
        count.addWidget(self.count)
        self.all = button("全选", lambda: self.set_count(len(self.lib.paths)), style="unit")
        self.all.setFixedSize(65, 38)
        count.addWidget(self.all)
        duration = setting("切换间隔")
        self.interval = Stepper("切换间隔", self.set_interval)
        self.interval.setFixedWidth(119)
        self.interval.update_value(self.lib.amount)
        duration.addWidget(self.interval)
        self.units = ("秒", "分钟", "小时")
        self.unit = button("", self.unit_menu, style="unit")
        self.unit.setFixedSize(65, 38)
        self.unit.setIcon(icon("down", MUTED, 14))
        self.unit.setIconSize(QSize(14, 14))
        self.unit.setLayoutDirection(Qt.RightToLeft)
        duration.addWidget(self.unit)
        mode = setting("播放顺序")
        segments = QWidget()
        segments.setObjectName("segments")
        segments.setFixedSize(192, 39)
        split = row(2)
        split.setContentsMargins(3, 3, 3, 3)
        segments.setLayout(split)
        self.modes = QButtonGroup(self)
        for idx, title in enumerate([" 顺序", " 随机"]):
            option = button(title, style="segment")
            option.setCheckable(True)
            option.setFixedHeight(33)
            self.modes.addButton(option, idx)
            split.addWidget(option, 1)
        mode.addWidget(segments)
        self.modes.idClicked.connect(self.set_mode)
        login = setting("登录时自动轮播")
        self.login = Switch()
        self.login.setChecked(desktop.startup_enabled())
        self.login.clicked.connect(self.set_login)
        login.addWidget(self.login)
        box.addStretch()
        self.play = button("", self.player.toggle, style="primary")
        self.play.setToolTip("Ctrl+P  开始或暂停轮播")
        self.play.setIconSize(QSize(18, 18))
        box.addWidget(self.play)
        return panel

    def library_bar(self):
        bar = row(12)
        bar.addWidget(label("壁纸库", "heading"))
        self.summary = label("", "muted")
        bar.addWidget(self.summary)
        bar.addStretch()
        self.solo = button(" 仅循环此项", lambda: self.player.play_only(self.player.preview),
                           "loop", PURPLE)
        self.solo.setToolTip("仅勾选当前动态壁纸并开始播放，点击全选可恢复全库轮播")
        self.manage = button(" 管理", self.toggle_manage, "manage", "#565870")
        self.manage.setToolTip("选择多张壁纸，从壁纸库移除")
        self.select_all = button("全选", self.toggle_all)
        self.cancel = button("取消", self.cancel_manage)
        self.delete = button(" 移除", self.remove_marked, "trash", DANGER, "remove")
        self.add_files = button(" 添加壁纸", self.choose_files, "plus", PURPLE, "add")
        self.add_files.setToolTip("选择图片、视频或 GIF (Ctrl+O)")
        self.extra = button("", self.import_menu, "down", PURPLE, "extra", 16)
        self.extra.setToolTip("添加文件夹 (Ctrl+Shift+O)")
        self.extra.setAccessibleName("更多导入选项")
        for item in (self.solo, self.select_all, self.cancel, self.delete, self.manage):
            bar.addWidget(item)
        add = row()
        add.addWidget(self.add_files)
        add.addWidget(self.extra)
        bar.addLayout(add)
        return bar

    def set_count(self, count):
        self.lib.set_count(count)
        self.player.edited()

    def set_interval(self, value):
        self.lib.amount = value
        self.player.schedule()
        self.player.save()
        self.refresh()

    def unit_menu(self):
        menu = QMenu(self)
        for idx, name in enumerate(self.units):
            act = menu.addAction(name)
            act.setCheckable(True)
            act.setChecked(idx == self.lib.unit)
            act.setData(idx)
        choice = menu.exec_(self.unit.mapToGlobal(self.unit.rect().bottomLeft()))
        if choice:
            self.lib.unit = choice.data()
            self.set_interval(self.lib.amount)
        menu.deleteLater()

    def set_mode(self, idx):
        self.lib.shuffle = bool(idx)
        self.player.edited()

    def set_login(self, checked):
        try:
            desktop.set_startup(checked)
        except OSError as exc:
            self.login.setChecked(desktop.startup_enabled())
            self.message(f"无法更改自启动设置，请检查配置目录权限。{exc}")

    def options_menu(self):
        menu = QMenu(self)
        menu.addAction("恢复轮播前的壁纸", self.player.restore).setEnabled(bool(self.lib.original))
        menu.addAction("使用说明", self.help)
        menu.addSeparator()
        auto = menu.addAction("自动更新")
        auto.setCheckable(True)
        auto.setToolTip("启动后及每 24 小时检查正式版。用户版自动安装，系统版需授权。")
        auto.setChecked(not DISABLED.exists())
        auto.triggered.connect(self.updates.enable)
        if self.updates.installed:
            menu.addAction(f"重启应用更新至 v{self.updates.installed}", self.restart_app)
        elif self.updates.ready:
            menu.addAction(f"安装 v{self.updates.ready}（系统授权）", self.updates.install_system)
        else:
            menu.addAction(f"检查更新  ·  v{VERSION}", lambda: self.updates.check(True))
        menu.addSeparator()
        menu.addAction("退出映景", self.quit)
        menu.exec_(self.more.mapToGlobal(self.more.rect().bottomLeft()))
        menu.deleteLater()

    def help(self):
        QMessageBox.information(self, "使用映景", (
            "添加图片、视频或 GIF，勾选壁纸，拖动缩略图可调整顺序。\n\n"
            "动态壁纸需要 X11 和 FFmpeg。视频静音循环，单独勾选一项可一直播放，混排时按间隔切换。暂停会关闭动态桌面并显示底下的系统壁纸。\n\n"
            "播放数量减少时从末尾取消勾选，增加时从前往后补选。已限制数量时，新图片默认不勾选。\n\n"
            "播放时单击已勾选的图片可立即切换桌面。右键可移除单张，管理可批量移除，原文件始终保留。\n\n"
            "轮播时关闭窗口会继续在后台运行。再次打开应用可暂停或退出。启用自动轮播后，下次登录会重新开始。"))

    def update_bar(self):
        managing = self.gallery.managing
        marked = len(self.gallery.marked)
        total = len(self.lib.paths)
        self.summary.setText(f"已选 {marked} 张待移除" if managing else
                             f"已勾选 {len(self.lib.chosen)} / {total} 张")
        for control in (self.manage, self.add_files, self.extra):
            control.setVisible(not managing)
        self.solo.setVisible(not managing and supported() and animated(self.player.preview)
                             and self.lib.chosen != {self.player.preview})
        self.manage.setEnabled(bool(total))
        for control in (self.delete, self.select_all, self.cancel):
            control.setVisible(managing)
        self.select_all.setText("取消全选" if marked == total else "全选")
        self.delete.setEnabled(marked > 0)
        self.delete.setText(f" 移除 ({marked})" if marked else " 移除")

    def toggle_manage(self):
        self.gallery.managing = not self.gallery.managing
        self.gallery.marked.clear()
        self.gallery.viewport().update()
        self.update_bar()

    def cancel_manage(self):
        if self.gallery.managing:
            self.toggle_manage()

    def toggle_all(self):
        if len(self.gallery.marked) == len(self.lib.paths):
            self.gallery.marked.clear()
        else:
            self.gallery.marked = set(self.lib.paths)
        self.gallery.viewport().update()
        self.update_bar()

    def remove_marked(self):
        self.remove(list(self.gallery.marked))

    def remove(self, paths):
        if not paths:
            return
        confirm = QMessageBox(QMessageBox.Question, "从壁纸库移除",
                              f"确定移除这 {len(paths)} 张壁纸吗？\n电脑上的原文件会保留。",
                              parent=self)
        accept = confirm.addButton("移除", QMessageBox.DestructiveRole)
        cancel = confirm.addButton("取消", QMessageBox.RejectRole)
        confirm.setDefaultButton(cancel)
        confirm.exec_()
        if confirm.clickedButton() != accept:
            return
        self.cancel_manage()
        self.lib.remove(paths)
        self.gallery.gallery_model.reset()
        self.player.edited()
        self.message(f"已从壁纸库移除 {len(paths)} 张，原文件已保留")

    def import_menu(self):
        menu = QMenu(self)
        menu.addAction("添加动态壁纸", lambda: self.choose_files(True))
        menu.addAction("添加文件夹", self.choose_folder)
        if Path("/usr/share/backgrounds").is_dir():
            menu.addAction("添加 Ubuntu 系统壁纸", lambda: self.add(["/usr/share/backgrounds"]))
        menu.exec_(self.extra.mapToGlobal(self.extra.rect().bottomLeft()))
        menu.deleteLater()

    def choose_files(self, movies_only=False):
        def patterns(types):
            return " ".join(f"*{ext} *{ext.upper()}" for ext in sorted(types))

        movies = f"动态壁纸 ({patterns(MOVIES)})"
        filters = (f"全部壁纸 ({patterns(EXTENSIONS)});;{movies};;"
                   f"静态图片 ({patterns(EXTENSIONS - MOVIES)})")
        paths, _ = QFileDialog.getOpenFileNames(self, "选择壁纸", self.folder,
                                                movies if movies_only else filters)
        if paths:
            self.folder = str(Path(paths[0]).parent)
            self.add(paths)

    def choose_folder(self):
        path = QFileDialog.getExistingDirectory(self, "添加文件夹中的壁纸", self.folder)
        if path:
            self.folder = path
            self.add([path])

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        self.add([url.toLocalFile() for url in event.mimeData().urls() if url.isLocalFile()])
        event.acceptProposedAction()

    def add(self, paths):
        if paths:
            self.cancel_manage()
            self.pending_imports += 1
            self.message("正在检查壁纸…")
            self.pictures.add(paths, self.lib.paths)

    def imported(self, result):
        self.pending_imports -= 1
        paths, bad, duplicates = result
        new = self.lib.add(paths)
        duplicates += len(paths)-len(new)
        hints = []
        if new:
            self.gallery.gallery_model.reset()
            if not self.player.running:
                self.player.preview = new[0]
            self.player.edited()
            videos = sum(animated(path) for path in new)
            if videos and not supported():
                hints.append("动态桌面需登录 Ubuntu on Xorg，当前可预览")
            elif videos:
                hints.append(f"已添加 {len(new)} 张，含 {videos} 张动态壁纸")
            else:
                hints.append(f"已添加 {len(new)} 张")
            if new[0] not in self.lib.chosen:
                hints.append("勾选新壁纸即可加入轮播")
            if self.gallery.isVisible():
                QTimer.singleShot(0, self.gallery.scrollToBottom)
        if bad:
            hints.append(f"{bad} 个文件无法读取或格式不支持")
            if not shutil.which("ffmpeg"):
                hints.append("视频和 GIF 需要安装 ffmpeg")
        if duplicates:
            hints.append(f"跳过 {duplicates} 张重复壁纸")
        self.message("，".join(hints) or "未找到支持的壁纸，请检查文件格式")

    def refresh(self):
        active = self.player.running
        total = len(self.lib.paths)
        self.count.maximum = total
        if not self.count.edit.hasFocus() or self.count.value != len(self.lib.chosen):
            self.count.update_value(len(self.lib.chosen))
        self.count.setEnabled(bool(total))
        self.all.setEnabled(total > len(self.lib.chosen))
        self.unit.setText(self.units[self.lib.unit] + " ")
        for idx, glyph in enumerate(["loop", "shuffle"]):
            b = self.modes.button(idx)
            checked = idx == int(self.lib.shuffle)
            b.setChecked(checked)
            b.setIcon(icon(glyph, PURPLE if checked else MUTED, 17))
            b.setIconSize(QSize(17, 17))
        self.play.setEnabled(bool(self.lib.chosen))
        action = "继续轮播" if self.player.paused else "开始轮播"
        if (not active and supported() and animated(self.player.preview)
                and self.player.preview in self.lib.chosen):
            action = "播放动态壁纸"
        if active:
            action = "暂停轮播"
        self.play.setText("  " + action)
        self.play.setIcon(icon("pause" if active else "play", "white", 18))
        self.gallery.setVisible(bool(total))
        self.empty.setVisible(not total)
        self.preview.refresh()
        self.update_bar()
        self.gallery.viewport().update()
        if self.tray:
            self.tray.setToolTip("映景 · " + ("正在轮播" if active else "已暂停"))
            self.tray_toggle.setText(action)
            self.tray_toggle.setEnabled(bool(self.lib.chosen))
            self.tray_next.setEnabled(active)

    def message(self, text):
        if not self.isVisible() and self.tray:
            self.tray.showMessage("映景", text, QSystemTrayIcon.Information, 4500)
            return
        self.notice.setText(text)
        self.notice.adjustSize()
        self.notice.move((self.width()-self.notice.width())//2, self.height()-self.notice.height()-34)
        self.notice.show()
        self.notice.raise_()
        self.notice_timer.start()

    def make_tray(self):
        self.tray = QSystemTrayIcon(self.windowIcon(), self)
        menu = QMenu(self)
        menu.addAction("打开映景", self.present)
        menu.addSeparator()
        self.tray_toggle = menu.addAction("开始轮播", self.player.toggle)
        self.tray_next = menu.addAction("下一张", lambda: self.player.step())
        menu.addSeparator()
        menu.addAction("检查更新", lambda: self.updates.check(True))
        menu.addAction("退出映景", self.quit)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(lambda reason: self.present() if reason in
                                    (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick) else None)
        self.tray.show()

    def present(self):
        if self.isMinimized():
            self.showNormal()
        else:
            self.show()
        self.raise_()
        self.activateWindow()

    def restart_app(self):
        self.resume = self.player.running
        self.restart = True
        self.quit()

    def quit(self):
        if self.updates.installer.state() != self.updates.installer.NotRunning:
            self.message("系统正在安装更新，请在完成后退出。")
            return
        self.player.pause()
        if self.tray:
            self.tray.hide()
        QApplication.quit()

    def closeEvent(self, event):
        if (self.player.running or self.pending_imports
                or self.updates.installer.state() != self.updates.installer.NotRunning):
            event.ignore()
            self.hide()
            self.pictures.clear()
        else:
            event.accept()
            self.quit()
