from collections import OrderedDict
import math
import os
from PySide6.QtCore import Qt, QRectF, QSize, QPointF
from PySide6.QtGui import (
    QPixmap, QPainter, QPainterPath, QColor, QFont, QIcon, QPen, QPolygonF,
)
from PySide6.QtWidgets import QStyle

from theme import BRAND, COLORS


def round_pixmap(pix, radius):
    if pix is None or pix.isNull():
        return pix
    out = QPixmap(pix.size())
    out.fill(Qt.GlobalColor.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(QRectF(0, 0, pix.width(), pix.height()), radius, radius)
    p.setClipPath(path)
    p.drawPixmap(0, 0, pix)
    p.end()
    return out


def placeholder(size, radius=0):
    pm = QPixmap(size, size)
    pm.fill(QColor(COLORS["surface_container_high"]))
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QColor(COLORS["on_surface_variant"]))
    f = QFont("Segoe UI")
    f.setPixelSize(int(size * 0.42))
    p.setFont(f)
    p.drawText(pm.rect(), Qt.AlignmentFlag.AlignCenter, "\u266A")
    p.end()
    if radius:
        pm = round_pixmap(pm, radius)
    return pm


# Кэш миниатюр: список перестраивается часто (поиск, смена вкладок,
# приход обложек) — без кэша каждый раз чтение с диска + сглаженный
# масштаб, что даёт подвисания интерфейса.
_cover_cache = OrderedDict()
_COVER_CACHE_MAX = 600


def load_cover(path, size, radius=0):
    if not path or not os.path.exists(path):
        return placeholder(size, radius)
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        mtime = 0
    key = (path, size, radius, mtime)
    pm = _cover_cache.get(key)
    if pm is not None:
        _cover_cache.move_to_end(key)
        return pm
    pm = QPixmap(path)
    if pm.isNull():
        return placeholder(size, radius)
    pm = pm.scaled(
        size, size,
        Qt.AspectRatioMode.KeepAspectRatioByExpanding,
        Qt.TransformationMode.SmoothTransformation,
    )
    if pm.width() > size or pm.height() > size:
        x = (pm.width() - size) // 2
        y = (pm.height() - size) // 2
        pm = pm.copy(x, y, size, size)
    if radius:
        pm = round_pixmap(pm, radius)
    _cover_cache[key] = pm
    _cover_cache.move_to_end(key)
    while len(_cover_cache) > _COVER_CACHE_MAX:
        _cover_cache.popitem(last=False)
    return pm


def tint_icon(pix, color):
    out = QPixmap(pix.size())
    out.fill(Qt.GlobalColor.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.Antialiasing)
    p.drawPixmap(0, 0, pix)
    p.setCompositionMode(QPainter.CompositionMode_SourceIn)
    p.fillRect(out.rect(), QColor(color))
    p.end()
    return out


def std_icon(widget, sp, size, color):
    pix = widget.style().standardIcon(sp).pixmap(size, size)
    return QIcon(tint_icon(pix, QColor(color)))


def _canvas(size):
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.TextAntialiasing)
    return pm, p


def _pen(color, w):
    pen = QPen(QColor(color))
    pen.setWidthF(w)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return pen


def icon_shuffle(color=None, size=26):
    """Две пересекающиеся стрелки — режим случайного воспроизведения."""
    color = color or COLORS["on_surface"]
    pm, p = _canvas(size)
    s = size / 26.0
    p.setPen(_pen(color, 2.4 * s))
    path = QPainterPath()
    path.moveTo(3 * s, 8 * s)
    path.lineTo(9 * s, 8 * s)
    path.lineTo(17 * s, 18 * s)
    path.lineTo(23 * s, 18 * s)
    p.drawPath(path)
    path2 = QPainterPath()
    path2.moveTo(3 * s, 18 * s)
    path2.lineTo(9 * s, 18 * s)
    path2.lineTo(17 * s, 8 * s)
    path2.lineTo(23 * s, 8 * s)
    p.drawPath(path2)
    # наконечники справа
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(color))
    p.drawPolygon(QPolygonF([QPointF(23 * s, 18 * s), QPointF(18 * s, 15 * s), QPointF(18 * s, 21 * s)]))
    p.drawPolygon(QPolygonF([QPointF(23 * s, 8 * s), QPointF(18 * s, 5 * s), QPointF(18 * s, 11 * s)]))
    p.end()
    return QIcon(pm)


def icon_plus(color=None, size=18):
    """Жирный плюс — добавить трек."""
    color = color or COLORS["on_surface"]
    pm, p = _canvas(size)
    s = size / 18.0
    p.setPen(_pen(color, 2.4 * s))
    p.drawLine(QPointF(4 * s, 9 * s), QPointF(14 * s, 9 * s))
    p.drawLine(QPointF(9 * s, 4 * s), QPointF(9 * s, 14 * s))
    p.end()
    return QIcon(pm)


def icon_menu(color=None, size=24):
    """Гамбургер — свернуть/развернуть боковую панель."""
    color = color or COLORS["on_surface"]
    pm, p = _canvas(size)
    s = size / 24.0
    p.setPen(_pen(color, 2.2 * s))
    for y in (7, 12, 17):
        p.drawLine(QPointF(5 * s, y * s), QPointF(19 * s, y * s))
    p.end()
    return QIcon(pm)


def icon_trash(color=None, size=22):
    """Корзина — удалить трек."""
    color = color or COLORS["on_surface"]
    pm, p = _canvas(size)
    s = size / 22.0
    p.setPen(_pen(color, 1.9 * s))
    # крышка
    p.drawLine(QPointF(4 * s, 6 * s), QPointF(18 * s, 6 * s))
    p.drawLine(QPointF(8.5 * s, 6 * s), QPointF(8.5 * s, 4 * s))
    p.drawLine(QPointF(13.5 * s, 6 * s), QPointF(13.5 * s, 4 * s))
    p.drawLine(QPointF(7 * s, 4 * s), QPointF(15 * s, 4 * s))
    # корпус
    path = QPainterPath()
    path.moveTo(5.5 * s, 6 * s)
    path.lineTo(6.6 * s, 18.5 * s)
    path.lineTo(15.4 * s, 18.5 * s)
    path.lineTo(16.5 * s, 6 * s)
    p.drawPath(path)
    # рёбра
    p.drawLine(QPointF(9 * s, 9 * s), QPointF(9.4 * s, 15.5 * s))
    p.drawLine(QPointF(13 * s, 9 * s), QPointF(12.6 * s, 15.5 * s))
    p.end()
    return QIcon(pm)


def icon_gear(color=None, size=22):
    """Настоящая шестерёнка — настройки."""
    color = color or COLORS["on_surface"]
    pm, p = _canvas(size)
    s = size / 22.0
    cx = cy = 11 * s
    r_body = 6.4 * s      # тело шестерёнки
    r_out = 9.0 * s       # зубцы
    r_hole = 2.8 * s      # дырка по центру
    teeth = 8

    step = 2 * math.pi / teeth
    half = step * 0.20    # половина ширины зубца по углу
    g = step * 0.09       # зазор

    pts = []
    for i in range(teeth):
        a = i * step
        # зубец (снаружи)
        pts.append((cx + math.cos(a - half) * r_out, cy + math.sin(a - half) * r_out))
        pts.append((cx + math.cos(a + half) * r_out, cy + math.sin(a + half) * r_out))
        # тело между зубцами
        pts.append((cx + math.cos(a + half + g) * r_body,
                    cy + math.sin(a + half + g) * r_body))
        pts.append((cx + math.cos(a + step - half - g) * r_body,
                    cy + math.sin(a + step - half - g) * r_body))

    path = QPainterPath()
    path.setFillRule(Qt.FillRule.OddEvenFill)
    path.addPolygon(QPolygonF([QPointF(x, y) for x, y in pts]))
    path.closeSubpath()
    path.addEllipse(QPointF(cx, cy), r_hole, r_hole)

    p.setPen(_pen(color, 1.3 * s))
    p.setBrush(QColor(color))
    p.drawPath(path)
    p.end()
    return QIcon(pm)


def icon_speaker(color=None, size=20):
    """Динамик — громкость."""
    color = color or COLORS["on_surface"]
    pm, p = _canvas(size)
    s = size / 20.0
    p.setPen(_pen(color, 1.8 * s))
    p.setBrush(QColor(color))
    path = QPainterPath()
    path.moveTo(4 * s, 8 * s)
    path.lineTo(7 * s, 8 * s)
    path.lineTo(11 * s, 4.5 * s)
    path.lineTo(11 * s, 15.5 * s)
    path.lineTo(7 * s, 12 * s)
    path.lineTo(4 * s, 12 * s)
    path.closeSubpath()
    p.drawPath(path)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawArc(QRectF(11.5 * s, 6 * s, 6 * s, 8 * s), -60 * 16, 120 * 16)
    p.drawArc(QRectF(13 * s, 7.8 * s, 6 * s, 4.4 * s), -70 * 16, 140 * 16)
    p.end()
    return QIcon(pm)


def icon_speaker_muted(color=None, size=20):
    """Динамик с крестиком — звук выключен."""
    color = color or COLORS["on_surface"]
    pm, p = _canvas(size)
    s = size / 20.0
    p.setPen(_pen(color, 1.8 * s))
    p.setBrush(QColor(color))
    path = QPainterPath()
    path.moveTo(4 * s, 8 * s)
    path.lineTo(7 * s, 8 * s)
    path.lineTo(11 * s, 4.5 * s)
    path.lineTo(11 * s, 15.5 * s)
    path.lineTo(7 * s, 12 * s)
    path.lineTo(4 * s, 12 * s)
    path.closeSubpath()
    p.drawPath(path)
    # крестик вместо волн
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawLine(QPointF(14 * s, 7.5 * s), QPointF(19 * s, 12.5 * s))
    p.drawLine(QPointF(19 * s, 7.5 * s), QPointF(14 * s, 12.5 * s))
    p.end()
    return QIcon(pm)


def pixel_icon(size=256):
    """Иконка в стиле Google: буква P из 4 фирменных цветов."""
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    s = size / 256.0
    W = 40 * s  # толщина штриха

    BLUE = BRAND["blue"]
    RED = BRAND["red"]
    YELLOW = BRAND["yellow"]
    GREEN = BRAND["green"]

    # --- ствол (синий) ---
    p.setPen(_pen(BLUE, W))
    p.drawLine(QPointF(82 * s, 58 * s), QPointF(82 * s, 198 * s))

    # --- чашка буквы P: дуга, разбитая на цветные участки ---
    cx, cy, R = 128 * s, 104 * s, 46 * s

    def arc_points(a0, a1, step=2.0):
        pts = []
        a = a0
        direction = -1 if a1 < a0 else 1
        while (direction < 0 and a >= a1) or (direction > 0 and a <= a1):
            rad = math.radians(a)
            pts.append(QPointF(cx + R * math.cos(rad), cy - R * math.sin(rad)))
            a += direction * step
        rad = math.radians(a1)
        pts.append(QPointF(cx + R * math.cos(rad), cy - R * math.sin(rad)))
        return pts

    def stroke(pts, color):
        p.setPen(_pen(color, W))
        path = QPainterPath(pts[0])
        for pt in pts[1:]:
            path.lineTo(pt)
        p.drawPath(path)

    stroke(arc_points(180, 60), RED)     # сверху
    stroke(arc_points(60, -30), YELLOW)  # справа
    stroke(arc_points(-30, -90), GREEN)  # снизу справа

    # низ чашки — горизонтально к стволу (зелёный)
    p.setPen(_pen(GREEN, W))
    p.drawLine(QPointF(cx, cy + R), QPointF(82 * s, cy + R))

    p.end()
    return pm


def fmt_time(ms):
    ms = max(0, int(ms))
    total = ms // 1000
    m = total // 60
    s = total % 60
    return f"{m}:{s:02d}"
