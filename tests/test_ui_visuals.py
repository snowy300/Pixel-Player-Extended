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

        # Play — скруглённый прямоугольник: радиус 20 < половины высоты 64.
        from theme import build_qss
        qss = build_qss()

        def rule(selector):
            start = qss.index(selector + " {")
            return qss[start:qss.index("}", start)]

        self.assertIn("border-radius: 20px", rule("#FabPlay"))
        self.assertIn("border-radius: 20px", rule("#AccentFab"))

    def test_player_panel_compact_and_md3_surfaces(self):
        """Центральная колонка узкая, элементы собраны в MD3-контейнеры."""
        from theme import COLORS, build_qss
        pp = self.win.player_panel
        self.assertLessEqual(pp.maximumWidth(), 480)
        self.assertGreaterEqual(pp.maximumWidth(), 380)
        self.assertEqual(pp.media_surface.objectName(), "MediaSurface")
        self.assertEqual(pp.progress_surface.objectName(), "ProgressSurface")
        self.assertEqual(pp.control_surface.objectName(), "ControlSurface")

        qss = build_qss()

        def rule(selector):
            start = qss.index(selector + " {")
            return qss[start:qss.index("}", start)]

        self.assertIn(COLORS["surface_container_high"], rule("#MediaSurface"))
        self.assertIn(COLORS["surface_container"], rule("#ProgressSurface"))
        self.assertIn(COLORS["surface_container"], rule("#ControlSurface"))
        self.assertIn("background: transparent", rule("#WaveProgress"))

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
