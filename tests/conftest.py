import os
import tempfile

import pytest
from PIL import Image

# Test settings never touch the user's real background or login configuration.
CONFIG = tempfile.TemporaryDirectory()
os.environ.update(GSETTINGS_BACKEND="memory", QT_QPA_PLATFORM="offscreen",
                  XDG_CONFIG_HOME=CONFIG.name)

from PyQt5.QtWidgets import QApplication
from wallcycle.style import STYLE


@pytest.fixture(scope="session")
def app():
    qt = QApplication(["yingjing-test"])
    qt.setQuitOnLastWindowClosed(False)
    qt.setStyleSheet(STYLE)
    yield qt


@pytest.fixture
def images(tmp_path):
    folder = tmp_path / "风景 正方形"
    folder.mkdir()
    paths = []
    for i, suffix in enumerate(("jpg", "png", "webp", "bmp", "jpeg", "JPG", "png", "jpg")):
        path = folder / f"{i+1:02}.{suffix}"
        Image.new("RGB", (115, 65), (i*20, 90, 100)).save(path)
        paths.append(str(path))
    return paths
