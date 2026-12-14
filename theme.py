import os
import tempfile

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QProxyStyle, QStyle

# Material Design 3 — dark
COLORS = {
    "bg": "#0E0F13",              # общий фон (один цвет)
    "surface": "#191A21",         # панели / карточки / меню (другой цвет)
    "surface_variant": "#21232C",
    # MD3-контейнеры: чуть светлее поверхности, чтобы секции плеера
    # читались как отдельные уровни, но не спорили с акцентом темы.
    "surface_container": "#1E2029",
    "surface_container_high": "#252832",
    "outline": "#2C2E38",
    "primary": "#8AB4F8",
    "on_primary": "#062E6F",
    "primary_dim": "#6382B3",
    "primary_hover": "#A6D8FF",
    "primary_pressed": "#7194CB",
    "primary_container": "#3D4D6A",
    "text": "#E7E8EC",
    "text_secondary": "#A0A3AD",
    "danger": "#F28B82",
    "danger_container": "#3A2226",
    # полоса прогресса
    "track": "#121319",
    "track_border": "#3F4353",
    "wave_idle": "#4C5163",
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


def set_accent(primary, on_primary):
    """Смена акцента — пересчитывает все производные цвета."""
    COLORS["primary"] = primary
    COLORS["on_primary"] = on_primary
    COLORS["primary_dim"] = darken(primary, 0.72)
    COLORS["primary_hover"] = lighten(primary, 0.25)
    COLORS["primary_pressed"] = darken(primary, 0.82)
    COLORS["primary_container"] = blend(primary, COLORS["bg"], 0.62)


def on_color_for(primary):
    """Читаемый цвет текста поверх ПРОИЗВОЛЬНОГО акцента (своя палитра).

    Светлый цвет → тёмный текст, тёмный → почти белый.
    """
    r, g, b = _rgb(primary)
    lum = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0
    if lum > 0.55:
        return darken(primary, 0.35)
    return blend("#FFFFFF", primary, 0.15)


# вычисляем производные для цвета по умолчанию
set_accent(COLORS["primary"], COLORS["on_primary"])


class LongToolTipDelay(QProxyStyle):
    """Тултип появляется только после долгого наведения (не мигает)."""

    DELAY_MS = 1800

    def styleHint(self, hint, option=None, widget=None, returnData=None):
        if hint == QStyle.StyleHint.SH_ToolTip_WakeUpDelay:
            return self.DELAY_MS
        return super().styleHint(hint, option, widget, returnData)


def check_png(stroke):
    """Иконка-галочка для отмеченного чекбокса (кэш по цвету).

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


def build_qss():
    c = COLORS
    check = check_png(c["on_primary"])
    return f"""
/* ---------- Base: общий фон одного цвета ---------- */
QWidget {{
    background: {c['bg']};
    color: {c['text']};
    font-family: "Segoe UI", Roboto, sans-serif;
    font-size: 14px;
}}

/* ---------- Текст без фона ---------- */
QLabel {{ background: transparent; }}

/* ---------- Панели и меню: другой цвет ---------- */
#Card, #TopBar {{
    background: {c['surface']};
    border: 1px solid {c['outline']};
    border-radius: 18px;
}}
#TopBar {{ border-radius: 14px; }}

/* ---------- Центральная колонка плеера: MD3-контейнеры ----------
   Внешняя панель прозрачна, а обложка/метаданные, волна и управление
   собраны в три самостоятельные поверхности с едиными радиусами. */
#PlayerPanel {{ background: transparent; border: none; }}
#MediaSurface {{
    background: {c['surface_container_high']};
    border: 1px solid {c['outline']};
    border-radius: 24px;
}}
#ProgressSurface {{
    background: {c['surface_container']};
    border: 1px solid {c['outline']};
    border-radius: 20px;
}}
#ControlSurface {{
    background: {c['surface_container']};
    border: 1px solid {c['outline']};
    border-radius: 20px;
}}
/* Волна рисуется на поверхности контейнера, без собственного тёмного фона. */
#WaveProgress {{ background: transparent; }}

#DrawerPanel {{ background: {c['surface']}; border: none; border-left: 1px solid {c['outline']}; }}
/* Прокручиваемая часть настроек — без собственного фона, чтобы не
   выделялась полосой на фоне панели. */
#DrawerScroll, #DrawerViewport, #DrawerContent {{ background: transparent; border: none; }}
#Scrim {{ background: rgba(8, 9, 12, 150); }}

/* ---------- Labels ---------- */
#TitleLabel {{ color: {c['text']}; font-size: 32px; font-weight: 700; }}
#ArtistLabel {{ color: {c['text_secondary']}; font-size: 21px; font-weight: 500; }}
#HeadingLabel {{ color: {c['text']}; font-size: 17px; font-weight: 700; }}
#SecondaryLabel {{ color: {c['text_secondary']}; font-size: 13px; }}
#BrandLabel {{ color: {c['text']}; font-size: 17px; font-weight: 700; letter-spacing: 1px; }}

/* ---------- Buttons ---------- */
/* ВАЖНО: Qt 6.12 полностью игнорирует border-radius, если радиус больше
   половины высоты виджета — поэтому везде берём безопасные значения
   (меньше половины минимальной высоты соответствующей кнопки). */
QPushButton {{
    border: none; border-radius: 18px; padding: 10px 18px;
    font-weight: 600; background: transparent;
}}

#PrimaryButton {{ background: {c['primary']}; color: {c['on_primary']}; }}
#PrimaryButton:hover {{ background: {c['primary_hover']}; }}
#PrimaryButton:pressed {{ background: {c['primary_pressed']}; }}

#TonalButton {{ background: {c['surface_variant']}; color: {c['text']}; }}
#TonalButton:hover {{ background: {c['outline']}; }}
#TonalButton:pressed {{ background: {c['track']}; }}

#IconButton {{ background: transparent; border-radius: 18px; padding: 0; }}
#IconButton:hover {{ background: {c['surface_variant']}; }}
#IconButton:pressed {{ background: {c['track']}; }}

#IconButtonActive {{
    background: {c['primary_container']}; border: 1px solid {c['primary']};
    border-radius: 18px; padding: 0;
}}
#IconButtonActive:hover {{ background: {blend(c['primary_container'], c['surface'], 0.25)}; }}

/* Play — скруглённый прямоугольник, как у остальных кнопок (не круг) */
#FabPlay {{ background: transparent; border-radius: 20px; padding: 0; border: none; }}
#FabPlay:hover {{ background: transparent; }}
#FabPlay:pressed {{ background: transparent; }}

/* ---------- Акцентный стиль кнопок управления (опция в настройках) ----------
   Заливка основным акцентом темы, иконка — контрастным on_primary
   (тёмный на светлой заливке, как в мобильном MD3-плеере).
   Иконки перекрашиваются в main.py, здесь — только фон/рамка. */
#AccentButton {{
    background: {c['primary']}; border: none; border-radius: 18px; padding: 0;
}}
#AccentButton:hover {{ background: {c['primary_hover']}; }}
#AccentButton:pressed {{ background: {c['primary_pressed']}; }}

/* Активное состояние (shuffle/repeat) отличаем тонкой контрастной рамкой */
#AccentButtonActive {{
    background: {c['primary']}; border: 2px solid {c['on_primary']};
    border-radius: 18px; padding: 0;
}}
#AccentButtonActive:hover {{ background: {c['primary_hover']}; }}
#AccentButtonActive:pressed {{ background: {c['primary_pressed']}; }}

/* Play/pause — 64 px, скруглённый прямоугольник (радиус < половины
   высоты), а не круг: форма единая с остальными кнопками управления. */
#AccentFab {{
    background: {c['primary']}; border: none; border-radius: 20px; padding: 0;
}}
#AccentFab:hover {{ background: {c['primary_hover']}; }}
#AccentFab:pressed {{ background: {c['primary_pressed']}; }}

/* кнопка без фона вообще (громкость) */
#BareButton {{ background: transparent; border: none; border-radius: 20px; padding: 0; }}
#BareButton:hover {{ background: transparent; }}
#BareButton:pressed {{ background: transparent; }}

#DangerButton {{ background: {c['danger_container']}; color: {c['danger']}; }}
#DangerButton:hover {{ background: {blend(c['danger_container'], c['danger'], 0.18)}; }}

/* ---------- Переключатель «Библиотека / SoundCloud» ---------- */
#SegBtn {{
    background: transparent; color: {c['text_secondary']};
    border: 1px solid {c['outline']}; border-radius: 17px;
    padding: 7px 16px; font-weight: 600; font-size: 13px;
}}
#SegBtn:hover {{ background: {c['surface_variant']}; color: {c['text']}; }}
#SegBtn:checked {{
    background: {c['primary_container']}; border: 1px solid {c['primary']};
    color: {c['text']};
}}

/* ---------- Цветовые кружки в настройках ---------- */
/* кружок 44px, радиус 22 = половина высоты (правило Qt 6.12) */
#Swatch {{ border-radius: 22px; padding: 0; }}

/* ---------- CheckBox ---------- */
QCheckBox {{ spacing: 9px; background: transparent; }}
QCheckBox::indicator {{
    width: 20px; height: 20px; border-radius: 6px;
    border: 2px solid {c['track_border']}; background: {c['surface_variant']};
}}
QCheckBox::indicator:hover {{ border-color: {c['primary_dim']}; }}
QCheckBox::indicator:checked {{
    background: {c['primary']}; border-color: {c['primary']};
    image: url({check});
}}

/* ---------- Sliders (громкость) ---------- */
QSlider {{ background: transparent; }}
QSlider::groove:horizontal {{ height: 6px; background: {c['outline']}; border-radius: 3px; }}
QSlider::sub-page:horizontal {{ background: {c['primary']}; border-radius: 3px; }}
QSlider::handle:horizontal {{
    background: {c['primary']}; width: 18px; height: 18px;
    margin: -6px 0; border-radius: 9px;
}}
QSlider::handle:horizontal:hover {{ background: {c['primary_hover']}; }}

/* ---------- Список треков ---------- */
QListWidget {{ background: transparent; border: none; outline: none; padding: 4px; }}
QListWidget::item {{
    padding: 10px; border-radius: 12px; color: {c['text']};
    margin: 2px 0; background: transparent;
}}
QListWidget::item:hover {{ background: {c['surface_variant']}; }}
QListWidget::item:selected {{ background: {c['primary_container']}; }}

/* ---------- LineEdit ---------- */
QLineEdit {{
    background: {c['surface_variant']}; border: 1px solid {c['outline']}; border-radius: 12px;
    padding: 10px 12px; color: {c['text']};
}}
QLineEdit:focus {{ border: 1px solid {c['primary']}; }}

/* ---------- Menu (контекстное) ---------- */
QMenu {{ background: {c['surface_variant']}; border: 1px solid {c['outline']}; border-radius: 10px; padding: 6px; }}
QMenu::item {{ padding: 9px 26px; border-radius: 6px; color: {c['text']}; background: transparent; }}
QMenu::item:selected {{ background: {c['primary_container']}; }}
QMenu::item:disabled {{ color: #6A6D78; }}

/* ---------- ScrollBar ---------- */
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {c['outline']}; border-radius: 5px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {c['track_border']}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}

/* ---------- Dialog ---------- */
QDialog {{ background: {c['surface']}; }}

/* ---------- ToolTip ---------- */
QToolTip {{ background: {c['surface_variant']}; color: {c['text']}; border: 1px solid {c['outline']}; padding: 6px; }}

/* ---------- Палитра произвольных цветов (QColorDialog) ---------- */
QColorDialog {{ background: {c['surface']}; }}
QColorDialog QLabel {{ background: transparent; color: {c['text']}; }}
QColorDialog QPushButton {{
    background: {c['surface_variant']}; color: {c['text']};
    border-radius: 18px; padding: 8px 16px; min-width: 80px; font-weight: 600;
}}
QColorDialog QPushButton:hover {{ background: {c['outline']}; }}
QColorDialog QPushButton:pressed {{ background: {c['track']}; }}
QColorDialog QLineEdit {{
    background: {c['surface_variant']}; color: {c['text']};
    border: 1px solid {c['outline']}; border-radius: 8px; padding: 4px 6px;
}}

/* ---------- Dialog buttons (QMessageBox, TrackDialog, etc.) ---------- */
QDialogButtonBox QPushButton,
QMessageBox QPushButton {{
    min-width: 88px; padding: 10px 20px; font-weight: 600;
    border-radius: 18px;
}}
QMessageBox QPushButton {{ background: {c['surface_variant']}; color: {c['text']}; }}
QMessageBox QPushButton:hover {{ background: {c['outline']}; }}
QMessageBox QPushButton:pressed {{ background: {c['track']}; }}
QMessageBox QPushButton[text="Да"],
QMessageBox QPushButton[text="OK"],
QMessageBox QPushButton[text="ОК"],
QMessageBox QPushButton[text="Сохранить"] {{
    background: {c['primary']}; color: {c['on_primary']};
}}
QMessageBox QPushButton[text="Да"]:hover,
QMessageBox QPushButton[text="OK"]:hover,
QMessageBox QPushButton[text="ОК"]:hover,
QMessageBox QPushButton[text="Сохранить"]:hover {{
    background: {c['primary_hover']};
}}
QMessageBox QPushButton[text="Да"]:pressed,
QMessageBox QPushButton[text="OK"]:pressed,
QMessageBox QPushButton[text="ОК"]:pressed,
QMessageBox QPushButton[text="Сохранить"]:pressed {{
    background: {c['primary_pressed']};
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


def refresh_app(app):
    """Переприменить стили (после смены акцента)."""
    app.setStyleSheet(build_qss())
