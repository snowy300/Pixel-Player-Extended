"""Тесты визуальных доработок плеера (offscreen).

Проверяем:
- волна прогресса: длинная волна, толще штрих, медленная фаза,
  на паузе фаза не двигается;
- акцентный стиль кнопок управления и его переключатель в настройках
  (живое применение + возврат к стандартным кнопкам).

Запуск: python -m unittest discover -s tests -v
"""

import json
import os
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
        """По умолчанию кнопки управления залиты акцентом."""
        self.assertTrue(self.win.accent_buttons)
        pp = self.win.player_panel
        self.assertEqual(pp.play_btn.objectName(), "AccentFab")
        self.assertEqual(pp.prev_btn.objectName(), "AccentButton")
        self.assertEqual(pp.next_btn.objectName(), "AccentButton")
        self.assertEqual(pp.shuffle_btn.objectName(), "AccentButton")
        self.assertEqual(pp.repeat_btn.objectName(), "AccentButton")

    def test_disable_returns_standard_buttons(self):
        """Выключение опции возвращает стандартные кнопки, сохраняя активные."""
        pp = self.win.player_panel
        pp.set_shuffle(True)
        pp.set_repeat(True)
        self.assertEqual(pp.shuffle_btn.objectName(), "AccentButtonActive")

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
        self.assertEqual(pp.shuffle_btn.objectName(), "IconButtonActive")
        self.assertEqual(pp.repeat_btn.objectName(), "IconButtonActive")

    def test_drawer_checkbox_applies_immediately(self):
        """Галочка в настройках переключает стиль сразу, без «Готово»."""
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


if __name__ == "__main__":
    unittest.main()
