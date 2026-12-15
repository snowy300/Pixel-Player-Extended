"""Тесты визуальных доработок плеера (offscreen).

Проверяем:
- волна прогресса: геометрия, фаза, загрузка, перемотка с клавиатуры;
- семантику Material 3: токены/контраст, растягиваемую сцену плеера,
  адаптивную колонку, поверхности без «карточек в карточке»;
- состояния и доступность: имена кнопок, размеры целей, фокус,
  переключатели-свитчи, пустое/загрузка/ошибка в списке;
- акцентный стиль кнопки Play и его переключатель в настройках;
- параметры волны, версию/README и установку .desktop-ярлыка.

Запуск: python -m unittest discover -s tests -v
"""

import json
import os
import shutil
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtWidgets import QApplication
    HAVE_QT = True
except Exception:  # pragma: no cover - PySide6 нужен для GUI-тестов
    HAVE_QT = False

LIBRARY = [
    {"id": "1", "file": "/tmp/none1.mp3", "title": "Село",
     "artist": "Artist A", "cover": None, "duration": 1000},
]


class _NoopSignal:
    def connect(self, *args, **kwargs):
        pass


class _NoopHotkeys:
    """Заглушка глобальных медиа-клавиш: в тестах не трогаем систему."""

    def __init__(self, *args, **kwargs):
        self.play_pause = _NoopSignal()
        self.next_track = _NoopSignal()
        self.prev_track = _NoopSignal()

    def stop(self):
        pass


@unittest.skipUnless(HAVE_QT, "не установлен PySide6")
class WaveVisualsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def _make_wave(self):
        from wave_progress import WaveProgress
        w = WaveProgress()
        w._timer.stop()   # управляем тиками вручную
        return w

    def test_wave_geometry_is_longer_and_thicker(self):
        """Волна длиннее (плавная синусоида) и линия толще прежних 46 px / 3 px."""
        from wave_progress import WaveProgress
        self.assertGreaterEqual(WaveProgress.WAVELENGTH, 80.0)
        self.assertGreaterEqual(WaveProgress.PEN_WIDTH, 4.0)
        self.assertLessEqual(WaveProgress.PHASE_STEP, 0.04)

    def test_phase_moves_only_while_playing(self):
        """При игре фаза плывёт медленно, на паузе замирает без рывков."""
        w = self._make_wave()
        w._amp = w._target_amp()   # амплитуда уже установлена
        w.set_playing(False)
        w._tick()
        self.assertEqual(w._phase, 0.0)
        self.assertFalse(w._timer.isActive())

        w.set_playing(True)
        w._tick()
        self.assertAlmostEqual(w._phase, w.PHASE_STEP)
        phase = w._phase
        w.set_playing(False)
        w._tick()
        self.assertAlmostEqual(w._phase, phase)   # на паузе фаза стоит
        w._timer.stop()

    def test_phase_wraps_without_jump(self):
        """Фаза ограничена двумя пи и не растёт бесконечно на долгой игре."""
        w = self._make_wave()
        w._amp = w._target_amp()
        w._phase = 2.0 * 3.141592653589793 - w.PHASE_STEP / 2.0
        w.set_playing(True)
        w._tick()
        self.assertLess(w._phase, 2.0 * 3.141592653589793)
        self.assertGreaterEqual(w._phase, 0.0)
        w._timer.stop()

    def test_custom_wave_settings_apply_instantly(self):
        """Параметры волны применяются сразу (включая паузу) и не ломают перемотку."""
        w = self._make_wave()
        w.set_range(4000, 10000)
        w.set_playing(False)
        w.set_wave_settings({
            "wave_speed": 60, "wave_width": 7,
            "wave_amplitude": 14, "wave_length": 160,
        })
        self.assertAlmostEqual(w._phase_step, 0.06)
        self.assertEqual(w._pen_width, 7.0)
        self.assertEqual(w._amp_target, 14.0)
        self.assertEqual(w._amp, 14.0)   # видно и на паузе, без таймера
        self.assertEqual(w._wavelength, 160.0)
        # Время/позиция/перемотка не затронуты.
        self.assertEqual(w._value, 4000)
        self.assertEqual(w._duration, 10000)
        self.assertEqual(w._x_to_ms(w.width() / 2), w._duration // 2)
        # На паузе фаза стоит.
        w._tick()
        self.assertEqual(w._phase, 0.0)

        # Мусорные значения нормализуются в диапазоны, а не падают.
        w.set_wave_settings({
            "wave_speed": 999, "wave_width": -1,
            "wave_amplitude": "abc", "wave_length": 5,
        })
        self.assertEqual(w._wave, {
            "wave_speed": 150, "wave_width": 1,
            "wave_amplitude": 9, "wave_length": 24,
        })

    def test_extended_wave_ranges_allow_large_slow_wave(self):
        """Расширенные диапазоны: крупная волна, толстый штрих, медленная фаза."""
        w = self._make_wave()
        w.set_wave_settings({
            "wave_speed": 1, "wave_width": 14,
            "wave_amplitude": 32, "wave_length": 640,
        })
        self.assertAlmostEqual(w._phase_step, 0.001)
        self.assertEqual(w._pen_width, 14.0)
        self.assertEqual(w._amp_target, 32.0)
        self.assertEqual(w._wavelength, 640.0)
        # Высота виджета растёт под амплитуду — волна не обрезается.
        self.assertGreaterEqual(w.minimumHeight(), 64)


    def test_wave_keyboard_seek_and_focus(self):
        """Волна доступна с клавиатуры: ←/→ по 5 с, Home/End — края."""
        from PySide6.QtCore import Qt, QEvent
        from PySide6.QtGui import QKeyEvent
        w = self._make_wave()
        from theme import COLORS
        self.assertEqual(w.focusPolicy(), Qt.FocusPolicy.StrongFocus)
        self.assertTrue(w.accessibleName())
        self.assertIn("волн", w.accessibleDescription().lower())

        w.set_range(20000, 100000)
        requests, started, finished = [], [], []
        w.seekRequested.connect(requests.append)
        w.seekStarted.connect(lambda: started.append(1))
        w.seekFinished.connect(lambda: finished.append(1))

        def press(key):
            w.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, key,
                                      Qt.KeyboardModifier.NoModifier))

        press(Qt.Key.Key_Right)
        self.assertEqual(w._value, 25000)
        self.assertEqual(requests[-1], 25000)
        self.assertTrue(started and finished)
        press(Qt.Key.Key_Left)
        self.assertEqual(w._value, 20000)
        press(Qt.Key.Key_Home)
        self.assertEqual(w._value, 0)
        press(Qt.Key.Key_End)
        self.assertEqual(w._value, 100000)
        # Ручной рендер с фокусом не падает (волна + кольцо фокуса).
        w.resize(320, 38)
        pm = w.grab()
        self.assertFalse(pm.isNull())
        self.assertEqual(COLORS["on_surface"], "#EDEBF4")


@unittest.skipUnless(HAVE_QT, "не установлен PySide6")
class AccentButtonsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self._old_home = os.environ.get("HOME")
        self.home = tempfile.mkdtemp(prefix="pp-visual-test-")
        os.environ["HOME"] = self.home
        base = Path(self.home) / ".music_player"
        base.mkdir(parents=True)
        (base / "library.json").write_text(
            json.dumps(LIBRARY, ensure_ascii=False), encoding="utf-8"
        )

        import main as m
        self.m = m
        self._patches = [
            mock.patch.object(m, "MPRIS", None),
            mock.patch.object(m, "SMTC", None),
            mock.patch.object(m, "GlobalMediaKeys", _NoopHotkeys),
        ]
        for p in self._patches:
            p.start()
        self.win = m.MainWindow()

    def tearDown(self):
        if getattr(self.win, "_drawer", None) is not None:
            self.win._drawer._timer.stop()
            self.win._drawer.close()
        self.win.close()
        self.win.deleteLater()
        self.app.processEvents()
        for p in reversed(self._patches):
            p.stop()
        if self._old_home is None:
            os.environ.pop("HOME", None)
        else:
            os.environ["HOME"] = self._old_home

    def test_accent_style_enabled_by_default(self):
        """По умолчанию акцентом выделена только Play; остальные вторичны."""
        self.assertTrue(self.win.accent_buttons)
        pp = self.win.player_panel
        self.assertEqual(pp.play_btn.objectName(), "AccentFab")
        self.assertEqual(pp.prev_btn.objectName(), "TonalIconButton")
        self.assertEqual(pp.next_btn.objectName(), "TonalIconButton")
        # shuffle/repeat — toggle-кнопки; выключены, пока режим не включён.
        self.assertEqual(pp.shuffle_btn.objectName(), "IconButton")
        self.assertEqual(pp.repeat_btn.objectName(), "IconButton")
        self.assertTrue(pp.shuffle_btn.isCheckable())
        self.assertTrue(pp.repeat_btn.isCheckable())

    def test_disable_returns_standard_buttons(self):
        """Выключение опции возвращает вторичные кнопки, сохраняя активные."""
        pp = self.win.player_panel
        pp.set_shuffle(True)
        pp.set_repeat(True)
        self.assertEqual(pp.shuffle_btn.objectName(), "IconButtonActive")
        self.assertTrue(pp.shuffle_btn.isChecked())

        self.win._apply_settings({
            "gapless": self.win.gapless,
            "remember": self.win.remember,
            "cover_size": self.win.cover_size,
            "accent_buttons": False,
        })

        self.assertFalse(self.win.accent_buttons)
        self.assertFalse(self.win.settings.get("accent_buttons"))
        self.assertEqual(pp.play_btn.objectName(), "FabPlay")
        self.assertEqual(pp.prev_btn.objectName(), "IconButton")
        self.assertEqual(pp.next_btn.objectName(), "IconButton")
        self.assertEqual(pp.shuffle_btn.objectName(), "IconButtonActive")
        self.assertEqual(pp.repeat_btn.objectName(), "IconButtonActive")
        self.assertTrue(pp.shuffle_btn.isChecked())
        self.assertTrue(pp.repeat_btn.isChecked())

    def test_control_buttons_uniform_and_compact(self):
        """Все кнопки 56 px, Play 64 px, отступ плотный, форма — не круг."""
        pp = self.win.player_panel
        for btn in (pp.shuffle_btn, pp.prev_btn, pp.next_btn, pp.repeat_btn):
            self.assertEqual((btn.width(), btn.height()), (56, 56))
        self.assertEqual((pp.play_btn.width(), pp.play_btn.height()), (64, 64))

        # отступ в ряду управления (ищем layout с кнопкой shuffle)
        ctrl = None
        root = pp.control_surface.layout()
        for i in range(root.count()):
            lay = root.itemAt(i).layout()
            if lay is not None and lay.indexOf(pp.shuffle_btn) != -1:
                ctrl = lay
                break
        self.assertIsNotNone(ctrl)
        self.assertEqual(ctrl.spacing(), 8)

        # Play — скруглённый прямоугольник по шкале форм M3 (large=16):
        # радиус 16 < половины высоты 64, это не круг и не «пилюля».
        from theme import SHAPE, build_qss
        qss = build_qss()

        def rule(selector):
            start = qss.index(selector + " {")
            return qss[start:qss.index("}", start)]

        for selector in ("#FabPlay", "#AccentFab"):
            self.assertIn(f"border-radius: {SHAPE['large']}px",
                          rule(selector))
            self.assertLess(SHAPE["large"], 32)

    def test_player_panel_compact_and_md3_surfaces(self):
        """Колонка читаемой ширины на чистой сцене, без карточек-в-карточке."""
        from theme import COLORS, build_qss
        pp = self.win.player_panel
        self.assertLessEqual(pp.maximumWidth(), 480)
        self.assertGreaterEqual(pp.maximumWidth(), 380)
        self.assertEqual(pp.media_surface.objectName(), "MediaSurface")
        self.assertEqual(pp.progress_surface.objectName(), "ProgressSurface")
        self.assertEqual(pp.control_surface.objectName(), "ControlSurface")
        self.assertEqual(self.win.player_stage.objectName(), "PlayerStage")
        self.assertEqual(self.win.side_panel.objectName(), "SidePanel")
        self.assertEqual(self.win.player_stage.layout().itemAt(0).spacerItem().geometry().width() >= 0, True)

        qss = build_qss()

        def rule(selector):
            start = qss.index(selector + " {")
            return qss[start:qss.index("}", start)]

        # Сцена прозрачна (чистый фон окна), секции прозрачны, док — один слой.
        self.assertIn("background: transparent", rule("#PlayerStage"))
        self.assertNotIn(COLORS["surface_container_low"], rule("#PlayerStage"))
        self.assertIn(COLORS["surface_container"], rule("#DockSurface"))
        self.assertIn(COLORS["surface_container_low"], rule("#SidePanel"))
        group = qss[qss.index(
            "#MediaSurface, #ProgressSurface, #ControlSurface {"):]
        group = group[:group.index("}")]
        self.assertIn("background: transparent", group)
        self.assertIn("background: transparent", rule("#WaveProgress"))
        self.assertIn("border-radius: 0", rule("#TopBar"))

    def test_side_panel_actions_are_quiet_and_balanced(self):
        """Нижние действия справа не спорят с поиском и списком."""
        sp = self.win.side_panel
        self.assertEqual(sp.add_btn.objectName(), "TonalButton")
        self.assertEqual(sp.settings_btn.objectName(), "TextButton")
        # В боковой колонке нет яркой filled-кнопки и лишней обводки.
        self.assertNotEqual(sp.add_btn.objectName(), "PrimaryButton")
        self.assertNotEqual(sp.settings_btn.objectName(), "OutlinedButton")
        self.assertGreaterEqual(sp.add_btn.minimumHeight(), 48)
        self.assertGreaterEqual(sp.settings_btn.minimumHeight(), 48)

    def test_focus_ring_only_after_keyboard_navigation(self):
        """Клик мышью не оставляет focus ring; Tab/стрелки — включают."""
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        from theme import (
            install_keyboard_focus, has_keyboard_focus, FOCUS_PROPERTY,
        )
        install_keyboard_focus(self.app)
        self.win.show()
        self.app.processEvents()
        pp = self.win.player_panel
        sp = self.win.side_panel

        # Клик мышью по кнопке: фокус есть, но обводка не показывается.
        QTest.mouseClick(pp.shuffle_btn, Qt.MouseButton.LeftButton)
        self.app.processEvents()
        self.assertTrue(pp.shuffle_btn.hasFocus())
        self.assertFalse(has_keyboard_focus(pp.shuffle_btn))

        # Фокус по Tab/фокус-навигации: обводка включается.
        pp.next_btn.setFocus(Qt.FocusReason.TabFocusReason)
        self.app.processEvents()
        self.assertTrue(has_keyboard_focus(pp.next_btn))
        self.assertIs(pp.next_btn.property(FOCUS_PROPERTY), True)

        # Клик по другому элементу гасит старую рамку и не включает новую.
        QTest.mouseClick(pp.vol_btn, Qt.MouseButton.LeftButton)
        self.app.processEvents()
        self.assertFalse(has_keyboard_focus(pp.next_btn))
        self.assertFalse(has_keyboard_focus(pp.vol_btn))

        # Клик в поиск без рамки; стрелка (клавиатурная навигация) — с рамкой.
        QTest.mouseClick(sp.search_edit, Qt.MouseButton.LeftButton)
        self.app.processEvents()
        self.assertTrue(sp.search_edit.hasFocus())
        self.assertFalse(has_keyboard_focus(sp.search_edit))
        QTest.keyClick(sp.search_edit, Qt.Key.Key_Right)
        self.app.processEvents()
        self.assertTrue(has_keyboard_focus(sp.search_edit))

        # Переход по сегментам с клавиатуры тоже показывает фокус.
        sp.seg_lib.setFocus(Qt.FocusReason.TabFocusReason)
        self.app.processEvents()
        self.assertTrue(has_keyboard_focus(sp.seg_lib))

    def test_adaptive_stage_stretches_and_centers_player(self):
        """Сцена занимает всю ширину тела, колонка центрирована и адаптивна."""
        self.win.show()
        pp = self.win.player_panel
        side = self.win.side_panel
        stage = self.win.player_stage
        from PySide6.QtCore import QPoint
        for w, h in ((900, 760), (1180, 860), (1500, 900)):
            self.win.resize(w, h)
            self.app.processEvents()
            st, sd = stage.geometry(), side.geometry()
            self.assertEqual(st.x(), 16)
            self.assertAlmostEqual(st.right(), sd.x() - 12, delta=2)
            self.assertGreaterEqual(sd.width(), 300)
            self.assertLessEqual(sd.width(), 380)
            self.assertGreaterEqual(pp.width(), 380)
            self.assertLessEqual(pp.width(), 480)
            # контент центрирован внутри сцены, а не прижат к краю
            self.assertAlmostEqual(pp.x() + pp.width() / 2,
                                   st.width() / 2, delta=3)
            # слои выровнены по одной высоте, тёмных полей снизу нет
            self.assertEqual(st.height(), sd.height())
            self.assertGreater(st.height(), 600)
            top = stage.mapTo(self.win, QPoint(0, 0)).y()
            self.assertGreaterEqual(top, self.win.top_bar.height() + 16)
            self.assertGreaterEqual(top + st.height(), h - 16 - 2)

        before = stage.width()
        with mock.patch.object(self.m, "motion_enabled", return_value=False):
            self.win._toggle_side()
        self.app.processEvents()
        self.assertFalse(side.isVisible())
        self.assertGreater(stage.width(), before)
        self.assertAlmostEqual(stage.geometry().right(),
                               self.win.width() - 16, delta=2)

    def test_accessible_names_and_target_sizes(self):
        """Иконочные кнопки имеют имена/подсказки и цели не меньше 48 px."""
        from PySide6.QtCore import Qt
        pp = self.win.player_panel
        sp = self.win.side_panel
        tb = self.win.top_bar
        for btn in (tb.menu_btn, pp.shuffle_btn, pp.prev_btn, pp.play_btn,
                    pp.next_btn, pp.repeat_btn, pp.vol_btn,
                    sp.add_btn, sp.settings_btn, sp.seg_lib, sp.seg_sc,
                    sp.retry_btn):
            self.assertTrue(btn.accessibleName().strip(), btn.objectName())
            self.assertTrue(btn.toolTip().strip(), btn.objectName())
        for btn in (tb.menu_btn, pp.shuffle_btn, pp.prev_btn, pp.play_btn,
                    pp.next_btn, pp.repeat_btn, pp.vol_btn):
            self.assertGreaterEqual(btn.width(), 48)
            self.assertGreaterEqual(btn.height(), 48)
        self.assertEqual((pp.play_btn.width(), pp.play_btn.height()),
                         (64, 64))
        self.assertGreaterEqual(sp.add_btn.minimumHeight(), 48)
        self.assertGreaterEqual(sp.settings_btn.minimumHeight(), 48)

        self.assertTrue(sp.search_edit.accessibleName())
        self.assertTrue(sp.listw.accessibleName())
        self.assertTrue(sp.sc_progress.accessibleName())
        self.assertTrue(pp.progress.accessibleName())
        self.assertEqual(pp.progress.focusPolicy(),
                         Qt.FocusPolicy.StrongFocus)
        self.assertTrue(pp.vol_slider.accessibleName())
        self.assertEqual(pp.vol_btn.accessibleName(),
                         pp.vol_btn.toolTip())

    def test_m3_switches_and_swatches_in_drawer(self):
        """Живые настройки — M3-свитчи; кружки акцента доступны с клавиатуры."""
        from drawer import SwitchCheckBox, SwatchButton
        self.win._open_settings()
        dr = self.win._drawer
        for cb in (dr.gapless_cb, dr.remember_cb, dr.accent_buttons_cb):
            self.assertIsInstance(cb, SwitchCheckBox)
            self.assertGreaterEqual(cb.sizeHint().height(), 48)
            self.assertTrue(cb.accessibleName())
            self.assertFalse(cb.grab().isNull())
        for slider in (dr.cover_slider, *dr._wave_sliders.values()):
            self.assertTrue(slider.accessibleName())
        for btn, _primary in dr._swatches:
            self.assertIsInstance(btn, SwatchButton)
            self.assertTrue(btn.accessibleName())
            self.assertEqual((btn.width(), btn.height()), (48, 48))
        self.assertTrue(dr.wave_reset_btn.accessibleName())
        self.assertTrue(dr.custom_btn.accessibleName())
        self.assertEqual(dr.wave_reset_btn.objectName(), "OutlinedButton")
        self.assertEqual(dr.custom_btn.objectName(), "OutlinedButton")
        self.assertEqual(self.win.side_panel.settings_btn.objectName(),
                         "TextButton")
        self.assertTrue(dr._panel.maximumWidth() <= 400)

    def test_empty_loading_and_error_states(self):
        """Загрузка, ошибка и пустые списки показывают явные состояния."""
        sp = self.win.side_panel
        pp = self.win.player_panel
        lw = sp.listw
        self.win._set_sc_mode(True)
        self.win._sc_loading = True
        self.win._sc_error = None
        self.win._render_sc_list()
        self.app.processEvents()
        self.assertFalse(sp.sc_progress.isHidden())
        self.assertTrue(sp.retry_btn.isHidden())
        w = lw.itemWidget(lw.item(0))
        self.assertIsNotNone(w)
        self.assertEqual(w.objectName(), "ListHint")
        self.assertIn("Ищем", w.text())

        self.win._sc_loading = False
        self.win._sc_error = "нет сети"
        self.win._render_sc_list()
        self.app.processEvents()
        self.assertFalse(sp.retry_btn.isHidden())
        self.assertTrue(sp.sc_progress.isHidden())
        w = lw.itemWidget(lw.item(0))
        self.assertEqual(w.objectName(), "ListHintError")
        self.assertIn("нет сети", w.text())
        self.assertIn("Ошибка", w.text())

        self.win._sc_error = None
        self.win._filter = "abc"
        self.win._queries[True] = "abc"
        self.win._sc_results = []
        self.win._render_sc_list()
        self.app.processEvents()
        self.assertTrue(sp.retry_btn.isHidden())
        w = lw.itemWidget(lw.item(0))
        self.assertIn("Ничего не найдено", w.text())

        self.win._set_sc_mode(False)
        self.win.library.tracks.clear()
        self.win._refresh_list()
        self.app.processEvents()
        w = lw.itemWidget(lw.item(0))
        self.assertIsNotNone(w)
        self.assertIn("Библиотека пуста", w.text())
        self.assertEqual(sp.count_lbl.text(), "0")
        self.assertFalse(pp.play_btn.isEnabled())
        self.assertFalse(pp.next_btn.isEnabled())

    def test_large_wave_does_not_overlap_time_labels(self):
        """Высокая волна расширяет контейнер, а не наезжает на время."""
        self.win.resize(1180, 860)
        self.win.show()
        self.app.processEvents()
        pp = self.win.player_panel
        pp.set_wave_settings({
            "wave_speed": 1, "wave_width": 14,
            "wave_amplitude": 32, "wave_length": 640,
        })
        self.app.processEvents()
        self.assertGreaterEqual(pp.progress.height(), 78)
        self.assertGreater(pp.progress_surface.height(), pp.progress.height())
        self.assertGreater(pp.cur_time.y(), pp.progress.geometry().bottom())
        self.assertGreater(pp.total_time.y(), pp.progress.geometry().bottom())

    def test_drawer_checkbox_applies_immediately(self):
        """Свитч в настройках переключает стиль сразу, без «Готово»."""
        self.win._open_settings()
        dr = self.win._drawer
        self.assertTrue(dr.accent_buttons_cb.isChecked())

        dr.accent_buttons_cb.setChecked(False)
        self.assertFalse(self.win.accent_buttons)
        self.assertEqual(self.win.player_panel.play_btn.objectName(), "FabPlay")
        # настройка уже сохранена на диск (а не только в памяти)
        saved = json.loads(
            (Path(self.home) / ".music_player" / "settings.json")
            .read_text(encoding="utf-8")
        )
        self.assertFalse(saved["accent_buttons"])

        dr.accent_buttons_cb.setChecked(True)
        self.assertTrue(self.win.accent_buttons)
        self.assertEqual(self.win.player_panel.play_btn.objectName(), "AccentFab")

    def test_wave_drawer_live_apply_reset_and_persist(self):
        """Ползунки «Волны» меняют рендер сразу, сохраняются и сбрасываются."""
        self.win._open_settings()
        dr = self.win._drawer
        progress = self.win.player_panel.progress

        # значения по умолчанию
        self.assertEqual(dr._wave_sliders["wave_speed"].value(), 30)
        self.assertEqual(dr._wave_sliders["wave_width"].value(), 4)
        self.assertEqual(dr._wave_sliders["wave_amplitude"].value(), 9)
        self.assertEqual(dr._wave_sliders["wave_length"].value(), 96)

        # живое изменение — без «Готово»
        dr._wave_sliders["wave_speed"].setValue(60)
        dr._wave_sliders["wave_width"].setValue(7)
        dr._wave_sliders["wave_amplitude"].setValue(14)
        dr._wave_sliders["wave_length"].setValue(160)

        self.assertAlmostEqual(progress._phase_step, 0.06)
        self.assertEqual(progress._pen_width, 7.0)
        self.assertEqual(progress._amp_target, 14.0)
        self.assertEqual(progress._wavelength, 160.0)
        self.assertEqual(dr._wave_value_labels["wave_speed"].text(), "60 %")
        self.assertEqual(dr._wave_value_labels["wave_length"].text(), "160 px")

        saved = json.loads(
            (Path(self.home) / ".music_player" / "settings.json")
            .read_text(encoding="utf-8")
        )
        self.assertEqual(saved["wave_speed"], 60)
        self.assertEqual(saved["wave_width"], 7)
        self.assertEqual(saved["wave_amplitude"], 14)
        self.assertEqual(saved["wave_length"], 160)

        # сброс к дефолту — сразу и с сохранением
        dr.wave_reset_btn.click()
        self.assertEqual(dr._wave_sliders["wave_speed"].value(), 30)
        self.assertEqual(progress._phase_step, 0.03)
        self.assertEqual(progress._pen_width, 4.0)
        saved = json.loads(
            (Path(self.home) / ".music_player" / "settings.json")
            .read_text(encoding="utf-8")
        )
        self.assertEqual(saved["wave_length"], 96)

    def test_wave_settings_loaded_at_startup(self):
        """Сохранённые параметры читаются при старте и применяются к волне."""
        self.win.close()
        self.win.deleteLater()
        self.app.processEvents()
        (Path(self.home) / ".music_player" / "settings.json").write_text(
            json.dumps({
                "wave_speed": 50, "wave_width": 6,
                "wave_amplitude": 12, "wave_length": 140,
                "volume": 40,
            }),
            encoding="utf-8",
        )
        from settings import SettingsStore
        self.win = self.m.MainWindow(SettingsStore())
        self.assertEqual(self.win.wave_settings, {
            "wave_speed": 50, "wave_width": 6,
            "wave_amplitude": 12, "wave_length": 140,
        })
        p = self.win.player_panel.progress
        self.assertAlmostEqual(p._phase_step, 0.05)
        self.assertEqual(p._pen_width, 6.0)
        self.assertEqual(p._amp, 12.0)
        self.assertEqual(p._wavelength, 140.0)


class WaveConfigAndVersionTest(unittest.TestCase):
    """Чистые проверки конфига волны и версии проекта (без Qt)."""

    @unittest.skipUnless(HAVE_QT, "не установлен PySide6")
    def test_settings_defaults_include_wave(self):
        from settings import DEFAULTS
        from wave_config import WAVE_DEFAULTS
        for key, value in WAVE_DEFAULTS.items():
            self.assertEqual(DEFAULTS[key], value)

    def test_wave_normalization_and_phase_mapping(self):
        from wave_config import (
            WAVE_DEFAULTS, normalize_wave_settings, phase_step_for_speed,
        )
        self.assertEqual(normalize_wave_settings(), WAVE_DEFAULTS)
        self.assertEqual(
            normalize_wave_settings({
                "wave_speed": "150", "wave_width": 0,
                "wave_amplitude": None, "wave_length": -20,
            }),
            {"wave_speed": 150, "wave_width": 1,
             "wave_amplitude": 9, "wave_length": 24},
        )
        self.assertAlmostEqual(phase_step_for_speed(0), 0.0)
        self.assertAlmostEqual(phase_step_for_speed(1), 0.001)
        self.assertAlmostEqual(phase_step_for_speed(30), 0.03)
        self.assertAlmostEqual(phase_step_for_speed(100), 0.1)
        self.assertAlmostEqual(phase_step_for_speed(150), 0.15)

    def test_wave_ranges_extended_with_stable_defaults(self):
        """Диапазоны расширены, а дефолты 1.1.0 не изменились (совместимость)."""
        from wave_config import WAVE_DEFAULTS, WAVE_RANGES, WAVE_STEPS
        self.assertEqual(WAVE_DEFAULTS, {
            "wave_speed": 30, "wave_width": 4,
            "wave_amplitude": 9, "wave_length": 96,
        })
        self.assertGreaterEqual(WAVE_RANGES["wave_length"][1], 640)
        self.assertLessEqual(WAVE_RANGES["wave_length"][0], 40)
        self.assertGreaterEqual(WAVE_RANGES["wave_amplitude"][1], 32)
        self.assertGreaterEqual(WAVE_RANGES["wave_width"][1], 16)
        self.assertGreaterEqual(WAVE_RANGES["wave_speed"][1], 150)
        self.assertEqual(WAVE_STEPS["wave_speed"], 1)
        self.assertEqual(WAVE_STEPS["wave_width"], 1)
        self.assertEqual(WAVE_STEPS["wave_amplitude"], 1)
        self.assertLessEqual(WAVE_STEPS["wave_length"], 8)

    def test_version_format_and_readme(self):
        import re
        from version import __version__
        self.assertRegex(__version__, r"^1\.\d+\.\d+$")
        readme = (REPO / "README.md").read_text(encoding="utf-8")
        self.assertIn(f"Version {__version__}", readme)


class M3TokensTest(unittest.TestCase):
    """Чистые проверки семантических токенов M3 (без Qt-окна)."""

    def test_contrast_pairs_meet_wcag(self):
        import theme
        c = theme.COLORS
        for a, b in (
            ("on_surface", "surface"),
            ("on_surface", "surface_container_low"),
            ("on_surface_variant", "surface"),
            ("on_surface_variant", "surface_container"),
            ("primary", "surface"),
            ("on_primary", "primary"),
            ("on_secondary_container", "secondary_container"),
            ("on_primary_container", "primary_container"),
            ("on_tertiary_container", "tertiary_container"),
            ("on_surface", "surface_container_high"),
            ("error", "surface"),
            ("on_error_container", "error_container"),
            ("disabled_text", "disabled_container"),
        ):
            self.assertGreaterEqual(theme.contrast_ratio(c[a], c[b]), 4.5,
                                    f"{a} на {b}")
        for name, primary, on in theme.ACCENTS:
            self.assertGreaterEqual(theme.contrast_ratio(primary, on), 4.5,
                                    name)
            self.assertGreaterEqual(
                theme.contrast_ratio(primary, c["surface"]), 3.0, name)

    def test_semantic_roles_and_scales_exist(self):
        import theme
        for role in ("surface", "surface_container_low",
                     "surface_container", "surface_container_high",
                     "surface_container_highest", "on_surface",
                     "on_surface_variant", "outline", "outline_variant",
                     "primary", "on_primary", "primary_container",
                     "secondary_container", "tertiary", "on_tertiary",
                     "tertiary_container", "on_tertiary_container",
                     "error", "error_container", "disabled_text"):
            self.assertIn(role, theme.COLORS)
        self.assertEqual(
            [theme.SHAPE[k] for k in ("extra_small", "small", "medium",
                                      "large", "extra_large")],
            [4, 8, 12, 16, 28])
        self.assertIn("headline_small", theme.TYPE)
        self.assertIn("body_medium", theme.TYPE)
        self.assertIn("label_large", theme.TYPE)
        self.assertTrue(theme.motion_enabled())

    def test_no_raw_hex_outside_theme(self):
        """Сырые hex-цвета допустимы только в theme.py (семантические роли)."""
        import re
        root = Path(__file__).resolve().parents[1]
        bad = []
        for path in sorted(root.glob("*.py")):
            if path.name == "theme.py":
                continue
            text = path.read_text(encoding="utf-8")
            if re.search(r"#[0-9A-Fa-f]{6}", text):
                bad.append(path.name)
        self.assertEqual(bad, [])

    def test_focus_rules_require_keyboard_property(self):
        """Все :focus-правила QSS требуют клавиатурный фокус, а не клик."""
        import re
        from theme import build_qss, FOCUS_PROPERTY
        qss = build_qss()
        bare = [
            line.strip() for line in qss.splitlines()
            if ":focus" in line and FOCUS_PROPERTY not in line
        ]
        self.assertEqual(bare, [])
        self.assertIn(f'[{FOCUS_PROPERTY}="true"]:focus', qss)


REPO = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which("bash") and shutil.which("install"),
                     "нужны bash и coreutils install")
class DesktopShortcutTest(unittest.TestCase):
    """Ярлык для wofi: install.sh ставит абсолютный Exec и сбрасывает кэш."""

    def test_install_bakes_absolute_exec_and_resets_wofi_cache(self):
        root = Path(tempfile.mkdtemp(prefix="pp-install-test-"))
        self.addCleanup(shutil.rmtree, root, True)

        # Минимальное дерево репозитория, нужное install.sh.
        (root / "packaging/linux").mkdir(parents=True)
        (root / "assets").mkdir()
        (root / "dist/linux").mkdir(parents=True)
        shutil.copy(REPO / "packaging/linux/install.sh",
                    root / "packaging/linux/install.sh")
        shutil.copy(REPO / "packaging/linux/pixelplayer.desktop",
                    root / "packaging/linux/pixelplayer.desktop")
        shutil.copy(REPO / "assets/pixel_player.png",
                    root / "assets/pixel_player.png")
        dummy = root / "dist/linux/pixelplayer"
        dummy.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        dummy.chmod(0o755)

        home = root / "home"
        prefix = root / "prefix"
        app_dir = prefix / "share/applications"
        app_dir.mkdir(parents=True)
        # старый дубль ярлыка и устаревший кэш wofi — должны исчезнуть
        (app_dir / "PixelPlayer.desktop").write_text(
            "[Desktop Entry]\n", encoding="utf-8")
        cache = home / ".cache"
        cache.mkdir(parents=True)
        (cache / "wofi-drun").write_text("stale\n", encoding="utf-8")

        env = dict(os.environ, HOME=str(home), PREFIX=str(prefix))
        env.pop("XDG_CACHE_HOME", None)
        res = subprocess.run(
            ["bash", str(root / "packaging/linux/install.sh")],
            cwd=root, env=env, capture_output=True, text=True,
        )
        self.assertEqual(res.returncode, 0, res.stderr)

        desktop = (app_dir / "pixelplayer.desktop").read_text(encoding="utf-8")
        bin_path = prefix / "bin/pixelplayer"
        self.assertIn(f'Exec="{bin_path}" %U', desktop)
        self.assertIn("Icon=pixelplayer", desktop)
        self.assertIn("StartupWMClass=pixelplayer", desktop)
        self.assertFalse((app_dir / "PixelPlayer.desktop").exists())
        self.assertFalse((cache / "wofi-drun").exists())
        self.assertTrue(bin_path.stat().st_mode & stat.S_IXUSR)
        self.assertTrue(
            (prefix / "share/icons/hicolor/256x256/apps/pixelplayer.png").exists()
        )
        if shutil.which("desktop-file-validate"):
            check = subprocess.run(
                ["desktop-file-validate", str(app_dir / "pixelplayer.desktop")],
                capture_output=True, text=True,
            )
            self.assertEqual(check.returncode, 0, check.stderr)


if __name__ == "__main__":
    unittest.main()
