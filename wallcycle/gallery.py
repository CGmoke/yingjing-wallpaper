"""Wallpaper preview, thumbnail grid, keyboard and drag interactions."""

from pathlib import Path

from PyQt5.QtCore import (QAbstractListModel, QMimeData, QModelIndex, QPoint,
                          QRect, QSize, Qt, QTimer, pyqtSignal)
from PyQt5.QtGui import QColor, QDrag, QLinearGradient, QPainter, QPen
from PyQt5.QtWidgets import (QApplication, QDialog, QLabel, QListView, QMenu, QStyle,
                             QStyledItemDelegate)

from .motion import Decoder, animated
from .style import DANGER, MUTED, PURPLE, button, cover, font, icon


def clock_text(seconds):
    minutes, seconds = divmod(seconds, 60)
    if minutes >= 60:
        return f"{minutes // 60}:{minutes % 60:02d}:{seconds:02d}"
    return f"{minutes:02d}:{seconds:02d}"


class FullImage(QDialog):
    def __init__(self, parent, pixmap, title):
        super().__init__(parent, Qt.Window | Qt.FramelessWindowHint)
        self.setWindowTitle(title)
        self.setStyleSheet("background: #111221; color: white;")
        self.pixmap = pixmap
        self.setCursor(Qt.PointingHandCursor)
        self.exit = button("", self.reject, "close", "#FFFFFF", "glass")
        self.exit.setParent(self)
        self.exit.setToolTip("退出全屏 (Esc)")
        self.exit.setFixedSize(36, 36)

    def resizeEvent(self, event):
        self.exit.move(self.width()-60, 24)

    def mousePressEvent(self, event):
        self.reject()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        size = self.pixmap.size().scaled(self.size(), Qt.KeepAspectRatio)
        dest = QRect(QPoint(0, 0), size)
        dest.moveCenter(self.rect().center())
        p.drawPixmap(dest, self.pixmap)


class Preview(QLabel):
    def __init__(self, player, pictures, add):
        super().__init__()
        self.player, self.pictures = player, pictures
        self.setMinimumSize(340, 295)
        self.expand = self.tool("expand", "全屏预览", self.fullscreen)
        self.back = self.tool("left", "上一张", lambda: player.step(-1))
        self.next = self.tool("right", "下一张", lambda: player.step(1))
        self.add = button(" 添加壁纸", add, "plus", "white", "primary")
        self.add.setParent(self)
        self.add.setFixedSize(144, 46)
        self.sample = Decoder(self)
        self.sample.frame.connect(self.update)
        self.sample.failed.connect(self.preview_failed)
        player.motion.decoder.frame.connect(self.live_frame)
        self.try_video = self.tool("play", "静音预览", self.toggle_preview)
        self.try_video.setCheckable(True)
        self.try_video.hide()
        self.tick = QTimer(self, interval=500)
        self.tick.timeout.connect(self.update)
        pictures.ready.connect(lambda path: self.update() if path == player.preview else None)

    def showEvent(self, event):
        self.tick.start()
        super().showEvent(event)

    def hideEvent(self, event):
        self.tick.stop()
        self.stop_preview()
        super().hideEvent(event)

    def tool(self, name, hint, action):
        b = button("", action, name, "#FFFFFF", "glass", 18)
        b.setFixedSize(36, 36)
        b.setParent(self)
        b.setAccessibleName(hint)
        b.setToolTip(hint)
        return b

    def resizeEvent(self, event):
        w, h = self.width(), self.height()
        self.expand.move(w-54, 17)
        self.try_video.move(w-101, 17)
        self.back.move(w-164, h-61)
        self.next.move(w-55, h-61)
        self.add.move((w-self.add.width())//2, h//2+40)

    def live_frame(self):
        if self.isVisible() and self.player.motion.decoder.path == self.player.preview:
            self.update()

    def stop_preview(self):
        self.sample.stop()
        self.try_video.setChecked(False)
        self.try_video.setIcon(icon("play", "white", 18))
        self.try_video.setToolTip("静音预览")

    def preview_failed(self):
        self.stop_preview()
        self.player.notice.emit("无法预览动态壁纸，请检查文件和 FFmpeg。")

    def toggle_preview(self):
        if self.sample.path:
            self.stop_preview()
        else:
            self.sample.start(self.player.preview, 960, 600)
            self.try_video.setIcon(icon("pause", "white", 18))
            self.try_video.setToolTip("停止预览")
        self.update()

    def image(self):
        path = self.player.preview
        for decoder in (self.player.motion.decoder, self.sample):
            if decoder.path == path and not decoder.pixmap.isNull():
                return decoder.pixmap, (decoder.pixmap.width(), decoder.pixmap.height())
        return self.pictures.get(path, True)

    def refresh(self):
        empty = not self.player.lib.paths
        self.add.setVisible(empty)
        self.expand.setVisible(not empty)
        path = self.player.preview
        can_preview = animated(path) and path != self.player.motion.decoder.path
        if self.sample.path and (self.sample.path != path or not can_preview):
            self.stop_preview()
        self.try_video.setVisible(can_preview)
        for btn in (self.back, self.next):
            btn.setVisible(not empty)
            btn.setEnabled(len(self._paths()) > 1)
        self.update()

    def _paths(self):
        lib = self.player.lib
        return lib.playlist if self.player.preview in lib.chosen else lib.paths

    def fullscreen(self):
        path = self.player.preview
        result = self.image()
        if result and not result[0].isNull():
            viewer = FullImage(self, result[0], Path(self.player.preview).name)
            if animated(path):
                stream = self.player.motion.decoder
                if stream.path != path:
                    stream = self.sample
                if not stream.path:
                    self.toggle_preview()

                def render():
                    if stream.path == path:
                        viewer.pixmap = stream.pixmap
                        viewer.update()

                stream.frame.connect(render)
            viewer.showFullScreen()
            viewer.exec_()
            if animated(path):
                stream.frame.disconnect(render)
                if stream is self.sample:
                    self.stop_preview()
            viewer.deleteLater()

    def mouseDoubleClickEvent(self, event):
        self.fullscreen()

    def status_text(self):
        if self.sample.path:
            return "动态预览"
        if self.player.paused:
            return "已暂停"
        if self.player.running and self.player.lib.current == self.player.preview:
            if self.player.motion.decoder.path:
                if len(self.player.lib.chosen) == 1:
                    return "动态循环"
                return "动态轮播   " + clock_text(self.player.remaining)
            return "轮播中   " + clock_text(self.player.remaining)
        return "预览"

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        w, h = self.width(), self.height()
        if not self.player.preview:
            gradient = QLinearGradient(0, 0, w, h)
            gradient.setColorAt(0, QColor("#E6E6FF"))
            gradient.setColorAt(1, QColor("#F3EFFF"))
            p.setBrush(gradient)
            p.drawRoundedRect(self.rect(), 18, 18)
            icon("picture", PURPLE, 40).paint(p, (w-40)//2, h//2-91, 40, 40)
            p.setFont(font(20, True))
            p.setPen(QColor("#333358"))
            p.drawText(0, h//2-47, w, 40, Qt.AlignCenter, "添加你的第一组壁纸")
            p.setFont(font(14))
            p.setPen(QColor("#666682"))
            p.drawText(0, h//2-4, w, 28, Qt.AlignCenter, "也可以把图片、视频或文件夹拖到这里")
            return

        path = self.player.preview
        result = self.image()
        p.setBrush(QColor("#34364D"))
        p.drawRoundedRect(self.rect(), 18, 18)
        if result and not result[0].isNull():
            cover(p, self.rect(), result[0], 18)
        else:
            p.setPen(Qt.white)
            p.setFont(font(15))
            p.drawText(self.rect(), Qt.AlignCenter, "壁纸不可用，请检查原文件" if result else "正在加载…")
        p.setPen(Qt.NoPen)
        fade = QLinearGradient(0, h-140, 0, h)
        fade.setColorAt(0, QColor(10, 13, 35, 0))
        fade.setColorAt(1, QColor(9, 11, 29, 188))
        p.setBrush(fade)
        p.drawRoundedRect(self.rect(), 18, 18)

        active = self.player.running and self.player.lib.current == path
        status = self.status_text()
        p.setFont(font(13, True))
        label_w = p.fontMetrics().horizontalAdvance(status) + 40
        p.setBrush(QColor(15, 18, 37, 154))
        p.drawRoundedRect(18, 18, label_w, 32, 16, 16)
        p.setBrush(QColor("#64EDB7" if active else "#E5E5FF"))
        p.drawEllipse(31, 30, 8, 8)
        p.setPen(Qt.white)
        p.drawText(46, 17, label_w-28, 32, Qt.AlignVCenter, status)
        p.setFont(font(21, True))
        name = p.fontMetrics().elidedText(Path(path).name, Qt.ElideMiddle, w-215)
        p.drawText(23, h-78, w-215, 35, Qt.AlignVCenter, name)
        p.setFont(font(13))
        p.setPen(QColor("#E9EBF5"))
        dimensions = " × ".join(map(str, result[1])) if result and result[1][0] else ""
        if animated(path):
            dimensions = Path(path).suffix[1:].upper() + "   ·   静音循环"
        if path not in self.player.lib.chosen:
            dimensions += "   未选入轮播"
        p.drawText(24, h-44, w-206, 26, Qt.AlignVCenter, dimensions)
        paths = self._paths()
        if path in paths:
            p.setFont(font(14, True))
            p.setPen(Qt.white)
            page = f"{paths.index(path)+1} / {len(paths)}"
            if p.fontMetrics().horizontalAdvance(page) > 68:
                p.setFont(font(11, True))
            p.drawText(w-128, h-61, 73, 36, Qt.AlignCenter, page)


class GalleryModel(QAbstractListModel):
    def __init__(self, library):
        super().__init__()
        self.library = library

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.library.paths)

    def data(self, index, role):
        if not index.isValid() or not 0 <= index.row() < len(self.library.paths):
            return None
        path = self.library.paths[index.row()]
        if role in (Qt.DisplayRole, Qt.UserRole):
            return path
        if role == Qt.AccessibleTextRole:
            return Path(path).name + ("，已勾选" if path in self.library.chosen else "，未勾选")
        if role == Qt.ToolTipRole:
            return f"{path}\n单击预览，勾选加入轮播，拖动调整顺序"

    def reset(self):
        self.beginResetModel()
        self.endResetModel()


def inside(rect):
    return rect.adjusted(7, 7, -7, -7)


def check_rect(rect):
    return QRect(rect.right()-29, rect.top()+9, 21, 21)


class Tile(QStyledItemDelegate):
    def __init__(self, gallery):
        super().__init__(gallery)
        self.view = gallery

    def sizeHint(self, option, index):
        return self.view.gridSize()

    def paint(self, p, option, index):
        view = self.view
        path = index.data()
        if not path:
            return
        player = view.player
        rect = inside(option.rect)
        checked = path in (view.marked if view.managing else player.lib.chosen)
        accent = DANGER if view.managing else PURPLE
        current = path == player.preview and not view.managing
        hovered = option.state & QStyle.State_MouseOver
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#DFE1EE"))
        p.drawRoundedRect(rect, 11, 11)
        result = view.pictures.get(path)
        if result and not result[0].isNull():
            if not checked and not view.managing and not hovered:
                p.setOpacity(.56)
            cover(p, rect, result[0], 11)
            p.setOpacity(1)
        elif result:
            p.setPen(QColor(MUTED))
            p.setFont(font(13))
            p.drawText(rect, Qt.AlignCenter, "壁纸不可用")
        if hovered or current or (view.managing and checked) or option.state & QStyle.State_HasFocus:
            p.setBrush(Qt.NoBrush)
            color = accent if current or (view.managing and checked) else "#B6AFEA"
            p.setPen(QPen(QColor(color), 2.5 if current else 2))
            p.drawRoundedRect(rect.adjusted(-3, -3, 3, 3), 14, 14)
        if animated(path):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(23, 21, 49, 180))
            badge = QRect(rect.x()+9, rect.y()+9, 62, 24)
            p.drawRoundedRect(badge, 8, 8)
            icon("play", "white", 12).paint(p, badge.x()+6, badge.y()+6, 12, 12)
            p.setPen(Qt.white)
            p.setFont(font(12, True))
            p.drawText(badge.adjusted(14, 0, 0, 0), Qt.AlignCenter, "动态")
        tick = check_rect(rect)
        p.setPen(QPen(QColor(255, 255, 255, 230), 1.5))
        p.setBrush(QColor(accent) if checked else QColor(0, 0, 22, 90))
        p.drawRoundedRect(tick, 6, 6)
        if checked:
            icon("check", "#FFFFFF", 16).paint(p, tick.adjusted(2, 2, -2, -2))
        playing = player.running and path == player.lib.current and not view.managing
        if playing or hovered:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(PURPLE) if playing else QColor(15, 18, 38, 155))
            p.setFont(font(12, True))
            title = Path(path).name
            title = p.fontMetrics().elidedText(title, Qt.ElideMiddle, rect.width()-61)
            width = (34 if playing else 0) + (p.fontMetrics().horizontalAdvance(title) + 16 if hovered else 0)
            box = QRect(rect.x()+9, rect.bottom()-34, width, 26)
            p.drawRoundedRect(box, 8, 8)
            if playing:
                icon("sound", "#FFFFFF", 17).paint(p, box.x()+8, box.y()+4, 18, 18)
            if hovered:
                p.setPen(Qt.white)
                p.drawText(box.adjusted(30 if playing else 0, 0, 0, 0), Qt.AlignCenter, title)
        p.restore()


class Gallery(QListView):
    marked_changed = pyqtSignal()
    remove_request = pyqtSignal(list)
    files = pyqtSignal(list)
    open_preview = pyqtSignal()

    def __init__(self, player, pictures):
        super().__init__()
        self.player = player
        self.pictures = pictures
        self.managing = False
        self.marked = set()
        self.pressed_at = None
        self.drag_row = -1
        self.target = -1
        self.gallery_model = GalleryModel(player.lib)
        self.setModel(self.gallery_model)
        self.setItemDelegate(Tile(self))
        self.setViewMode(QListView.IconMode)
        self.setResizeMode(QListView.Adjust)
        self.setMovement(QListView.Static)
        self.setSelectionMode(QListView.SingleSelection)
        self.setUniformItemSizes(True)
        self.setVerticalScrollMode(QListView.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setMouseTracking(True)
        self.setAcceptDrops(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName("壁纸库")
        self.setMinimumHeight(112)
        self.gallery_model.modelReset.connect(self.update_grid)
        self.pictures.ready.connect(lambda _: self.viewport().update())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_grid()

    def update_grid(self):
        # Choose columns from the outer width. Basing them on the viewport
        # makes QListView oscillate when the last row just fits.
        cols = max(4, round(self.width() / 253))
        tile = max(96, (self.width() - 1) // cols)
        rows = (self.model().rowCount() + cols - 1) // cols
        fits = rows * (int((tile-14)*9/16)+14) <= self.height()
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff if fits else Qt.ScrollBarAlwaysOn)
        if not fits:
            tile = max(96, (self.width() - 9) // cols)
        if self.gridSize().width() != tile:
            self.setGridSize(QSize(tile, int((tile-14)*9/16)+14))

    def mousePressEvent(self, event):
        self.pressed_at = None
        if event.button() == Qt.LeftButton:
            index = self.indexAt(event.pos())
            if index.isValid():
                self.setCurrentIndex(index)
                self.pressed_at = event.pos()
                self.drag_row = index.row()
                return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        start, self.pressed_at = self.pressed_at, None
        idx = self.indexAt(event.pos())
        if start is not None and event.button() == Qt.LeftButton and idx.isValid() and idx.row() == self.drag_row:
            check = check_rect(inside(self.visualRect(idx))).adjusted(-6, -6, 6, 6)
            if self.managing or check.contains(event.pos()):
                self.toggle(idx.data())
            else:
                self.player.browse(idx.data())
            return
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        idx = self.indexAt(event.pos())
        if idx.isValid() and not self.managing and idx.data() == self.player.preview:
            self.open_preview.emit()

    def toggle(self, path):
        selection = self.marked if self.managing else self.player.lib.chosen
        selection.symmetric_difference_update({path})
        if self.managing:
            self.marked_changed.emit()
            self.viewport().update()
        else:
            self.player.edited()

    def mouseMoveEvent(self, event):
        if (not self.managing and self.pressed_at is not None and event.buttons() & Qt.LeftButton
                and (event.pos() - self.pressed_at).manhattanLength() > QApplication.startDragDistance()):
            self.pressed_at = None
            drag = QDrag(self)
            data = QMimeData()
            data.setData("application/x-yingjing-tile", str(self.drag_row).encode())
            drag.setMimeData(data)
            pixmap = self.viewport().grab(inside(self.visualRect(self.model().index(self.drag_row))))
            drag.setPixmap(pixmap.scaledToWidth(156, Qt.SmoothTransformation))
            drag.setHotSpot(QPoint(78, 45))
            drag.exec_(Qt.MoveAction)
            self.target = -1
            self.viewport().update()
        else:
            super().mouseMoveEvent(event)

    def dragEnterEvent(self, event):
        if event.source() is self or event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dragMoveEvent(self, event):
        if event.source() is self:
            idx = self.indexAt(event.pos())
            self.target = idx.row() if idx.isValid() else self.model().rowCount() - 1
            self.viewport().update()
            if event.pos().y() < 22 or event.pos().y() > self.viewport().height()-22:
                bar = self.verticalScrollBar()
                bar.setValue(bar.value() + (-16 if event.pos().y() < 22 else 16))
        event.acceptProposedAction()

    def dragLeaveEvent(self, event):
        self.target = -1
        self.viewport().update()
        event.accept()

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.target >= 0:
            rect = self.visualRect(self.model().index(self.target)).adjusted(3, 4, -3, -4)
            p = QPainter(self.viewport())
            p.setPen(QPen(QColor(PURPLE), 4, Qt.SolidLine, Qt.RoundCap))
            x = rect.right() if self.target > self.drag_row else rect.left()
            p.drawLine(x, rect.y(), x, rect.bottom())

    def dropEvent(self, event):
        if event.source() is self:
            if self.target >= 0:
                self.move_tile(self.drag_row, self.target)
            self.target = -1
        elif event.mimeData().hasUrls():
            self.files.emit([u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()])
        event.acceptProposedAction()

    def move_tile(self, source, target):
        if 0 <= target < len(self.player.lib.paths) and source != target:
            self.player.lib.move(source, target)
            self.gallery_model.reset()
            self.setCurrentIndex(self.model().index(target))
            self.player.edited()

    def keyPressEvent(self, event):
        idx = self.currentIndex()
        if idx.isValid():
            if event.key() == Qt.Key_Space:
                self.toggle(idx.data())
                return
            if event.key() in (Qt.Key_Enter, Qt.Key_Return):
                self.toggle(idx.data()) if self.managing else self.player.browse(idx.data())
                return
            if event.key() == Qt.Key_Delete:
                paths = list(self.marked) if self.managing else [idx.data()]
                self.remove_request.emit(paths)
                return
            if event.modifiers() & Qt.ControlModifier and event.key() in (Qt.Key_Left, Qt.Key_Right):
                self.move_tile(idx.row(), idx.row() + (-1 if event.key() == Qt.Key_Left else 1))
                return
        super().keyPressEvent(event)

    def contextMenuEvent(self, event):
        idx = self.indexAt(event.pos())
        if not idx.isValid() or self.managing:
            return
        row, path = idx.row(), idx.data()
        menu = QMenu(self)
        if animated(path):
            menu.addAction("仅循环播放此动态壁纸", lambda: self.player.play_only(path))
            menu.addSeparator()
        included = path in self.player.lib.chosen
        menu.addAction("取消勾选" if included else "加入轮播", lambda: self.toggle(path))
        menu.addAction("移到最前", lambda: self.move_tile(row, 0)).setEnabled(row > 0)
        menu.addAction("移到最后", lambda: self.move_tile(row, len(self.player.lib.paths)-1)).setEnabled(
            row < len(self.player.lib.paths)-1)
        menu.addSeparator()
        menu.addAction("从壁纸库移除", lambda: self.remove_request.emit([path]))
        menu.exec_(event.globalPos())
        menu.deleteLater()
