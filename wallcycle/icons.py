"""Keep GNOME's transparent Desktop Icons layer visible on Mutter/X11."""

import gi

gi.require_version("Gdk", "3.0")
gi.require_version("GdkX11", "3.0")
from gi.repository import Gdk, GdkX11
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QBitmap, QImage, QRegion


def refresh_icons(surfaces):
    # Mutter can stack a newly mapped desktop above the transparent DING
    # windows. Cut holes for opaque desktop pixels without touching DING.
    screen = Gdk.Screen.get_default()
    if not screen:
        return
    own = {int(surface.winId()) for surface in surfaces}
    layers = [win for win in screen.get_window_stack() or []
              if win.get_type_hint() == Gdk.WindowTypeHint.DESKTOP
              and isinstance(win, GdkX11.X11Window) and win.get_xid() not in own
              and win.get_visual().get_depth() == 32]
    for surface in surfaces:
        region = QRegion(surface.rect())
        for win in layers:
            x, y, width, height = win.get_geometry()
            if (x, y, width, height) != surface.geometry().getRect():
                continue
            icons = Gdk.pixbuf_get_from_window(win, 0, 0, width, height)
            if not icons or not icons.get_has_alpha():
                continue
            pixels = icons.get_pixels()
            image = QImage(pixels, icons.get_width(), icons.get_height(),
                           icons.get_rowstride(), QImage.Format_RGBA8888)
            alpha = image.createAlphaMask(Qt.ThresholdDither)
            bitmap = QBitmap.fromImage(alpha)
            region -= QRegion(bitmap)
        if region == QRegion(surface.rect()):
            if not surface.mask().isEmpty():
                surface.clearMask()
        elif not region.isEmpty() and surface.mask() != region:
            surface.setMask(region)
