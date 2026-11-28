#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 R. Bruns
# Entfernt eine mit install.sh eingerichtete PDF-CUT-Installation aus ~/.local.
set -euo pipefail

DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
BIN_DIR="${PDF_CUT_BIN_DIR:-$HOME/.local/bin}"
INSTALL_DIR="$DATA_HOME/pdf-cut"
ICON_BASE="$DATA_HOME/icons/hicolor"
APP_DIR="$DATA_HOME/applications"

rm -rf "$INSTALL_DIR"
rm -f "$BIN_DIR/pdf-cut" "$APP_DIR/pdf-cut.desktop" "$ICON_BASE/scalable/apps/pdf-cut.svg"
for size in 16 32 48 64 128 256 512; do
    rm -f "$ICON_BASE/${size}x${size}/apps/pdf-cut.png"
done

command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$APP_DIR" 2>/dev/null || true
command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -q -t "$ICON_BASE" 2>/dev/null || true

echo "PDF-CUT wurde entfernt."
echo "Optional: Benutzereinstellungen liegen unter ${XDG_CONFIG_HOME:-$HOME/.config}/PDF-CUT"
