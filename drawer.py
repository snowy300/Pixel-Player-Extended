from PySide6.QtCore import Qt, QTimer, QEvent, QPoint, QRectF, QSize, QPointF
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QDialog, QWidget, QFrame, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QPushButton, QCheckBox, QSlider, QScrollArea,
    QApplication, QColorDialog, QSizePolicy,
)

from theme import (
    ACCENTS, COLORS, SHAPE, SPACE, set_accent, refresh_app, on_color_for,
    rgba, motion_enabled, darken, lighten, has_keyboard_focus,
)
from utils import icon_menu
from wave_config import (
    WAVE_DEFAULTS, WAVE_LABELS, WAVE_RANGES, WAVE_STEPS, WAVE_SUFFIXES,
    normalize_wave_settings,
)

PANEL_W = 400
SWATCH_SIZE = 48


class SwitchCheckBox(QCheckBox):
    """M3-switch с подписью слева и переключателем справа.

    Наследует QCheckBox, чтобы сохранить привычные isChecked/setChecked/
    toggled и клавиатурное переключение (Space). Отрисовка следует
    состояниям M3: off/on, hover, pressed, focus и disabled.
    """

    TRACK_W = 52
    TRACK_H = 32

    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self.setObjectName("Switch")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setMinimumHeight(48)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,
                           QSizePolicy.Policy.Fixed)
        self.setAccessibleName(text)

    def sizeHint(self):
        fm = self.fontMetrics()
        label_w = fm.horizontalAdvance(self.text())
        return QSize(label_w + SPACE["lg"] + self.TRACK_W + SPACE["xs"], 48)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def enterEvent(self, event):
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.update()
        super().leaveEvent(event)

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.update()

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.width(), self.height()
        on = self.isChecked()
        enabled = self.isEnabled()

        # Подпись слева, обрезается многоточием, если не помещается.
        fm = self.fontMetrics()
        label_w = max(0, w - self.TRACK_W - SPACE["lg"])
        label = fm.elidedText(self.text(), Qt.TextElideMode.ElideRight,
                              label_w)
        p.setFont(self.font())
        p.setPen(QColor(COLORS["on_surface"] if enabled
                        else COLORS["disabled_text"]))
        p.drawText(QRectF(0, 0, label_w, h),
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                   label)

        # Трек переключателя.
        tx = w - self.TRACK_W
        ty = (h - self.TRACK_H) / 2.0
        track = QRectF(tx, ty, self.TRACK_W, self.TRACK_H)
        if not enabled:
            track_color = QColor(COLORS["disabled_container"])
            border_color = QColor(COLORS["outline_variant"])
            thumb_color = QColor(COLORS["disabled_text"])
        elif on:
            base = COLORS["primary"]
            if self.isDown():
                base = darken(base, 0.88)
            elif self.underMouse():
                base = lighten(base, 0.10)
            track_color = QColor(base)
            border_color = None
            thumb_color = QColor(COLORS["on_primary"])
        else:
            base = COLORS["surface_container_highest"]
            if self.isDown():
                base = darken(base, 0.86)
            elif self.underMouse():
                base = lighten(base, 0.08)
            track_color = QColor(base)
            border_color = QColor(COLORS["outline"])
            thumb_color = QColor(COLORS["on_surface_variant"])

        p.setBrush(track_color)
        if border_color is not None:
            p.setPen(QPen(border_color, 2))
        else:
            p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(track, self.TRACK_H / 2.0, self.TRACK_H / 2.0)

        # Бегунок: 20 px в off, 24 px в on (как в спецификации M3).
        if on:
            d = 24.0
            cx = tx + self.TRACK_W - 4.0 - d / 2.0
        else:
            d = 20.0
            cx = tx + 4.0 + d / 2.0
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(thumb_color)
        p.drawEllipse(QPointF(cx, h / 2.0), d / 2.0, d / 2.0)

        # Видимое кольцо фокуса вокруг всей строки (только с клавиатуры).
        if has_keyboard_focus(self):
            p.setPen(QPen(QColor(COLORS["primary"]), 2))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(QRectF(1, 1, w - 2, h - 2),
                              SHAPE["small"], SHAPE["small"])
        p.end()


class SwatchButton(QPushButton):
    """Кружок акцента с состояниями M3 и галочкой у выбранного цвета."""

    def __init__(self, color, parent=None):
        super().__init__(parent)
        self._color = color
        self.setObjectName("Swatch")
        self.setFixedSize(SWATCH_SIZE, SWATCH_SIZE)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setAccessibleDescription(
            "Нажмите, чтобы выбрать этот цвет акцента")

    def enterEvent(self, event):
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.update()
        super().leaveEvent(event)

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.update()

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.width(), self.height()
        cx, cy = w / 2.0, h / 2.0
        outer = float(min(w, h))
        color = self._color
        if self.isDown():
            color = darken(color, 0.86)
        elif self.underMouse():
            color = lighten(color, 0.10)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(color))
        r_fill = outer / 2.0 - 5.0
        p.drawEllipse(QPointF(cx, cy), r_fill, r_fill)

        if self.isChecked():
            # Кольцо выбора + галочка: состояние читается не только цветом.
            p.setPen(QPen(QColor(COLORS["on_surface"]), 2))
            p.setBrush(Qt.NoBrush)
            r_ring = outer / 2.0 - 3.0
            p.drawEllipse(QPointF(cx, cy), r_ring, r_ring)
            check_pen = QPen(QColor(on_color_for(self._color)), 3)
            check_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            check_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            p.setPen(check_pen)
            path = QPainterPath()
            path.moveTo(cx - 6.0, cy + 0.5)
            path.lineTo(cx - 1.5, cy + 5.0)
            path.lineTo(cx + 6.5, cy - 4.5)
            p.drawPath(path)

        if has_keyboard_focus(self):
            p.setPen(QPen(QColor(COLORS["primary"]), 2))
            p.setBrush(Qt.NoBrush)
            r_focus = outer / 2.0 - 1.0
            p.drawEllipse(QPointF(cx, cy), r_focus, r_focus)
        p.end()


class SettingsDrawer(QDialog):
    """Настройки — плавно выезжающее меню поверх окна.

    Закрывается по Esc, по крестику или клику на пустое место (затемнение).
    """

    def __init__(self, parent, on_apply=None, on_accent=None,
                 on_cover_size=None, on_accent_buttons=None,
                 on_wave_change=None):
        super().__init__(parent, Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool)
        self._parent = parent
        self._on_apply = on_apply
        self._on_accent = on_accent
        self._on_cover_size = on_cover_size
        self._on_accent_buttons = on_accent_buttons
        self._on_wave_change = on_wave_change
        self._slide = 0.0   # 0 = закрыто, 1 = открыто
        self._dir = 0
        self._accent_idx = 0
        self._accent_hex = ""   # свой цвет из палитры ("" = не выбран)

        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        # затемнение за панелью (клик — закрыть)
        self._scrim = QWidget(self)
        self._scrim.setObjectName("Scrim")
        self._scrim.installEventFilter(self)

        # сама панель (ширина адаптируется к окну в _apply_slide)
        self._panel = QFrame(self)
        self._panel.setObjectName("DrawerPanel")
        self._panel.setMinimumWidth(280)
        self._panel.setMaximumWidth(PANEL_W)
        self._build_panel()

        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)

        parent.installEventFilter(self)

    # ---------------- UI панели ----------------
    def _build_panel(self):
        lay = QVBoxLayout(self._panel)
        lay.setContentsMargins(SPACE["xl"], SPACE["xl"],
                               SPACE["xl"], SPACE["xl"])
        lay.setSpacing(SPACE["md"])

        head = QHBoxLayout()
        title = QLabel("Настройки")
        title.setObjectName("HeadingLabel")
        head.addWidget(title)
        head.addStretch(1)
        close_btn = QPushButton("\u2715")
        close_btn.setObjectName("IconButton")
        close_btn.setFixedSize(48, 48)
        close_btn.setToolTip("Закрыть настройки")
        close_btn.setAccessibleName("Закрыть настройки")
        close_btn.clicked.connect(self.close_drawer)
        head.addWidget(close_btn)
        lay.addLayout(head)

        lay.addSpacing(6)

        # Содержимое настроек прокручивается: при небольшом окне (например,
        # tiled-раскладке Hyprland) блок «Волна» и палитра не обрезаются.
        self._scroll = QScrollArea()
        self._scroll.setObjectName("DrawerScroll")
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.viewport().setObjectName("DrawerViewport")

        self._content = QWidget()
        self._content.setObjectName("DrawerContent")
        content = QVBoxLayout(self._content)
        content.setContentsMargins(0, 0, 6, 0)   # место под скроллбар
        content.setSpacing(12)
        self._scroll.setWidget(self._content)
        lay.addWidget(self._scroll, 1)

        self.gapless_cb = SwitchCheckBox("Автопереход на следующий трек")
        self.gapless_cb.setToolTip(
            "Автоматически включать следующий трек после окончания текущего"
        )
        content.addWidget(self.gapless_cb)

        self.remember_cb = SwitchCheckBox("Запоминать громкость")
        self.remember_cb.setToolTip(
            "Сохранять уровень громкости между запусками"
        )
        content.addWidget(self.remember_cb)

        # Акцентная заливка кнопки Play (filled primary вместо tonal).
        # Переключатель живой: применяется сразу, не дожидаясь «Готово».
        self.accent_buttons_cb = SwitchCheckBox("Акцентные кнопки управления")
        self.accent_buttons_cb.setToolTip(
            "Выделять кнопку Play основным акцентным цветом темы"
        )
        self.accent_buttons_cb.toggled.connect(self._accent_buttons_toggled)
        content.addWidget(self.accent_buttons_cb)

        # --- размер обложек в списке треков ---
        content.addSpacing(4)
        cov_row = QHBoxLayout()
        cov_lbl = QLabel("Размер обложек в списке")
        cov_lbl.setObjectName("SecondaryLabel")
        cov_row.addWidget(cov_lbl)
        cov_row.addStretch(1)
        self.cover_val_lbl = QLabel("72 px")
        self.cover_val_lbl.setObjectName("SecondaryLabel")
        cov_row.addWidget(self.cover_val_lbl)
        content.addLayout(cov_row)

        self.cover_slider = QSlider(Qt.Orientation.Horizontal)
        self.cover_slider.setRange(48, 112)
        self.cover_slider.setSingleStep(8)
        self.cover_slider.setPageStep(8)
        self.cover_slider.setFixedHeight(24)
        self.cover_slider.setToolTip("Размер обложек в списке треков")
        self.cover_slider.setAccessibleName("Размер обложек в списке треков")
        self.cover_slider.valueChanged.connect(self._cover_changed)
        content.addWidget(self.cover_slider)

        # --- раздел «Волна»: живая настройка MD3-синусоиды ---
        content.addSpacing(6)
        wave_head = QLabel("Волна")
        wave_head.setObjectName("HeadingLabel")
        content.addWidget(wave_head)
        wave_hint = QLabel("Синусоида прогресс-бара — изменения видны сразу")
        wave_hint.setObjectName("SecondaryLabel")
        wave_hint.setWordWrap(True)
        content.addWidget(wave_hint)

        self._wave_sliders = {}
        self._wave_value_labels = {}
        wave_tips = {
            "wave_speed": "Скорость движения фазы при воспроизведении",
            "wave_width": "Толщина штриха волны и плоской линии",
            "wave_amplitude": "Высота волны от середины (полный размах — 2×)",
            "wave_length": "Длина одной волны по горизонтали: больше — плавнее",
        }
        for key in ("wave_speed", "wave_width",
                    "wave_amplitude", "wave_length"):
            row = QHBoxLayout()
            lbl = QLabel(WAVE_LABELS[key])
            lbl.setObjectName("SecondaryLabel")
            row.addWidget(lbl)
            row.addStretch(1)
            val = QLabel()
            val.setObjectName("SecondaryLabel")
            row.addWidget(val)
            content.addLayout(row)

            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setRange(*WAVE_RANGES[key])
            slider.setSingleStep(WAVE_STEPS[key])
            slider.setPageStep(WAVE_STEPS[key] * 2)
            slider.setFixedHeight(24)
            slider.setToolTip(wave_tips[key])
            slider.setAccessibleName(WAVE_LABELS[key])
            slider.valueChanged.connect(self._wave_changed)
            content.addWidget(slider)

            self._wave_sliders[key] = slider
            self._wave_value_labels[key] = val

        self.wave_reset_btn = QPushButton("  Сбросить волну")
        self.wave_reset_btn.setObjectName("OutlinedButton")
        self.wave_reset_btn.setToolTip(
            "Вернуть заводские параметры волны"
        )
        self.wave_reset_btn.setAccessibleName("Сбросить параметры волны")
        self.wave_reset_btn.setMinimumHeight(48)
        self.wave_reset_btn.clicked.connect(self._reset_wave)
        content.addWidget(self.wave_reset_btn)

        # --- цвет акцента ---
        content.addSpacing(6)
        acc_lbl = QLabel("Цвет акцента")
        acc_lbl.setObjectName("SecondaryLabel")
        content.addWidget(acc_lbl)

        grid = QGridLayout()
        grid.setHorizontalSpacing(SPACE["sm"])
        grid.setVerticalSpacing(SPACE["sm"])
        self._swatches = []
        for i, (name, primary, _on) in enumerate(ACCENTS):
            btn = SwatchButton(primary)
            btn.setToolTip(name)
            btn.setAccessibleName(f"Акцент: {name}")
            btn.clicked.connect(lambda _=False, idx=i: self._pick_accent(idx))
            grid.addWidget(btn, i // 6, i % 6)   # 6 кружков в ряд
            self._swatches.append((btn, primary))
        content.addLayout(grid)

        # --- своя палитра: любой цвет через QColorDialog ---
        self.custom_btn = QPushButton("  Палитра…")
        self.custom_btn.setObjectName("OutlinedButton")
        self.custom_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.custom_btn.setToolTip("Открыть палитру и выбрать любой цвет")
        self.custom_btn.setAccessibleName("Открыть палитру произвольного цвета")
        self.custom_btn.setMinimumHeight(48)
        self.custom_btn.installEventFilter(self)
        self.custom_btn.clicked.connect(self._pick_custom)
        content.addWidget(self.custom_btn)

        content.addStretch(1)

        done = QPushButton("Готово")
        done.setObjectName("PrimaryButton")
        done.clicked.connect(self._apply)
        lay.addWidget(done)

    # ---------------- Размер обложек ----------------
    def _cover_changed(self, value):
        # шаг 8 px: выравниваем либо вручную, либо после drag
        step = 8
        snapped = 48 + round((value - 48) / step) * step
        snapped = max(48, min(112, snapped))
        if snapped != value:
            self.cover_slider.blockSignals(True)
            self.cover_slider.setValue(snapped)
            self.cover_slider.blockSignals(False)
        self.cover_val_lbl.setText(f"{snapped} px")
        if self._on_cover_size:
            self._on_cover_size(snapped)

    # ---------------- Волна ----------------
    def _wave_values(self):
        return {key: slider.value()
                for key, slider in self._wave_sliders.items()}

    def _update_wave_labels(self, values):
        for key, label in self._wave_value_labels.items():
            label.setText(f"{values[key]}{WAVE_SUFFIXES[key]}")

    def _wave_changed(self, *_):
        values = self._wave_values()
        self._update_wave_labels(values)
        if self._on_wave_change:
            self._on_wave_change(values)

    def _reset_wave(self):
        """Сброс всех параметров волны к заводским значениям."""
        for key, slider in self._wave_sliders.items():
            slider.blockSignals(True)
            slider.setValue(WAVE_DEFAULTS[key])
            slider.blockSignals(False)
        self._wave_changed()

    # ---------------- Акцентные кнопки ----------------
    def _accent_buttons_toggled(self, checked):
        # Живое применение: MainWindow сразу обновит кнопки и сохранит настройку.
        if self._on_accent_buttons:
            self._on_accent_buttons(bool(checked))

    # ---------------- Акцент ----------------
    def set_values(self, gapless, remember, accent_idx, accent_hex="",
                   cover_size=72, accent_buttons=True, wave=None):
        self.gapless_cb.setChecked(gapless)
        self.remember_cb.setChecked(remember)
        # blockSignals: программная установка не должна слать сигнал-переключатель
        self.accent_buttons_cb.blockSignals(True)
        self.accent_buttons_cb.setChecked(bool(accent_buttons))
        self.accent_buttons_cb.blockSignals(False)
        self.cover_slider.setValue(max(48, min(112, int(cover_size))))
        wave = normalize_wave_settings(wave)
        for key, slider in self._wave_sliders.items():
            slider.blockSignals(True)
            slider.setValue(wave[key])
            slider.blockSignals(False)
        self._update_wave_labels(wave)
        self._accent_hex = accent_hex or ""
        if self._accent_hex:
            self._accent_idx = -1   # активен свой цвет из палитры
        else:
            self._accent_idx = accent_idx if 0 <= accent_idx < len(ACCENTS) else 0
        self._mark_swatches()

    def _mark_swatches(self):
        """Отрисовать выбор акцента: кольцо + галочка (не только цвет)."""
        for i, (btn, _primary) in enumerate(self._swatches):
            btn.setChecked(i == self._accent_idx)
        # Кнопка палитры показывает выбранный свой цвет и галочку.
        # Когда свой цвет не выбран — работает обычный стиль #TonalButton
        # (включая hover/focus/disabled из QSS).
        if self._accent_hex:
            bg = self._accent_hex
            fg = on_color_for(self._accent_hex)
            edge = (COLORS["primary"] if has_keyboard_focus(self.custom_btn)
                    else COLORS["on_surface"])
            self.custom_btn.setText("\u2713  Палитра…")
            self.custom_btn.setStyleSheet(
                f"background: {bg}; color: {fg}; "
                f"border: 3px solid {edge}; "
                f"border-radius: {SHAPE['large']}px; padding: 10px 18px; "
                f"font-weight: 600;"
            )
        else:
            self.custom_btn.setText("  Палитра…")
            self.custom_btn.setStyleSheet("")

    def _pick_accent(self, idx):
        if idx == self._accent_idx and not self._accent_hex:
            return
        _name, primary, on = ACCENTS[idx]
        set_accent(primary, on)
        refresh_app(QApplication.instance())
        self._accent_idx = idx
        self._accent_hex = ""
        self._mark_swatches()
        if self._on_accent:
            self._on_accent(idx, "")

    def _pick_custom(self):
        """Палитра: выбрать любой цвет для акцента."""
        start = QColor(self._accent_hex) if self._accent_hex else QColor(COLORS["primary"])
        col = QColorDialog.getColor(
            start, self, "Цвет акцента",
            QColorDialog.ColorDialogOption.DontUseNativeDialog,
        )
        if not col.isValid():
            return
        hexv = col.name()   # "#rrggbb"
        set_accent(hexv, on_color_for(hexv))
        refresh_app(QApplication.instance())
        self._accent_idx = -1
        self._accent_hex = hexv
        self._mark_swatches()
        if self._on_accent:
            self._on_accent(-1, hexv)

    def _apply(self):
        if self._on_apply:
            self._on_apply({
                "gapless": self.gapless_cb.isChecked(),
                "remember": self.remember_cb.isChecked(),
                "cover_size": self.cover_slider.value(),
                "accent_buttons": self.accent_buttons_cb.isChecked(),
                "wave": self._wave_values(),
            })
        self.close_drawer()

    # ---------------- Анимация ----------------
    def open_drawer(self):
        self._slide = 0.0
        self._dir = 1
        self.show()
        self.raise_()
        self._place()
        if not motion_enabled():
            self._slide = 1.0
            self._dir = 0
            self._apply_slide()
            return
        self._timer.start()

    def close_drawer(self):
        if self._dir == -1:
            return
        if not motion_enabled():
            self._dir = 0
            self._slide = 0.0
            self.hide()
            return
        self._dir = -1
        self._timer.start()

    def _tick(self):
        self._slide += self._dir * 0.12
        if self._slide >= 1.0:
            self._slide = 1.0
            self._dir = 0
            self._timer.stop()
        elif self._slide <= 0.0:
            self._slide = 0.0
            self._dir = 0
            self._timer.stop()
            self.hide()
            return
        self._apply_slide()

    def _place(self):
        p = self._parent
        self.move(p.mapToGlobal(QPoint(0, 0)))
        self.resize(p.width(), p.height())
        self._apply_slide()

    def _apply_slide(self):
        w, h = self.width(), self.height()
        if w <= 0 or h <= 0:
            return
        panel_w = min(PANEL_W, max(280, w - 32))
        self._scrim.setGeometry(0, 0, w, h)
        self._scrim.setStyleSheet(
            "#Scrim { background: "
            f"{rgba(COLORS['scrim'], 0.58 * self._slide)}; }}"
        )
        x = w - int(panel_w * self._slide)
        self._panel.setGeometry(x, 0, panel_w, h)

    # ---------------- События ----------------
    def eventFilter(self, obj, event):
        t = event.type()
        if obj is self._scrim and t == QEvent.Type.MouseButtonPress:
            self.close_drawer()
            return True
        if obj is self.custom_btn and t in (QEvent.Type.FocusIn,
                                            QEvent.Type.FocusOut,
                                            QEvent.Type.DynamicPropertyChange):
            self._mark_swatches()
        if obj is self._parent and t in (QEvent.Type.Move, QEvent.Type.Resize,
                                         QEvent.Type.Show) and self.isVisible():
            self._place()
        return super().eventFilter(obj, event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.close_drawer()
            return
        super().keyPressEvent(event)
