"""Параметры MD3-волны прогресс-бара.

Модуль без зависимостей от Qt — его используют настройки (settings.py),
рендерер волны (wave_progress.py) и панель настроек (drawer.py).
"""

# Значения по умолчанию (они же используются, если в settings.json
# параметров волны ещё нет).
WAVE_DEFAULTS = {
    "wave_speed": 30,       # скорость фазы, 0..150 % (30 → 0.03 рад/тик)
    "wave_width": 4,        # толщина линии, 1..16 px
    "wave_amplitude": 9,    # амплитуда волны, 0..32 px (размах 2*amp)
    "wave_length": 96,      # длина волны по X, 24..800 px
}

# Допустимые диапазоны для ползунков и нормализации значений из конфига.
# Диапазоны расширены: крупная плавная синусоида (длина до 800 px),
# высокая волна (амплитуда до 32 px), толстый штрих и очень медленная
# фаза (шаг 1 %). Старые значения 1.1.0 остаются в пределах диапазонов.
WAVE_RANGES = {
    "wave_speed": (0, 150),
    "wave_width": (1, 16),
    "wave_amplitude": (0, 32),
    "wave_length": (24, 800),
}

# Шаг ползунка для каждого параметра: 1 для плавной точной настройки,
# 8 px для длины волны (крупные шаги без потери плавности).
WAVE_STEPS = {
    "wave_speed": 1,
    "wave_width": 1,
    "wave_amplitude": 1,
    "wave_length": 8,
}

# Человекочитаемые подписи для панели настроек.
WAVE_LABELS = {
    "wave_speed": "Скорость анимации",
    "wave_width": "Толщина линии",
    "wave_amplitude": "Амплитуда волны",
    "wave_length": "Длина волны",
}

WAVE_SUFFIXES = {
    "wave_speed": " %",
    "wave_width": " px",
    "wave_amplitude": " px",
    "wave_length": " px",
}


def phase_step_for_speed(speed):
    """Перевести скорость 0..150 % в шаг фазы за тик (~30 fps)."""
    value = max(0.0, min(150.0, float(speed)))
    # 30 % → 0.03 рад/тик: прежняя «спокойная» скорость волны.
    # 1 % → 0.001 рад/тик: очень медленное, почти неподвижное течение.
    return value / 1000.0


def normalize_wave_value(key, value):
    """Ограничить одно значение диапазоном; при мусоре — дефолт."""
    lo, hi = WAVE_RANGES[key]
    try:
        num = int(round(float(value)))
    except (TypeError, ValueError):
        num = WAVE_DEFAULTS[key]
    return max(lo, min(hi, num))


def normalize_wave_settings(values=None):
    """Словарь всех параметров волны с безопасными значениями."""
    data = values if isinstance(values, dict) else {}
    return {
        key: normalize_wave_value(key, data.get(key, WAVE_DEFAULTS[key]))
        for key in WAVE_DEFAULTS
    }
