# AGENTS.md — Pixel Player (форк snowy300)

Инструкция для следующего агента/контекста. Прочитать перед работой,
обновить после существенных изменений.

## Что это

- Upstream: `dably-kek/Desktop-Pixel-Player`
- Форк: `snowy300/Pixel-Player-Extended` (бывший
  `snowy300/Desktop-Pixel-Player`, GitHub редиректит старый URL)
- Локальный клон: `~/Projects/Desktop-Pixel-Player`
  (`origin` = форк, `upstream` = dably-kek)
- Журнал и план: `~/Документы/pixel-player/PROGRESS.md`,
  `~/Документы/pixel-player/PLAN.md` — **читать в начале работы**.
- Стиль: комментарии в коде на русском, README на английском.
- Стек: Python 3 + PySide6 (Qt6), mutagen, dbus-fast; опциональное
  Rust-ядро `pixel_core` (PyO3/maturin); сборка PyInstaller onefile.

## Текущее состояние (2026-12-15)

- **PR #7 (фикс поиска) смержен владельцем** `dably-kek`
  2026-12-10: `upstream/main` = `970d0e6` (merge), сам фикс —
  `2e7a1bd`. В upstream теперь есть только этот фикс.
- **Linux/MPRIS (PR #2) и Rust-ядро (PR #5) upstream не принял** —
  они живут только в форке.
- `fork/main`: Linux/MPRIS + Rust + README «This fork» + тот же фикс
  поиска (`5127e92`) + `AGENTS.md` + визуальные доработки (волна MD3,
  акцентные кнопки, плотная группа управления) + раздел настроек
  «Волна» + расширенные диапазоны волны + переработка интерфейса в
  семантике Material 3 (токены ролей, растягиваемая сцена плеера,
  адаптивная боковая панель 300–380 px, M3-свитчи, состояния
  загрузки/ошибки/пустоты, доступность) + точечная доводка Material 3
  Expressive: сине-графитовая палитра с `tertiary`, выразительные
  контейнеры, tonal-поиск/сегменты/список без коробок, типороли строк
  треков, outlined-кнопки вторичных действий, состояния focus/hover/
  pressed/disabled + версия `1.4.0` (`version.py`).
  История форка расходится с upstream:
  при синхронизации не делать слепой merge — будет конфликт в
  `main.py`/`tests/test_search_modes.py` из-за двух версий фикса;
  брать `upstream/main` за основу и переносить фичи форка.
- Установлено: `~/.local/bin/pixelplayer` (PyInstaller onefile,
  107 483 792 байт, версия 1.4.0, собран 2026-12-15 18:53, Rust-ядро
  внутри; md5 `21640f7968086e6e73887a5a005a0f95`),
  `~/.local/share/applications/pixelplayer.desktop` (Exec с абсолютным
  путём), иконка в
  `~/.local/share/icons/hicolor/256x256/apps/pixelplayer.png`.
  Кэш `~/.cache/wofi-drun` содержит одну запись
  `~/.local/share/applications/pixelplayer.desktop`.
- Библиотека пользователя: `~/.music_player/` — **4 трека**, md5
  `library.json` = `b8b8ece9ccd92d072597d63bccdde5da`. Не терять.
  Бэкапы: `~/.music_player/backup-*/`.
- `/tmp` периодически очищается: работать только в
  `~/Projects/Desktop-Pixel-Player`, не в `/tmp`.
- Виртуальное окружение `.venv` создано 2026-12-14, `pixel_core`
  собран (`maturin develop --release`), тесты проверены:
  Python 44/44 (MPRIS, Rust core, фасад, режимы поиска, визуальные
  M3-тесты: токены/контраст, адаптивная сцена, состояния, доступность,
  волна, настройки, версия/ярлык), Rust 4/4. Версия проекта —
  `version.py` (`1.4.0`).

## Карта файлов

| Файл | Назначение |
|---|---|
| `main.py` | UI `MainWindow`, список/поиск, библиотека, SoundCloud-режим, плеер |
| `sc_client.py` | фасад SoundCloud: `pixel_core` (Rust) или Python-фолбэк, `PIXEL_SC_BACKEND=python` |
| `rust/src/lib.rs` | Rust-ядро: поиск, резолв, HLS, Range, кэш, обложки |
| `mpris_linux.py` | MPRIS2-сервис `org.mpris.MediaPlayer2.pixelplayer` (dbus-fast) |
| `hotkeys.py` | глобальные медиаклавиши (pynput) — фолбэк без MPRIS |
| `library.py` | `library.json`, копирование треков, теги, обложки |
| `settings.py` | `settings.json` |
| `wave_config.py` | дефолты/диапазоны/нормализация параметров MD3-волны |
| `version.py` | версия приложения (`1.x.x`) |
| `track_dialog.py` | диалог добавления/редактирования трека |
| `PixelPlayer.spec` | PyInstaller: `PixelPlayer` на Windows, `pixelplayer` на Linux |
| `packaging/linux/` | `build.sh`, `install.sh`, `pixelplayer.desktop` |
| `tests/` | MPRIS (D-Bus), фасад SC, Rust-ядро, GUI-поиск (offscreen) |

## Окружение и команды

### Создать venv заново (после очистки `/tmp`)

```bash
cd ~/Projects/Desktop-Pixel-Player
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/pip install maturin
```

### Собрать Rust-ядро (обязательно для установленной версии)

```bash
cd ~/Projects/Desktop-Pixel-Player/rust
VIRTUAL_ENV="$PWD/../.venv" "$PWD/../.venv/bin/maturin" develop --release
```

Без этого шага PyInstaller соберёт бинарник **без** `pixel_core`
(молчаливый Python-фолбэк).

### Тесты

```bash
cd ~/Projects/Desktop-Pixel-Player
PIXEL_CORE_REQUIRE=1 QT_QPA_PLATFORM=offscreen \
  .venv/bin/python -m unittest discover -s tests -v

cd rust && PATH="$HOME/.cargo/bin:$PATH" cargo test --release
```

Ожидается: Python **44/44 OK** (5 MPRIS + 8 Rust core + 2 facade +
3 search + 26 UI visual/config; у MPRIS-тестов в логе бывает безобидный
`OSError: Bad file descriptor`), Rust **4/4 OK**. С `PIXEL_CORE_REQUIRE=1`
отсутствие `pixel_core` — ошибка, а не skip.

### Сборка и установка

```bash
cd ~/Projects/Desktop-Pixel-Player

# 1. Бэкап данных пользователя
BK="$HOME/.music_player/backup-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$BK"
cp "$HOME/.music_player/library.json" "$HOME/.music_player/settings.json" "$BK"/
md5sum "$HOME/.music_player/library.json"

# 2. PyInstaller
.venv/bin/python -m PyInstaller PixelPlayer.spec --noconfirm --clean

# 3. Бандл для install.sh
rm -rf dist/linux && mkdir -p dist/linux
cp dist/pixelplayer dist/linux/pixelplayer
cp assets/pixel_player.png dist/linux/pixelplayer.png
cp packaging/linux/pixelplayer.desktop dist/linux/pixelplayer.desktop

# 4. Установка в ~/.local
PREFIX="$HOME/.local" packaging/linux/install.sh

# 5. Сброс кэша wofi и проверка
rm -f "$HOME/.cache/wofi-drun"
update-desktop-database "$HOME/.local/share/applications"
```

`packaging/linux/build.sh` не собирает Rust-расширение — он только
venv + PyInstaller. Для сборки с Rust использовать шаги выше.

### Проверка установленного бинарника

```bash
# Rust-ядро реально загружается (должно быть >0)
(QT_QPA_PLATFORM=offscreen strace -f -e trace=openat \
  -o /tmp/pp-trace.log "$HOME/.local/bin/pixelplayer" >/dev/null 2>&1 &
 echo $! > /tmp/pp.pid)
sleep 7
playerctl -l | grep -i pixel
playerctl --player=pixelplayer status
kill "$(cat /tmp/pp.pid)" 2>/dev/null; pkill -x pixelplayer 2>/dev/null
grep -c pixel_core /tmp/pp-trace.log

# Один пункт в меню (GLib)
python3 - <<'EOF'
import gi
gi.require_version('Gio', '2.0')
from gi.repository import Gio
items = [a for a in Gio.AppInfo.get_all()
         if "pixel" in (a.get_display_name() or "").lower()]
for a in items:
    print(a.get_display_name(), a.get_filename(), a.get_commandline())
print("entries:", len(items))
EOF

# Библиотека не изменилась
md5sum "$HOME/.music_player/library.json"
```

## Правила работы

- **Upstream**: не спамить. PR в `dably-kek/Desktop-Pixel-Player`
  отправлять только по просьбе владельца и **только минимальный**:
  ветка от `upstream/main`, без Linux/Rust-обвязки (образец — PR #7,
  файлы `main.py` + тест).
- **Форк**: основная разработка здесь. Ветки от `main` форка, коммиты
  небольшие, с тестами.
- **Данные пользователя**: `~/.music_player` не удалять и не
  переписывать; перед установкой/миграцией — бэкап и сверка md5
  `library.json` до/после.
- **Границы объёма** (согласовано ранее): не добавлять
  AppImage/deb/Flatpak/CI и `mpris:artUrl` без явной просьбы.
- **Rust опционален**: Python-фолбэк должен продолжать работать;
  `PIXEL_SC_BACKEND=python` форсирует Python.
- **Документация**: после значимых шагов обновлять
  `~/Документы/pixel-player/PROGRESS.md` и `PLAN.md`.

## Грабли и решения

- **Установленный бинарник не обновляется сам**: wofi/меню запускают
  `~/.local/bin/pixelplayer` (onefile), а не исходники из репозитория.
  После изменений UI нужно пересобрать (`PyInstaller`), выполнить
  `install.sh` и убедиться, что дата/размер/`md5` бинарника новые.
  Иначе открывается старая версия интерфейса. Старый запущенный
  экземпляр тоже держит старое окно/MPRIS — перед проверкой закрыть.
- **Поиск**: у «Библиотеки» и SoundCloud отдельные запросы
  (`self._queries = {False: "", True: ""}`); при переключении вкладки
  поле восстанавливается через `blockSignals`, `_filter` берётся из
  запроса режима. Не возвращать общее поле — это был баг PR #7.
- **wofi**: показывает дубли, если в `~/.local/share/applications`
  лежит старый `.desktop` (даже с суффиксом `.disabled` — wofi читает
  все файлы каталога) или устарел `~/.cache/wofi-drun`. Держать только
  `pixelplayer.desktop`, кэш удалять при обновлении.
- **GUI-тесты**: создавать `QApplication` в offscreen, подменять `HOME`
  на временный каталог **до** `MainWindow()`, патчить
  `SMTC`/`MPRIS` (если есть)/`GlobalMediaKeys` и `SoundCloud.search`,
  чтобы не трогать систему и сеть. Заглушка hotkeys должна иметь
  `stop()` (вызывается в `closeEvent`).
- **MPRIS**: `NameFlag.DO_NOT_QUEUE` — второй экземпляр не перехватывает
  имя; тесты используют отдельное имя `...pixelplayertest`.
- **PyO3 0.30**: `py.detach(...)` вместо `allow_threads`,
  `Python::attach(...)` вместо `with_gil`; `ureq` 2.12 `resolver`
  принимает значение, не `Arc`.
- **PyInstaller**: `.so` из `pixel_core` попадает в onefile-архив
  автоматически, если расширение установлено в том же venv; проверять
  `strace` или `pyi-archive_viewer`. На Linux имя бинарника —
  `pixelplayer` (lowercase), чтобы совпадало с `.desktop`/WM_CLASS.
- **M3-раскладка**: растягивается подложка `#PlayerStage`
  (`surface_container_low`) на всю левую область, а контент остаётся в
  ограниченной колонке `PlayerPanel` (`PLAYER_WIDTH = 460`, диапазон
  380–480), центрированной растяжками; боковая `#SidePanel`
  (`surface_container_low`) адаптивно 300–380 px. Обложка/метаданные
  лежат прямо на сцене, волна и управление — в одном тональном
  `#DockSurface` (`surface_container`) с `#Divider`; старые
  `#MediaSurface`/`#ProgressSurface`/`#ControlSurface` прозрачны.
  Вторичные действия — `#OutlinedButton` (настройки, сброс волны,
  палитра), а не тяжёлые tonal-плиты. Строки списка — `TrackRow`
  (раздельные типороли названия/автора), а `TrackRowDelegate` скрывает
  дублирующий текст `QListWidgetItem`, сохраняя его для доступности и
  fallback-тестов. Не растягивать `PlayerPanel` на всю сцену — волна
  станет во весь экран. Минимальный размер окна 900×760.
- **M3-токены**: сырые hex-цвета допустимы только в `theme.py`
  (`COLORS`/`BRAND`), в виджетах — семантические роли, `SHAPE`, `SPACE`,
  `TYPE`, `rgba`/`lighten`/`darken`; это проверяет тест
  `test_no_raw_hex_outside_theme`. `SwitchCheckBox` и `SwatchButton` в
  `drawer.py` наследуют `QCheckBox`/`QPushButton`, чтобы сохранить API
  тестов и клавиатурное управление.
- **Высокая волна**: `WaveProgress` задаёт фиксированную высоту от
  амплитуды, а `PlayerPanel._sync_progress_height` подгоняет высоту
  прогресс-контейнера; без этого QVBoxLayout ориентируется на старый
  sizeHint и подписи времени наезжают на волну.
- **MPRIS через `dbus-fast`**, а не `QtDBus`: PySide6 не маршалит
  `a{sv}`.

## Полезные ссылки

- Форк: https://github.com/snowy300/Pixel-Player-Extended
- Upstream: https://github.com/dably-kek/Desktop-Pixel-Player
- PR #7 (merged): https://github.com/dably-kek/Desktop-Pixel-Player/pull/7
- PR #2 (Linux/MPRIS, closed): https://github.com/dably-kek/Desktop-Pixel-Player/pull/2
- PR #5 (Rust core, closed): https://github.com/dably-kek/Desktop-Pixel-Player/pull/5
