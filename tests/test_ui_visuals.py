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
        root = pp.layout()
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
