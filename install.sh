#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 R. Bruns
# Installiert PDF-CUT im Benutzerverzeichnis (~/.local) fuer Ubuntu, Debian, Arch und Fedora.
set -euo pipefail

SRC_DIR="$(dirname "$(readlink -f "$0")")"
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
BIN_DIR="${PDF_CUT_BIN_DIR:-$HOME/.local/bin}"
INSTALL_DIR="$DATA_HOME/pdf-cut"
ICON_BASE="$DATA_HOME/icons/hicolor"
APP_DIR="$DATA_HOME/applications"

if ! command -v python3 >/dev/null 2>&1; then
    echo "Fehler: python3 wurde nicht gefunden (benoetigt Python 3.11 oder neuer)." >&2
    exit 1
fi

python3 - <<'PY'
import sys
if sys.version_info < (3, 11):
    sys.exit(f"Fehler: Python 3.11+ erforderlich, gefunden: {sys.version.split()[0]}")
PY

echo "==> Installiere PDF-CUT nach $INSTALL_DIR"
mkdir -p "$INSTALL_DIR/assets" "$BIN_DIR" "$APP_DIR"

cp "$SRC_DIR/pdf_cropper.py" "$SRC_DIR/LICENSE" "$SRC_DIR/requirements.txt" "$INSTALL_DIR/"
cp "$SRC_DIR/assets/cut-logo.png" "$SRC_DIR/assets/icon.png" "$SRC_DIR/assets/icon.svg" "$INSTALL_DIR/assets/"
if [ -f "$SRC_DIR/lizenzen/QUELLEN.md" ]; then
    mkdir -p "$INSTALL_DIR/lizenzen"
    cp "$SRC_DIR/lizenzen/QUELLEN.md" "$INSTALL_DIR/lizenzen/"
fi

if [ ! -x "$INSTALL_DIR/.venv/bin/python" ]; then
    echo "==> Erstelle Python-Umgebung (.venv)"
    if ! python3 -m venv "$INSTALL_DIR/.venv"; then
        echo "" >&2
        echo "Fehler: python3-venv konnte nicht erstellt werden." >&2
        echo "  Ubuntu / Debian : sudo apt install python3-venv" >&2
        echo "  Fedora          : sudo dnf install python3" >&2
        echo "  Arch Linux      : sudo pacman -S python" >&2
        exit 1
    fi
fi

echo "==> Installiere Abhaengigkeiten (PySide6-Essentials, PyMuPDF)"
PIP_ARGS=(--disable-pip-version-check --upgrade)
if [ -n "${PDF_CUT_WHEELHOUSE:-}" ]; then
    PIP_ARGS+=(--no-index --find-links "$PDF_CUT_WHEELHOUSE")
else
    PIP_ARGS+=(--only-binary :all:)
fi
"$INSTALL_DIR/.venv/bin/python" -m pip install "${PIP_ARGS[@]}" "PySide6-Essentials>=6.5" "PyMuPDF>=1.24,<2"

cat > "$BIN_DIR/pdf-cut" <<EOF
#!/usr/bin/env bash
exec "$INSTALL_DIR/.venv/bin/python" "$INSTALL_DIR/pdf_cropper.py" "\$@"
EOF
chmod 0755 "$BIN_DIR/pdf-cut"

for size in 16 32 48 64 128 256 512; do
    if [ -f "$SRC_DIR/assets/icon-${size}.png" ]; then
        mkdir -p "$ICON_BASE/${size}x${size}/apps"
        cp "$SRC_DIR/assets/icon-${size}.png" "$ICON_BASE/${size}x${size}/apps/pdf-cut.png"
    fi
done
mkdir -p "$ICON_BASE/scalable/apps"
cp "$SRC_DIR/assets/icon.svg" "$ICON_BASE/scalable/apps/pdf-cut.svg"

sed "s|^Exec=.*|Exec=$BIN_DIR/pdf-cut %f|" "$SRC_DIR/PDF-CUT.desktop" > "$APP_DIR/pdf-cut.desktop"
chmod 0644 "$APP_DIR/pdf-cut.desktop"

command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$APP_DIR" 2>/dev/null || true
command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -q -t "$ICON_BASE" 2>/dev/null || true

echo ""
echo "Fertig! PDF-CUT ist im Startmenue eingetragen und startbar per:"
echo "  $BIN_DIR/pdf-cut"
if [[ ":$PATH:" != *":$BIN_DIR:"* ]]; then
    echo "Hinweis: $BIN_DIR ist noch nicht im PATH (Startmenue funktioniert trotzdem)."
fi
