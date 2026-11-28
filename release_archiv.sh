#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 R. Bruns
# Erstellt ein kompaktes Release-Archiv (~250 KB) fuer Ubuntu, Debian, Arch und Fedora.
set -euo pipefail
umask 022

cd "$(dirname "$(readlink -f "$0")")"
VERSION="1.0.0"
NAME="PDF-CUT-${VERSION}"
STAGE=".build/release/${NAME}"
OUT="dist/${NAME}.tar.gz"

rm -rf "$STAGE"
mkdir -p "$STAGE/assets" "$STAGE/lizenzen" "$STAGE/flatpak" dist

cp pdf_cropper.py pyproject.toml requirements.txt LICENSE README.md \
   PDF-CUT.desktop start.sh install.sh uninstall.sh "$STAGE/"
cp assets/cut-logo.png assets/icon.png assets/icon.svg assets/icon-klein.svg \
   assets/icon-16.png assets/icon-32.png assets/icon-48.png assets/icon-64.png \
   assets/icon-128.png assets/icon-256.png assets/icon-512.png "$STAGE/assets/"
# Verknüpfungen mit dem Symbolnamen „pdf-cut“ für die Installation per pipx/uv (pyproject.toml)
cp -a assets/hicolor "$STAGE/assets/"
cp lizenzen/QUELLEN.md "$STAGE/lizenzen/"
cp flatpak/io.github.mastertac2000.PdfCut.desktop \
   flatpak/io.github.mastertac2000.PdfCut.metainfo.xml \
   flatpak/io.github.mastertac2000.PdfCut.yml \
   flatpak/flatpak_bauen.sh "$STAGE/flatpak/"

tar -C ".build/release" --owner=0 --group=0 --numeric-owner -czf "$OUT" "$NAME"
echo "Erstellt: $PWD/$OUT ($(du -h "$OUT" | cut -f1))"
