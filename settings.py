import json
from pathlib import Path

from wave_config import WAVE_DEFAULTS

DEFAULTS = {
    "accent": 0,
    "accent_hex": "",   # свой цвет из палитры ("" = используется пресет)
    "gapless": True,
    "remember": True,
    "accent_buttons": True,   # акцентная заливка кнопок управления плеером
    "volume": 70,
    "cover_size": 72,   # размер обложек в списке треков (px)
    # Параметры MD3-волны прогресс-бара (раздел «Волна» в настройках).
    **WAVE_DEFAULTS,
}


class SettingsStore:
    """Хранение настроек плеера в JSON."""

    def __init__(self, path=None):
        self.path = Path(path) if path else (Path.home() / ".music_player" / "settings.json")
        self.data = dict(DEFAULTS)
        self.load()

    def load(self):
        try:
            if self.path.exists():
                with open(self.path, encoding="utf-8") as f:
                    saved = json.load(f)
                if isinstance(saved, dict):
                    self.data.update(saved)
        except Exception:
            pass

    def save(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def get(self, key):
        return self.data.get(key, DEFAULTS.get(key))

    def set(self, key, value, save=True):
        self.data[key] = value
        if save:
            self.save()
