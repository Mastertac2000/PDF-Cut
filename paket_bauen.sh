#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 R. Bruns
# Baut PDF-CUT als eigenständiges Paket in paket/PDF-CUT. Es bringt Python und alle Bibliotheken selbst mit.
# Nach jeder Änderung am Programm erneut ausführen. Braucht beim ersten Lauf Internet.
set -euo pipefail
umask 022
cd "$(dirname "$(readlink -f "$0")")"

if ! .build/venv/bin/python -c "pass" 2>/dev/null; then
    rm -rf .build/venv
    python3 -m venv .build/venv
    .build/venv/bin/python -m pip install --quiet --disable-pip-version-check --only-binary :all: \
        pyinstaller==6.22.3 PySide6-Essentials==6.12.0 PyMuPDF==1.28.2
fi

# Das GTK-Plugin und ungenutzte qtimageformats-Plugins (icns/tga/tiff/wbmp/webp) werden nicht gebraucht
rm -f .build/venv/lib*/python*/site-packages/PySide6/Qt/plugins/platformthemes/libqgtk3.so
rm -f .build/venv/lib*/python*/site-packages/PySide6/Qt/plugins/imageformats/libq{icns,tga,tiff,wbmp,webp}.so

.build/venv/bin/python -m PyInstaller --noconfirm --clean --onedir --windowed --name PDF-CUT \
    --distpath paket --workpath .build/work --specpath .build \
    --add-data "$PWD/assets:assets" --add-data "$PWD/LICENSE:." --exclude-module tkinter pdf_cropper.py

# Die AGPL verlangt bei der Weitergabe den Lizenztext und den Quellcode
ziel=paket/PDF-CUT
cp LICENSE "$ziel/LICENSE"
rm -rf "$ziel/Quellcode"
mkdir -p "$ziel/Quellcode"
cp -r pdf_cropper.py LICENSE README.md requirements.txt start.sh paket_bauen.sh paket_lizenzen.py paket_quellen.py \
    lizenzen assets "$ziel/Quellcode/"
rm -rf "$ziel/Quellcode/assets/altes-icon" "$ziel/_internal/assets/altes-icon"
.build/venv/bin/python paket_lizenzen.py "$ziel"
.build/venv/bin/python paket_quellen.py "$ziel"

echo "Fertig: $PWD/$ziel/PDF-CUT"
