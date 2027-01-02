"""Local image import and lazy, bounded thumbnail rendering."""

import os
from collections import OrderedDict
from pathlib import Path

from PIL import Image, ImageOps

from .motion import MOVIES, animated, poster
from PyQt5.QtCore import QObject, QRunnable, QThreadPool, pyqtSignal
from PyQt5.QtGui import QImage, QPixmap


EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"} | MOVIES
IMAGE_ERRORS = (OSError, ValueError, SyntaxError, Image.DecompressionBombError)


def scan(paths, known):
    """Import individual files and the direct children of each folder."""
    found = []
    invalid = duplicate = 0
    seen = set(known)
    for name in paths:
        path = Path(name)
        try:
            if path.is_dir():
                candidates = sorted((p for p in path.iterdir()
                                     if p.suffix.lower() in EXTENSIONS and not p.name.startswith(".")),
                                    key=lambda p: p.name.casefold())
            else:
                candidates = [path]
        except OSError:
            invalid += 1
            continue
        for item in candidates:
            try:
                source = str(item.resolve(strict=True))
                if source in seen:
                    duplicate += 1
                    continue
                if Path(source).suffix.lower() not in EXTENSIONS or not item.is_file():
                    invalid += 1
                    continue
                if animated(source):
                    if poster(source, 192, 108).isNull():
                        invalid += 1
                        continue
                else:
                    with Image.open(source) as im:
                        if im.format not in ("JPEG", "PNG", "WEBP", "BMP"):
                            invalid += 1
                            continue
                        im.verify()
                seen.add(source)
                found.append(source)
            except IMAGE_ERRORS + (RuntimeError,):
                invalid += 1
    return found, invalid, duplicate


def read_image(path, width, height):
    if animated(path):
        image = poster(path, width, height)
        return image, (image.width(), image.height())
    try:
        with Image.open(path) as source:
            transposed = source.getexif().get(274, 1) in (5, 6, 7, 8)
            real_size = source.size[::-1] if transposed else source.size
            box = (height, width) if transposed else (width, height)
            source.thumbnail(box, getattr(Image, "Resampling", Image).LANCZOS)
            image = ImageOps.exif_transpose(source).convert("RGBA")
            data = image.tobytes()
            return QImage(data, image.width, image.height, QImage.Format_RGBA8888).copy(), real_size
    except IMAGE_ERRORS:
        return QImage(), (0, 0)


class Job(QRunnable):
    def __init__(self, task, signal, *args):
        super().__init__()
        self.task, self.signal, self.args = task, signal, args

    def run(self):
        self.signal.emit(self.task(*self.args))


class Pictures(QObject):
    ready = pyqtSignal(str)
    complete = pyqtSignal(object)
    imported = pyqtSignal(object)

    def __init__(self, parent):
        super().__init__(parent)
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(2)
        self.cache = OrderedDict()
        self.cost = 0
        self.pending = set()
        self.complete.connect(self._store)

    def add(self, paths, known):
        self.pool.start(Job(scan, self.imported, paths, set(known)), 1)

    def get(self, path, large=False):
        if not path:
            return None
        try:
            stamp = os.stat(path).st_mtime_ns
        except OSError:
            return QPixmap(), (0, 0)
        key = (path, large, stamp)
        if key in self.cache:
            self.cache.move_to_end(key)
            return self.cache[key]
        if key not in self.pending:
            self.pending.add(key)
            size = (1920, 1200) if large else (512, 360)
            self.pool.start(Job(lambda: (key, read_image(path, *size)), self.complete),
                            5 if large else 0)
        return None

    def _store(self, result):
        key, (image, dimensions) = result
        self.pending.discard(key)
        pixmap = QPixmap.fromImage(image)
        self.cache[key] = pixmap, dimensions
        self.cost += pixmap.width() * pixmap.height() * 4
        while self.cost > 64 * 1024 * 1024 or len(self.cache) > 512:
            old, _ = self.cache.popitem(last=False)[1]
            self.cost -= old.width() * old.height() * 4
        self.ready.emit(key[0])

    def clear(self):
        self.cache.clear()
        self.cost = 0
