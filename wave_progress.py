import math

from PySide6.QtCore import Qt, QTimer, Signal, QPointF, QRectF
from PySide6.QtGui import QPainter, QPen, QColor, QPainterPath
from PySide6.QtWidgets import QWidget

from theme import COLORS, has_keyboard_focus
from wave_config import WAVE_DEFAULTS, normalize_wave_settings, phase_step_for_speed


class WaveProgress(QWidget):
    """Прогресс воспроизведения в виде волны (по референсу).

    - Пройденная часть (слева от курсора) — ВОЛНИСТАЯ и ДВИЖЕТСЯ при игре.
    - Непройденная часть (справа) — ВСЕГДА плоская прямая линия.
    - На паузе волна замирает (фаза не двигается).
    - Загрузка (SoundCloud) — волна движется по ВСЕЙ длине.
    - Курсор — вертикальная ПАЛОЧКА вместо кружка.
    - Клик/перетаскивание — перемотка.
    """

    seekRequested = Signal(int)  # ms
    seekStarted = Signal()       # взялся за ползунок (держим)
    seekFinished = Signal()      # отпустил ползунок

    # Значения по умолчанию (по референсу мобильного MD3-плеера):
    # длинная плавная синусоида вместо частой мелкой ряби.
    # Пользователь меняет их в настройках → раздел «Волна».
    WAVELENGTH = float(WAVE_DEFAULTS["wave_length"])
    PEN_WIDTH = float(WAVE_DEFAULTS["wave_width"])
    PHASE_STEP = phase_step_for_speed(WAVE_DEFAULTS["wave_speed"])
    AMPLITUDE = float(WAVE_DEFAULTS["wave_amplitude"])

    def __init__(self, parent=None):
        super().__init__(parent)
        self._value = 0        # ms
        self._duration = 0     # ms
        self._playing = False
        self._loading = False
        self._phase = 0.0      # фаза волны (бегёт при игре/загрузке)
        self._radius = 14      # радиус скругления (совпадает с трек-баром)
        self._dragging = False

        # Настраиваемая геометрия/анимация (см. wave_config.py).
        self._wave = normalize_wave_settings()
        self._wavelength = float(self._wave["wave_length"])
        self._pen_width = float(self._wave["wave_width"])
        self._phase_step = phase_step_for_speed(self._wave["wave_speed"])
        self._amp_target = float(self._wave["wave_amplitude"])
        self._amp = 0.0        # текущая амплитуда (анимируется плавно)

        # Волна рисуется прямо на поверхности прогресс-контейнера.
        self.setObjectName("WaveProgress")
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName("Прогресс воспроизведения")
        self.setAccessibleDescription(
            "Волна прогресса: стрелки влево и вправо перематывают на 5 секунд, "
            "Home и End — в начало и конец")
        self._apply_wave_height()

        self._timer = QTimer(self)
        self._timer.setInterval(33)  # ~30 fps
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    # --------------------------------------------------------------- API ---
    def set_range(self, value: int, duration: int):
        self._value = max(0, value)
        self._duration = max(0, duration)
        self.update()

    def set_playing(self, playing: bool):
        self._playing = bool(playing)
        if playing:
            self._ensure_timer()

    def set_loading(self, loading: bool):
        self._loading = bool(loading)
        if loading:
            self._ensure_timer()

    def set_radius(self, radius: int):
        self._radius = max(0, int(radius))
        self.update()

    def set_wave_settings(self, values=None):
        """Применить параметры волны из настроек (мгновенно, без перезапуска).

        Значения нормализуются по диапазонам из wave_config.py: битый
        settings.json не должен ломать рендер. Перемотка/время/пауза не
        затрагиваются — меняется только внешний вид и скорость фазы.
        """
        self._wave = normalize_wave_settings(values)
        self._wavelength = float(self._wave["wave_length"])
        self._pen_width = float(self._wave["wave_width"])
        self._phase_step = phase_step_for_speed(self._wave["wave_speed"])
        self._amp_target = float(self._wave["wave_amplitude"])
        # Амплитуду ставим сразу, чтобы изменение было видно и на паузе
        # (когда таймер анимации остановлен).
        self._amp = self._amp_target
        self._apply_wave_height()
        if (self._playing or self._loading) and self._phase_step > 0.0:
            self._ensure_timer()
        self.update()

    def _apply_wave_height(self):
        """Высота под текущую амплитуду: без пустот при малой волне.

        Максимальная амплитуда 32 px даёт размах 64 px — виджет растёт
        до ~78 px, поэтому крупная волна не обрезается контейнером.
        Высота фиксируется: QVBoxLayout иначе ориентируется на sizeHint
        и может наложить подписи времени на высокую волну.
        """
        self.setFixedHeight(max(38, int(self._amp_target * 2 + 14)))

    def wave_settings(self):
        """Текущие параметры волны (для тестов/панели настроек)."""
        return dict(self._wave)

    # ------------------------------------------------------------- ticker ---
    def _target_amp(self):
        # Пройденная часть волнистая всегда (и при игре, и на паузе) —
        # при игре она просто двигается, на паузе замирает.
        return self._amp_target

    def _tick(self):
        target = self._target_amp()
        diff = target - self._amp
        if abs(diff) < 0.05:
            self._amp = target
        else:
            self._amp += diff * 0.14

        # При нулевой скорости анимации фаза стоит — таймер не крутим зря.
        moving = (self._playing or self._loading) and self._phase_step > 0.0
        if moving:
            # Фаза плывёт плавно с выбранной скоростью. Ограничиваем её
            # двумя пи (sin периодичен) — без накопления ошибки float.
            self._phase = (self._phase + self._phase_step) % (2.0 * math.pi)

        # Таймер крутится, пока играет/грузится или амплитуда ещё не доехала.
        if not moving and abs(target - self._amp) < 0.05:
            self._timer.stop()
            self.update()
            return
        self.update()

    def _ensure_timer(self):
        if not self._timer.isActive():
            self._timer.start()

    # -------------------------------------------------------------- paint ---
    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)

        w = self.width()
        h = self.height()
        if w < 40 or h < 10:
            p.end()
            return

        # Видимое состояние фокуса только для клавиатурной навигации.
        if has_keyboard_focus(self):
            pen_focus = QPen(QColor(COLORS["primary"]), 2)
            pen_focus.setCapStyle(Qt.RoundCap)
            p.setPen(pen_focus)
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(QRectF(2, 2, w - 4, h - 4), 8, 8)

        mid = h / 2.0
        stick_half = 1.75        # половина ширины палочки-курсора
        stick_len = 9.0          # половина высоты палочки
        pad = 9.0                # поле по краям
        amp = self._amp
        max_amp = min(amp, max(3.0, (h / 2.0 - 3.0)))

        x_min = pad + stick_half
        x_max = w - pad - stick_half
        gap = 3.0  # зазор между волной/линией и палочкой (по референсу)

        # Позиция курсора в координатах виджета.
        if self._duration > 0:
            frac = min(1.0, max(0.0, self._value / self._duration))
        else:
            frac = 0.0
        split_x = x_min + (x_max - x_min) * frac
        split_x = min(max(split_x, x_min), x_max)

        wavelength = self._wavelength

        def wave_y(x: float) -> float:
            return mid + max_amp * math.sin((x / wavelength) * 2.0 * math.pi + self._phase)

        # ---- плоская линия непройденной части (правая) -------------------
        # Начинается ПОСЛЕ палочки с зазором; при пустом прогрессе — от края.
        flat_start = split_x + stick_half + gap
        if split_x <= x_min + 0.5:
            flat_start = x_min
        if not self._loading and flat_start < x_max - 0.5:
            pen_flat = QPen(QColor(COLORS["wave_idle"]), self._pen_width)
            pen_flat.setCapStyle(Qt.RoundCap)
            p.setPen(pen_flat)
            p.drawLine(QPointF(flat_start, mid), QPointF(x_max, mid))

        # ---- волна пройденной части (левая) ------------------------------
        # При загрузке волна идёт по всей длине.
        # Волна заканчивается ДО палочки, с зазором.
        wave_end = x_max if self._loading else (split_x - stick_half - gap)
        if wave_end > x_min + 0.5:
            path = QPainterPath(QPointF(x_min, wave_y(x_min)))
            step = 1.5
            x = x_min
            while x < wave_end:
                x = min(x + step, wave_end)
                path.lineTo(x, wave_y(x))

            accent = QColor(COLORS["primary"])
            pen_wave = QPen(accent, self._pen_width)
            pen_wave.setCapStyle(Qt.RoundCap)
            pen_wave.setJoinStyle(Qt.RoundJoin)
            p.setPen(pen_wave)
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)

        # ---- палочка-курсор на позиции воспроизведения -------------------
        stick_x = min(max(split_x, x_min - stick_half + 1.0), x_max + stick_half - 1.0)
        rect = QRectF(stick_x - stick_half, mid - stick_len,
                      stick_half * 2.0, stick_len * 2.0)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(COLORS["on_surface"]))
        p.drawRoundedRect(rect, stick_half, stick_half)
        p.end()

    # ----------------------------------------------------------- keyboard ---
    def keyPressEvent(self, event):
        """Перемотка с клавиатуры: ←/→ по 5 с, Home/End — края."""
        if self._duration <= 0:
            super().keyPressEvent(event)
            return
        step = 5000
        key = event.key()
        if key == Qt.Key.Key_Left:
            target = self._value - step
        elif key == Qt.Key.Key_Right:
            target = self._value + step
        elif key == Qt.Key.Key_Home:
            target = 0
        elif key == Qt.Key.Key_End:
            target = self._duration
        else:
            super().keyPressEvent(event)
            return
        target = max(0, min(self._duration, target))
        self.seekStarted.emit()
        self.set_value(target)
        self.seekRequested.emit(self._value)
        self.seekFinished.emit()
        event.accept()

    # -------------------------------------------------------------- mouse ---
    def _x_to_ms(self, x: float) -> int:
        w = self.width()
        stick_half = 1.75
        pad = 9.0
        x_min = pad + stick_half
        x_max = w - pad - stick_half
        if x_max <= x_min or self._duration <= 0:
            return 0
        frac = (x - x_min) / (x_max - x_min)
        frac = min(1.0, max(0.0, frac))
        return int(frac * self._duration)

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton or self._duration <= 0:
            return
        self._dragging = True
        self.seekStarted.emit()
        self.set_value(self._x_to_ms(event.position().x()))
        self.seekRequested.emit(self._value)
        self._ensure_timer()

    def mouseMoveEvent(self, event):
        if not self._dragging:
            return
        self.set_value(self._x_to_ms(event.position().x()))
        self.seekRequested.emit(self._value)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self._dragging:
            self._dragging = False
            self.seekFinished.emit()

    def set_value(self, value: int):
        """Прямая установка значения (например, при перемотке мышью)."""
        self._value = max(0, min(int(value), self._duration))
        self.update()
