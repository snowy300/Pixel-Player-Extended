"""Семантическая тема Material Design 3 (тёмная схема).

Все экранные стили строятся из ролей ниже: цветовых, поверхностных,
типографических и форменных. Сырые hex-значения живут только в этом
модуле, а виджеты используют семантические имена ролей.
"""

import os
import tempfile

from PySide6.QtCore import Qt, QObject, QEvent
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QApplication, QProxyStyle, QStyle, QWidget

# ---------------------------------------------------------------------------
# Цветовые роли M3 (тёмная схема, нейтральный сине-серый + акцент primary)
# ---------------------------------------------------------------------------
COLORS = {
    # Surface family: холодный сине-графитовый тон, иерархия строится
    # тональностью. SurfaceContainerLow — сцена и панель списка,
    # SurfaceContainer (Default) — док плеера и поля, High — шторка/меню.
    "surface": "#0E1118",
    "surface_dim": "#0A0D13",
    "surface_bright": "#3E4B66",
    "surface_container_lowest": "#090C12",
    "surface_container_low": "#151B26",
    "surface_container": "#1D2636",
    "surface_container_high": "#283449",
    "surface_container_highest": "#35435C",
    "on_surface": "#EDEBF4",
    "on_surface_variant": "#C9C8DA",
    "outline": "#9196AB",
    "outline_variant": "#454F66",
    "scrim": "#000000",
    "inverse_surface": "#EDEBF4",
    "inverse_on_surface": "#2C3040",

    # Primary / container (пересчитываются в set_accent под выбранный акцент).
    "primary": "#8AB4F8",
    "on_primary": "#062E6F",
    "primary_container": "#45597B",
    "on_primary_container": "#E5EEFD",
    "primary_dim": "#6382B3",
    "primary_hover": "#9BC0FA",
    "primary_pressed": "#7A9EDB",

    # Secondary / container: выбранные сегменты, строки и тональные кнопки.
    "secondary": "#BDC8E4",
    "on_secondary": "#1D2942",
    "secondary_container": "#364766",
    "on_secondary_container": "#DDE6FF",

    # Tertiary family: дополнительный выразительный акцент схемы.
    "tertiary": "#F2B8CC",
    "on_tertiary": "#4D102C",
    "tertiary_container": "#5C2B45",
    "on_tertiary_container": "#FFD8E5",

    # Error family: только для ошибок и деструктивных действий.
    "error": "#FFB4AB",
    "on_error": "#690005",
    "error_container": "#93000A",
    "on_error_container": "#FFDAD6",

    # Состояния и служебные роли.
    "disabled_text": "#A0A2B3",
    "disabled_container": "#272E3D",
    "wave_idle": "#8792AD",
}

# Совместимые алиасы для существующего кода/тестов (не использовать в новых
# правилах QSS — только семантические ключи выше).
COLORS.update({
    "bg": COLORS["surface"],
    "text": COLORS["on_surface"],
    "text_secondary": COLORS["on_surface_variant"],
    "danger": COLORS["error"],
    "danger_container": COLORS["error_container"],
    "surface_variant": COLORS["surface_container_high"],
    "track": COLORS["surface_container_highest"],
    "track_border": COLORS["outline"],
})

# Фирменные цвета логотипа (не часть темы интерфейса).
BRAND = {
    "blue": "#4285F4",
    "red": "#EA4335",
    "yellow": "#FBBC05",
    "green": "#34A853",
}

# Шкала форм M3 (радиусы, px).
SHAPE = {
    "extra_small": 4,
    "small": 8,
    "medium": 12,
    "large": 16,
    "extra_large": 28,
}

# Шкала отступов (базовая сетка 4 px).
SPACE = {
    "xs": 4,
    "sm": 8,
    "md": 12,
    "lg": 16,
    "xl": 24,
    "xxl": 32,
}

# Типографические роли M3: (размер px, насыщенность).
TYPE = {
    "display_small": (30, 600),
    "headline_medium": (28, 600),
    "headline_small": (24, 600),
    "title_large": (20, 600),
    "title_medium": (16, 500),
    "title_small": (14, 500),
    "body_large": (16, 400),
    "body_medium": (14, 400),
    "body_small": (12, 400),
    "label_large": (14, 500),
    "label_medium": (12, 500),
    "label_small": (11, 500),
}

# Доступные акценты: (название, основной цвет, цвет текста на нём)
# Порядок первых 7 не менять — в настройках сохраняется индекс!
ACCENTS = [
    ("Голубой (Google)", "#8AB4F8", "#062E6F"),
    ("Зелёный",          "#81C995", "#0B3D1F"),
    ("Фиолетовый",       "#C58AF9", "#3A0B6E"),
    ("Розовый",          "#F28B82", "#5C1010"),
    ("Жёлтый",           "#FDD663", "#4A3800"),
    ("Бирюзовый",        "#78DCE8", "#003840"),
    ("Оранжевый",        "#F8B878", "#5A2C00"),
    # --- добавленные позже (индексы 7+) ---
    ("Красный",          "#FF8A80", "#5C0000"),
    ("Небесный",         "#82B1FF", "#00264D"),
    ("Индиго",           "#9FA8DA", "#1A237E"),
    ("Пурпурный",        "#CE93D8", "#4A148C"),
    ("Маджента",         "#F48FB1", "#5C0036"),
    ("Лайм",             "#AED581", "#2E4B00"),
    ("Мятный",           "#80CBC4", "#00332E"),
    ("Сине-серый",       "#90A4AE", "#1C2B33"),
    ("Графит",           "#B0BEC5", "#263238"),
]


def _rgb(h):
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _hex(r, g, b):
    r = max(0, min(255, int(r)))
    g = max(0, min(255, int(g)))
    b = max(0, min(255, int(b)))
    return f"#{r:02X}{g:02X}{b:02X}"


def darken(h, t):
    r, g, b = _rgb(h)
    return _hex(r * t, g * t, b * t)


def lighten(h, t):
    r, g, b = _rgb(h)
    return _hex(r + (255 - r) * t, g + (255 - g) * t, b + (255 - b) * t)


def blend(a, b, t):
    """t — вес цвета b."""
    ra, ga, ba = _rgb(a)
    rb, gb, bb = _rgb(b)
    return _hex(ra * (1 - t) + rb * t, ga * (1 - t) + gb * t, ba * (1 - t) + bb * t)


def rgba(h, alpha):
    """CSS rgba() из hex-токена и прозрачности 0..1."""
    r, g, b = _rgb(h)
    return f"rgba({r}, {g}, {b}, {alpha:.2f})"


def luminance(h):
    """Относительная яркость sRGB для проверки контраста WCAG."""
    def channel(v):
        v = v / 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = _rgb(h)
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def contrast_ratio(a, b):
    """Коэффициент контраста двух цветов (WCAG 2.x)."""
    la, lb = luminance(a), luminance(b)
    lo, hi = sorted((la, lb))
    return (hi + 0.05) / (lo + 0.05)


def set_accent(primary, on_primary):
    """Смена акцента — пересчитывает все производные роли."""
    COLORS["primary"] = primary
    COLORS["on_primary"] = on_primary
    COLORS["primary_dim"] = darken(primary, 0.72)
    COLORS["primary_hover"] = lighten(primary, 0.14)
    COLORS["primary_pressed"] = darken(primary, 0.86)
    # Контейнер заметно окрашен акцентом, но остаётся тёмным тоном;
    # текст на нём — светлый оттенок того же акцента.
    COLORS["primary_container"] = blend(primary, COLORS["surface"], 0.56)
    COLORS["on_primary_container"] = lighten(primary, 0.78)


def on_color_for(primary):
    """Читаемый цвет текста поверх ПРОИЗВОЛЬНОГО акцента (своя палитра).

    Светлый цвет → тёмный текст, тёмный → почти белый.
    """
    r, g, b = _rgb(primary)
    lum = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0
    if lum > 0.55:
        return darken(primary, 0.35)
    return blend("#FFFFFF", primary, 0.15)


def motion_enabled():
    """Уважать запрос уменьшения движения (переменная окружения)."""
    return os.environ.get("PIXEL_REDUCED_MOTION", "").strip().lower() not in {
        "1", "true", "yes", "on"
    }


# вычисляем производные для цвета по умолчанию
set_accent(COLORS["primary"], COLORS["on_primary"])

# ---------------------------------------------------------------------------
# Фокусная обводка только при навигации с клавиатуры
# ---------------------------------------------------------------------------
# Qt QSS не различает :focus после клика мышью и после Tab. Поэтому
# подсвечиваем фокус через динамическое свойство keyboardFocus: его
# выставляет только клавиатурная навигация, а клик мышью сбрасывает.
FOCUS_PROPERTY = "keyboardFocus"

# Причины FocusIn, которые считаются клавиатурной навигацией.
_KEYBOARD_FOCUS_REASONS = {
    Qt.FocusReason.TabFocusReason,
    Qt.FocusReason.BacktabFocusReason,
    Qt.FocusReason.ShortcutFocusReason,
}

# Стрелки и переходы внутри списка/слайдера/волны тоже клавиатурная
# навигация: после неё фокусная рамка уместна.
_NAV_KEYS = {
    Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_Up, Qt.Key.Key_Down,
    Qt.Key.Key_Home, Qt.Key.Key_End, Qt.Key.Key_PageUp, Qt.Key.Key_PageDown,
}


def has_keyboard_focus(widget):
    """Фокус получен с клавиатуры (а не кликом мыши)."""
    return bool(widget is not None and widget.hasFocus()
                and widget.property(FOCUS_PROPERTY) is True)


def set_keyboard_focus(widget, enabled):
    """Выставить/снять клавиатурный фокус и переполировать QSS."""
    # Фильтр приложения видит события и не-виджетов (QWindow, стиль).
    if not isinstance(widget, QWidget):
        return
    enabled = bool(enabled)
    if widget.property(FOCUS_PROPERTY) == enabled:
        return
    widget.setProperty(FOCUS_PROPERTY, enabled)
    style = widget.style()
    if style is not None:
        style.unpolish(widget)
        style.polish(widget)
    widget.update()


class KeyboardFocusFilter(QObject):
    """Отслеживает причину фокуса на уровне приложения.

    Клик мышью гасит рамку у всех виджетов, FocusIn по Tab/Backtab или
    нажатие клавиш навигации — включает её только у текущего фокуса.
    Начальный фокус окна (ActiveWindowFocusReason) рамку не показывает.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._active = None

    def _clear_active(self):
        if self._active is not None:
            try:
                set_keyboard_focus(self._active, False)
            except RuntimeError:
                pass   # виджет уже удалён
            self._active = None

    def _mark(self, widget):
        if not isinstance(widget, QWidget) or not widget.hasFocus():
            return
        if self._active is not None and self._active is not widget:
            try:
                set_keyboard_focus(self._active, False)
            except RuntimeError:
                pass
        self._active = widget
        set_keyboard_focus(widget, True)

    def eventFilter(self, obj, event):
        t = event.type()
        if t == QEvent.Type.MouseButtonPress:
            # Клик мышью — рамка не нужна, даже если фокус остался.
            self._clear_active()
        elif t == QEvent.Type.FocusIn:
            if event.reason() in _KEYBOARD_FOCUS_REASONS:
                self._mark(obj)
            else:
                if self._active is obj:
                    self._active = None
                set_keyboard_focus(obj, False)
        elif t == QEvent.Type.FocusOut:
            if self._active is obj:
                self._active = None
            set_keyboard_focus(obj, False)
        elif t == QEvent.Type.KeyPress and event.key() in _NAV_KEYS:
            app = QApplication.instance()
            if app is not None:
                self._mark(app.focusWidget())
        elif t == QEvent.Type.Hide:
            if self._active is obj:
                self._clear_active()
        return False


def install_keyboard_focus(app):
    """Установить фильтр клавиатурного фокуса (идемпотентно)."""
    if app is None:
        return None
    flt = getattr(app, "_keyboard_focus_filter", None)
    if flt is None:
        flt = KeyboardFocusFilter(app)
        app._keyboard_focus_filter = flt
        app.installEventFilter(flt)
    return flt


class LongToolTipDelay(QProxyStyle):
    """Тултип появляется только после долгого наведения (не мигает)."""

    DELAY_MS = 1800

    def styleHint(self, hint, option=None, widget=None, returnData=None):
        if hint == QStyle.StyleHint.SH_ToolTip_WakeUpDelay:
            return self.DELAY_MS
        return super().styleHint(hint, option, widget, returnData)


def check_png(stroke):
    """Иконка-галочка для отмеченного чекбокса/сегмента (кэш по цвету).

    Вместо залитого квадрата — акцентный квадрат с галочкой: сразу
    видно, что опция включена. PNG рисуется один раз и переиспользуется.
    """
    folder = os.path.join(tempfile.gettempdir(), "pixel_player_icons")
    path = os.path.join(folder, f"check_{stroke.lstrip('#')}.png")
    if not os.path.exists(path):
        os.makedirs(folder, exist_ok=True)
        pm = QPixmap(20, 20)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor(stroke))
        pen.setWidthF(2.6)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        path_pm = QPainterPath()
        path_pm.moveTo(4.5, 10.5)
        path_pm.lineTo(8.5, 14.5)
        path_pm.lineTo(15.5, 6.0)
        p.drawPath(path_pm)
        p.end()
        pm.save(path)
    return path.replace("\\", "/")


def _type(role):
    size, weight = TYPE[role]
    return f"font-size: {size}px; font-weight: {weight};"


def build_qss():
    c = COLORS
    s = SHAPE
    check = check_png(c["on_primary"])
    check_on_secondary = check_png(c["on_secondary_container"])

    primary_hover = c["primary_hover"]
    primary_pressed = c["primary_pressed"]
    tonal_hover = lighten(c["secondary_container"], 0.08)
    tonal_pressed = darken(c["secondary_container"], 0.86)
    primary_container_hover = lighten(c["primary_container"], 0.08)
    primary_container_pressed = darken(c["primary_container"], 0.86)
    icon_hover = c["surface_container_high"]
    icon_pressed = c["surface_container_highest"]
    err_hover = lighten(c["error_container"], 0.08)
    err_pressed = darken(c["error_container"], 0.84)
    scrim = rgba(c["scrim"], 0.58)

    return f"""
/* ---------- Base: фон окна = surface, текст = onSurface ---------- */
QWidget {{
    background: transparent;
    color: {c['on_surface']};
    font-family: "Segoe UI", "Noto Sans", "DejaVu Sans", sans-serif;
    font-size: {TYPE['body_medium'][0]}px;
    font-weight: {TYPE['body_medium'][1]};
}}
QMainWindow, #Root {{ background: {c['surface']}; }}
#BodyHost {{ background: transparent; }}
QLabel {{ background: transparent; }}

/* ---------- Top app bar: плоский, с тонким разделителем ---------- */
#TopBar {{
    background: {c['surface']};
    border: none;
    border-bottom: 1px solid {c['outline_variant']};
    border-radius: 0;
}}
#BrandLabel {{
    color: {c['on_surface']};
    {_type('title_medium')}
    letter-spacing: 1px;
}}

/* ---------- Центральная сцена плеера: чистый фон окна ----------
   Сцена растягивается на всю свободную область, но не рисует вокруг
   контента отдельную крупную плашку: обложка/метаданные и док
   управления лежат прямо на surface. */
#PlayerStage {{
    background: transparent;
    border: none;
    border-radius: 0;
}}
#PlayerPanel {{ background: transparent; border: none; }}
/* Секции плеера живут на общей сцене: без вложенных карточек. */
#MediaSurface, #ProgressSurface, #ControlSurface {{
    background: transparent;
    border: none;
    border-radius: 0;
}}
/* Единый тональный док группирует прогресс, транспорт и громкость. */
#DockSurface {{
    background: {c['surface_container']};
    border: none;
    border-radius: {s['extra_large']}px;
}}
#WaveProgress {{ background: transparent; }}

/* ---------- Боковая панель: спокойный слой со списком треков ---------- */
#SidePanel {{
    background: {c['surface_container_low']};
    border: none;
    border-radius: {s['extra_large']}px;
}}
#SideHeader {{ background: transparent; }}

/* ---------- Text button (вторичное действие, напр. «Повторить») ---------- */
#TextButton {{
    background: transparent;
    color: {c['primary']};
    border: 2px solid transparent;
    border-radius: {s['large']}px;
    padding: 8px 12px;
    min-height: 24px;
    text-align: left;
    {_type('label_large')}
}}
#TextButton:hover {{ background: {rgba(c['primary'], 0.10)}; }}
#TextButton:pressed {{ background: {rgba(c['primary'], 0.18)}; }}
#TextButton[{FOCUS_PROPERTY}="true"]:focus {{ border: 2px solid {c['primary']}; }}
#TextButton:disabled {{ color: {c['disabled_text']}; background: transparent; }}

/* Тонкий разделитель внутри секций. */
#Divider {{ background: {c['outline_variant']}; border: none; }}

/* ---------- Drawer настроек ---------- */
#DrawerPanel {{
    background: {c['surface_container_high']};
    border: none;
    border-left: 1px solid {c['outline_variant']};
    border-top-left-radius: {s['extra_large']}px;
    border-bottom-left-radius: {s['extra_large']}px;
}}
#DrawerScroll, #DrawerViewport, #DrawerContent {{
    background: transparent;
    border: none;
}}
#Scrim {{ background: {scrim}; }}

/* ---------- Типографика (семантические роли M3) ---------- */
#TitleLabel {{
    color: {c['on_surface']};
    {_type('headline_medium')}
}}
#ArtistLabel {{
    color: {c['on_surface_variant']};
    {_type('title_medium')}
}}
#HeadingLabel {{
    color: {c['on_surface']};
    {_type('title_large')}
}}
#SecondaryLabel {{
    color: {c['on_surface_variant']};
    {_type('label_medium')}
}}
#CurTime {{
    color: {c['primary']};
    font-size: {TYPE['label_large'][0]}px;
    font-weight: 600;
}}
#TotalTime, #VolumeValue {{
    color: {c['on_surface_variant']};
    {_type('label_large')}
}}
#CountLabel {{
    background: {c['secondary_container']};
    color: {c['on_secondary_container']};
    border-radius: {s['medium']}px;
    padding: 3px 10px;
    font-size: {TYPE['label_medium'][0]}px;
    font-weight: 600;
}}
#TrackTitle {{
    color: {c['on_surface']};
    {_type('title_small')}
}}
#TrackArtist {{
    color: {c['on_surface_variant']};
    {_type('body_small')}
}}
#TrackCover {{ background: transparent; }}

/* ---------- Кнопки ---------- */
/* Единая выразительная форма: скруглённый прямоугольник large (16 px). */
QPushButton {{
    border: 2px solid transparent;
    border-radius: {s['large']}px;
    padding: 10px 20px;
    font-size: {TYPE['label_large'][0]}px;
    font-weight: {TYPE['label_large'][1]};
    background: transparent;
    color: {c['on_surface']};
}}
QPushButton:hover {{ background: {icon_hover}; }}
QPushButton:pressed {{ background: {icon_pressed}; }}
QPushButton[{FOCUS_PROPERTY}="true"]:focus {{ border: 2px solid {c['primary']}; }}
QPushButton:disabled {{
    background: transparent;
    color: {c['disabled_text']};
    border-color: transparent;
}}

#PrimaryButton {{
    background: {c['primary']};
    color: {c['on_primary']};
    border-color: {c['primary']};
    border-radius: {s['large']}px;
    min-height: 24px;
}}
#PrimaryButton:hover {{ background: {primary_hover}; border-color: {primary_hover}; }}
#PrimaryButton:pressed {{ background: {primary_pressed}; border-color: {primary_pressed}; }}
#PrimaryButton[{FOCUS_PROPERTY}="true"]:focus {{ border: 2px solid {c['on_primary']}; }}
#PrimaryButton:disabled {{
    background: {c['disabled_container']};
    color: {c['disabled_text']};
    border-color: transparent;
}}

#TonalButton {{
    background: {c['secondary_container']};
    color: {c['on_secondary_container']};
    border-color: {c['secondary_container']};
    border-radius: {s['large']}px;
    min-height: 24px;
}}
#TonalButton:hover {{ background: {tonal_hover}; border-color: {tonal_hover}; }}
#TonalButton:pressed {{ background: {tonal_pressed}; border-color: {tonal_pressed}; }}
#TonalButton[{FOCUS_PROPERTY}="true"]:focus {{ border: 2px solid {c['on_secondary_container']}; }}
#TonalButton:disabled {{
    background: {c['disabled_container']};
    color: {c['disabled_text']};
    border-color: transparent;
}}

/* Вторичное действие без тяжёлой заливки: тонкая обводка + tonal hover. */
#OutlinedButton {{
    background: transparent;
    color: {c['on_surface']};
    border: 1px solid {c['outline']};
    border-radius: {s['large']}px;
    min-height: 24px;
}}
#OutlinedButton:hover {{
    background: {c['surface_container_high']};
    border-color: {c['primary']};
}}
#OutlinedButton:pressed {{ background: {c['surface_container_highest']}; }}
#OutlinedButton[{FOCUS_PROPERTY}="true"]:focus {{ border: 2px solid {c['primary']}; }}
#OutlinedButton:disabled {{
    background: transparent;
    color: {c['disabled_text']};
    border-color: {c['outline_variant']};
}}

#DangerButton {{
    background: {c['error_container']};
    color: {c['on_error_container']};
    border-color: {c['error_container']};
    border-radius: {s['large']}px;
    min-height: 24px;
}}
#DangerButton:hover {{ background: {err_hover}; border-color: {err_hover}; }}
#DangerButton:pressed {{ background: {err_pressed}; border-color: {err_pressed}; }}
#DangerButton[{FOCUS_PROPERTY}="true"]:focus {{ border: 2px solid {c['on_error_container']}; }}
#DangerButton:disabled {{
    background: {c['disabled_container']};
    color: {c['disabled_text']};
    border-color: transparent;
}}

/* Иконочные кнопки: квадрат 48+ px, форма medium. */
#IconButton, #BareButton {{
    background: transparent;
    border: 2px solid transparent;
    border-radius: {s['medium']}px;
    padding: 0;
}}
#IconButton:hover, #BareButton:hover {{ background: {icon_hover}; }}
#IconButton:pressed, #BareButton:pressed {{ background: {icon_pressed}; }}
#IconButton[{FOCUS_PROPERTY}="true"]:focus,
#BareButton[{FOCUS_PROPERTY}="true"]:focus {{ border: 2px solid {c['primary']}; }}
#IconButton:disabled, #BareButton:disabled {{
    background: transparent;
    border-color: transparent;
}}

/* Тональная иконочная кнопка (prev/next). */
#TonalIconButton {{
    background: {c['secondary_container']};
    border: 2px solid transparent;
    border-radius: {s['medium']}px;
    padding: 0;
}}
#TonalIconButton:hover {{ background: {tonal_hover}; }}
#TonalIconButton:pressed {{ background: {tonal_pressed}; }}
#TonalIconButton[{FOCUS_PROPERTY}="true"]:focus {{ border: 2px solid {c['on_secondary_container']}; }}
#TonalIconButton:disabled {{
    background: {c['disabled_container']};
    border-color: transparent;
}}

/* Toggle-иконочная кнопка (shuffle/repeat): выбранное состояние — тон
   primaryContainer + рамка + семантическое checked. */
#IconButtonActive {{
    background: {c['primary_container']};
    border: 2px solid {c['primary']};
    border-radius: {s['medium']}px;
    padding: 0;
}}
#IconButtonActive:hover {{
    background: {primary_container_hover};
    border-color: {primary_hover};
}}
#IconButtonActive:pressed {{
    background: {primary_container_pressed};
    border-color: {primary_pressed};
}}
#IconButtonActive[{FOCUS_PROPERTY}="true"]:focus {{ border: 2px solid {c['on_primary_container']}; }}
#IconButtonActive:disabled {{
    background: {c['disabled_container']};
    border-color: transparent;
}}

/* Play: единственная filled-кнопка в группе (акцентный режим). */
#AccentFab {{
    background: {c['primary']};
    border: 2px solid {c['primary']};
    border-radius: {s['large']}px;
    padding: 0;
}}
#AccentFab:hover {{ background: {primary_hover}; border-color: {primary_hover}; }}
#AccentFab:pressed {{ background: {primary_pressed}; border-color: {primary_pressed}; }}
#AccentFab[{FOCUS_PROPERTY}="true"]:focus {{ border: 2px solid {c['on_primary']}; }}
#AccentFab:disabled {{
    background: {c['disabled_container']};
    border-color: transparent;
}}

/* Play в тональном режиме (акцентные кнопки выключены). */
#FabPlay {{
    background: {c['secondary_container']};
    border: 2px solid transparent;
    border-radius: {s['large']}px;
    padding: 0;
}}
#FabPlay:hover {{ background: {tonal_hover}; }}
#FabPlay:pressed {{ background: {tonal_pressed}; }}
#FabPlay[{FOCUS_PROPERTY}="true"]:focus {{ border: 2px solid {c['on_secondary_container']}; }}
#FabPlay:disabled {{
    background: {c['disabled_container']};
    border-color: transparent;
}}

/* ---------- Сегментированный переключатель «Библиотека / SoundCloud» ----------
   Тональная капсула без внешней рамки; выбранный сегмент — secondaryContainer. */
#SegmentedControl {{
    background: {c['surface_container']};
    border: none;
    border-radius: {s['extra_large']}px;
}}
#SegBtn {{
    background: transparent;
    color: {c['on_surface_variant']};
    border: 2px solid transparent;
    border-radius: {s['extra_large']}px;
    padding: 6px 12px;
    {_type('label_large')}
}}
#SegBtn:hover {{ background: {c['surface_container_high']}; color: {c['on_surface']}; }}
#SegBtn:pressed {{ background: {c['surface_container_highest']}; }}
#SegBtn[{FOCUS_PROPERTY}="true"]:focus {{ border: 2px solid {c['primary']}; }}
#SegBtn:checked {{
    background: {c['secondary_container']};
    color: {c['on_secondary_container']};
    border-color: transparent;
    font-weight: 600;
}}
#SegBtn:checked:hover {{ background: {tonal_hover}; }}
#SegBtn:checked:pressed {{ background: {tonal_pressed}; }}
#SegBtn:checked[{FOCUS_PROPERTY}="true"]:focus {{
    border: 2px solid {c['on_secondary_container']};
}}
#SegBtn:disabled,
#SegBtn:checked:disabled {{ color: {c['disabled_text']}; }}


/* ---------- CheckBox ---------- */
QCheckBox {{
    spacing: 10px;
    padding: 6px 0;
    background: transparent;
    color: {c['on_surface']};
    {_type('body_medium')}
}}
QCheckBox:hover {{ color: {c['on_surface']}; }}
QCheckBox[{FOCUS_PROPERTY}="true"]:focus {{ color: {c['primary']}; }}
QCheckBox::indicator {{
    width: 20px; height: 20px;
    border-radius: {s['extra_small']}px;
    border: 2px solid {c['outline']};
    background: {c['surface_container_lowest']};
}}
QCheckBox::indicator:hover {{ border-color: {c['primary']}; }}
QCheckBox::indicator:checked {{
    background: {c['primary']};
    border-color: {c['primary']};
    image: url({check});
}}
QCheckBox::indicator:disabled {{
    border-color: {c['outline_variant']};
    background: {c['disabled_container']};
}}
QCheckBox:disabled {{ color: {c['disabled_text']}; }}

/* ---------- Sliders (громкость, обложки, волна) ---------- */
QSlider {{
    background: transparent;
    border: 2px solid transparent;
    border-radius: {s['small']}px;
}}
QSlider[{FOCUS_PROPERTY}="true"]:focus {{
    border: 2px solid {c['primary']};
}}
QSlider::groove:horizontal {{
    height: 4px;
    background: {c['surface_container_highest']};
    border-radius: 2px;
}}
QSlider::sub-page:horizontal {{ background: {c['primary']}; border-radius: 2px; }}
QSlider::handle:horizontal {{
    background: {c['primary']};
    width: 20px; height: 20px;
    margin: -8px 0;
    border-radius: 10px;
    border: 2px solid {c['surface_container']};
}}
QSlider::handle:horizontal:hover {{ background: {primary_hover}; }}
QSlider::handle:horizontal:pressed {{ background: {primary_pressed}; }}
QSlider::handle:horizontal:disabled {{ background: {c['disabled_text']}; }}
QSlider::sub-page:horizontal:disabled {{ background: {c['disabled_text']}; }}
QSlider::groove:horizontal:disabled {{ background: {c['outline_variant']}; }}

/* ---------- Список треков ---------- */
QListWidget {{
    background: transparent;
    border: 2px solid transparent;
    border-radius: {s['large']}px;
    outline: none;
    padding: 2px;
}}
QListWidget[{FOCUS_PROPERTY}="true"]:focus {{ border-color: {c['primary']}; }}
QListWidget::item {{
    padding: 2px;
    border: none;
    border-radius: {s['large']}px;
    color: {c['on_surface']};
    margin: 2px 0;
    background: transparent;
}}
QListWidget::item:hover {{ background: {c['surface_container']}; }}
QListWidget::item:selected {{
    background: {c['secondary_container']};
    color: {c['on_secondary_container']};
    border: none;
}}
QListWidget::item:selected:hover {{ background: {tonal_hover}; }}
QListWidget::item:disabled {{
    padding: 4px 2px;
}}
#ListHint, #ListHintError {{
    border-radius: {s['large']}px;
    padding: 12px 14px;
    font-size: {TYPE['body_medium'][0]}px;
    font-weight: {TYPE['body_medium'][1]};
}}
#ListHint {{
    color: {c['on_surface_variant']};
    background: {rgba(c['on_surface'], 0.05)};
}}
#ListHintError {{
    color: {c['error']};
    background: {rgba(c['error'], 0.12)};
}}

/* ---------- LineEdit (поиск, поля диалога) ---------- */
QLineEdit {{
    background: {c['surface_container']};
    border: 2px solid transparent;
    border-radius: {s['extra_large']}px;
    padding: 10px 16px;
    min-height: 24px;
    color: {c['on_surface']};
    placeholder-text-color: {c['on_surface_variant']};
    selection-background-color: {c['primary']};
    selection-color: {c['on_primary']};
}}
QLineEdit:hover {{ background: {c['surface_container_high']}; }}
QLineEdit[{FOCUS_PROPERTY}="true"]:focus {{
    background: {c['surface_container_high']};
    border: 2px solid {c['primary']};
}}
QLineEdit:disabled {{
    background: {c['disabled_container']};
    color: {c['disabled_text']};
    border-color: {c['outline_variant']};
}}

/* ---------- Линейный прогресс SoundCloud ---------- */
#ScProgress {{
    background: {c['surface_container_highest']};
    border: none;
    border-radius: 2px;
    max-height: 4px;
    min-height: 4px;
}}
#ScProgress::chunk {{ background: {c['primary']}; border-radius: 2px; }}
#ScProgress:disabled {{ background: {c['outline_variant']}; }}

/* ---------- Menu (контекстное) ---------- */
QMenu {{
    background: {c['surface_container_high']};
    border: 1px solid {c['outline_variant']};
    border-radius: {s['medium']}px;
    padding: 6px;
}}
QMenu::item {{
    padding: 8px 24px;
    border-radius: {s['small']}px;
    color: {c['on_surface']};
    background: transparent;
}}
QMenu::item:selected {{
    background: {c['secondary_container']};
    color: {c['on_secondary_container']};
}}
QMenu::item:disabled {{ color: {c['disabled_text']}; }}
QMenu::separator {{
    height: 1px;
    background: {c['outline_variant']};
    margin: 4px 8px;
}}

/* ---------- ScrollBar ---------- */
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{
    background: {c['outline_variant']};
    border-radius: 4px;
    min-height: 32px;
}}
QScrollBar::handle:vertical:hover {{ background: {c['outline']}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}

/* ---------- Dialog ---------- */
QDialog {{ background: {c['surface_container_low']}; }}

/* ---------- ToolTip ---------- */
QToolTip {{
    background: {c['surface_container_highest']};
    color: {c['on_surface']};
    border: 1px solid {c['outline_variant']};
    border-radius: {s['small']}px;
    padding: 6px 8px;
}}

/* ---------- Палитра произвольных цветов (QColorDialog) ---------- */
QColorDialog {{ background: {c['surface_container_low']}; }}
QColorDialog QLabel {{ background: transparent; color: {c['on_surface']}; }}
QColorDialog QPushButton {{
    background: {c['secondary_container']};
    color: {c['on_secondary_container']};
    border-radius: {s['medium']}px;
    padding: 8px 16px;
    min-width: 80px;
}}
QColorDialog QPushButton:hover {{ background: {tonal_hover}; }}
QColorDialog QPushButton:pressed {{ background: {tonal_pressed}; }}
QColorDialog QLineEdit {{
    background: {c['surface_container_lowest']};
    color: {c['on_surface']};
    border: 1px solid {c['outline']};
    border-radius: {s['small']}px;
    padding: 4px 6px;
}}

/* ---------- Dialog buttons (QMessageBox, TrackDialog и т.п.) ---------- */
QDialogButtonBox QPushButton,
QMessageBox QPushButton {{
    min-width: 88px;
    padding: 10px 20px;
    border-radius: {s['medium']}px;
    background: {c['surface_container_high']};
    color: {c['on_surface']};
}}
QDialogButtonBox QPushButton:hover,
QMessageBox QPushButton:hover {{ background: {icon_hover}; }}
QDialogButtonBox QPushButton:pressed,
QMessageBox QPushButton:pressed {{ background: {icon_pressed}; }}
QMessageBox QPushButton[text="Да"],
QMessageBox QPushButton[text="OK"],
QMessageBox QPushButton[text="ОК"],
QMessageBox QPushButton[text="Сохранить"] {{
    background: {c['primary']};
    color: {c['on_primary']};
}}
QMessageBox QPushButton[text="Да"]:hover,
QMessageBox QPushButton[text="OK"]:hover,
QMessageBox QPushButton[text="ОК"]:hover,
QMessageBox QPushButton[text="Сохранить"]:hover {{
    background: {primary_hover};
}}
QMessageBox QPushButton[text="Да"]:pressed,
QMessageBox QPushButton[text="OK"]:pressed,
QMessageBox QPushButton[text="ОК"]:pressed,
QMessageBox QPushButton[text="Сохранить"]:pressed {{
    background: {primary_pressed};
}}
QMessageBox QPushButton[text="Да"][{FOCUS_PROPERTY}="true"]:focus,
QMessageBox QPushButton[text="OK"][{FOCUS_PROPERTY}="true"]:focus,
QMessageBox QPushButton[text="ОК"][{FOCUS_PROPERTY}="true"]:focus,
QMessageBox QPushButton[text="Сохранить"][{FOCUS_PROPERTY}="true"]:focus {{
    border: 2px solid {c['on_primary']};
}}
"""


def apply_theme(app):
    # Segoe UI есть только на Windows — на Linux Qt подхватит первый
    # существующий из запасных (Noto Sans / DejaVu Sans).
    font = QFont()
    font.setFamilies(["Segoe UI", "Noto Sans", "DejaVu Sans", "sans-serif"])
    font.setPointSize(10)
    app.setFont(font)
    app.setStyle(LongToolTipDelay())
    app.setStyleSheet(build_qss())
    install_keyboard_focus(app)


def refresh_app(app):
    """Переприменить стили (после смены акцента)."""
    app.setStyleSheet(build_qss())
