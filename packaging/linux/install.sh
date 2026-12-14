#!/usr/bin/env bash
# Установка собранного бандла в ~/.local (или $PREFIX) для текущего пользователя.
set -euo pipefail

cd "$(dirname "$0")/../.."

SRC="dist/linux"
PREFIX="${PREFIX:-$HOME/.local}"
BIN="$PREFIX/bin/pixelplayer"
APP_DIR="$PREFIX/share/applications"
ICON_DIR="$PREFIX/share/icons/hicolor/256x256/apps"

if [ ! -x "$SRC/pixelplayer" ]; then
    echo "Сначала соберите бандл: packaging/linux/build.sh" >&2
    exit 1
fi

install -Dm755 "$SRC/pixelplayer" "$BIN"
install -Dm644 assets/pixel_player.png "$ICON_DIR/pixelplayer.png"

# Ярлык для меню/wofi: Exec с АБСОЛЮТНЫМ путём. Графическая сессия
# (и wofi в ней) может не иметь $PREFIX/bin в PATH — тогда голый
# `pixelplayer` в Exec не запускается, хотя бинарник установлен.
TMP_DESKTOP="$(mktemp)"
trap 'rm -f "$TMP_DESKTOP"' EXIT
sed "s|^Exec=.*|Exec=\"$BIN\" %U|" \
    packaging/linux/pixelplayer.desktop > "$TMP_DESKTOP"
install -Dm644 "$TMP_DESKTOP" "$APP_DIR/pixelplayer.desktop"

# Старый ярлык с другим именем давал дубль в wofi.
rm -f "$APP_DIR/PixelPlayer.desktop"
# wofi кэширует найденные .desktop; без сброса кэша правки ярлыка
# (и удалённые дубли) могут не подхватиться до перезапуска.
rm -f "${XDG_CACHE_HOME:-$HOME/.cache}/wofi-drun"

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$APP_DIR" >/dev/null 2>&1 || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -f -t "$PREFIX/share/icons/hicolor" >/dev/null 2>&1 || true
fi

echo "Установлено в $PREFIX"
echo "Запуск: pixelplayer (или через меню приложений)"
