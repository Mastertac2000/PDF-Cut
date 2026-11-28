#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 R. Bruns
# Baut PDF-CUT als einzelnes, distro-unabhaengiges Flatpak-Bundle (.flatpak) fuer Ubuntu, Debian, Arch und Fedora.
set -euo pipefail
umask 022

SCRIPT_DIR="$(dirname "$(readlink -f "$0")")"
ROOT_DIR="$(dirname "$SCRIPT_DIR")"
cd "$ROOT_DIR"

APP_ID="io.github.mastertac2000.PdfCut"
RUNTIME_VER="25.08"
ARCH="$(flatpak --default-arch 2>/dev/null || uname -m)"
WHEELS_DIR=".build/flatpak-wheels"
REPO_DIR=".build/flatpak-repo"
BUILD_DIR=".build/flatpak-build"
BUNDLE="dist/PDF-CUT-1.0.0-${ARCH}.flatpak"

# 1. flatpak-builder finden (nativ oder als Flatpak org.flatpak.Builder)
if command -v flatpak-builder >/dev/null 2>&1; then
    BUILDER=(flatpak-builder)
elif flatpak info org.flatpak.Builder >/dev/null 2>&1; then
    BUILDER=(flatpak run org.flatpak.Builder)
else
    echo "Fehler: flatpak-builder ist nicht installiert." >&2
    echo "Installation (eine Option genuegt):" >&2
    echo "  Universal (Flatpak): flatpak install --user flathub org.flatpak.Builder" >&2
    echo "  Ubuntu / Debian    : sudo apt install flatpak-builder" >&2
    echo "  Fedora             : sudo dnf install flatpak-builder" >&2
    echo "  Arch Linux         : sudo pacman -S flatpak-builder" >&2
    exit 1
fi

# 2. Freedesktop Platform & SDK sicherstellen
for ref in "org.freedesktop.Platform//${RUNTIME_VER}" "org.freedesktop.Sdk//${RUNTIME_VER}"; do
    if ! flatpak info "$ref" >/dev/null 2>&1; then
        echo "==> Installiere fehlende Flatpak-Laufzeit: $ref"
        flatpak remote-add --user --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
        flatpak install --user -y flathub "$ref"
    fi
done

# 3. Exakte Python-Version der Flatpak-SDK ermitteln und passende Wheels laden
PY_VER="$(flatpak run --command=python3 "runtime/org.freedesktop.Sdk/${ARCH}/${RUNTIME_VER}" \
    -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
echo "==> Lade Linux-Wheels fuer Python ${PY_VER} (${ARCH}) nach ${WHEELS_DIR}"
mkdir -p "$WHEELS_DIR" dist

# Plattform-Tags je Architektur (sowohl manylinux_2_28 als auch manylinux2014 abdecken)
case "$ARCH" in
    x86_64)  PLATS=(--platform manylinux_2_28_x86_64 --platform manylinux2014_x86_64 --platform linux_x86_64) ;;
    aarch64) PLATS=(--platform manylinux_2_28_aarch64 --platform manylinux2014_aarch64 --platform linux_aarch64) ;;
    *)       PLATS=(--platform "manylinux_2_28_${ARCH}" --platform "linux_${ARCH}") ;;
esac

if python3 -m pip --version >/dev/null 2>&1; then
    PIP_PY=(python3)
elif [ -x ".build/venv/bin/python" ]; then
    PIP_PY=(.build/venv/bin/python)
else
    echo "Fehler: pip nicht gefunden (python3 -m pip)." >&2
    exit 1
fi

"${PIP_PY[@]}" -m pip download \
    --dest "$WHEELS_DIR" \
    --only-binary :all: \
    --python-version "$PY_VER" \
    --implementation cp \
    "${PLATS[@]}" \
    "PySide6-Essentials>=6.5" "PyMuPDF>=1.24,<2"

# 4. Flatpak bauen und als Einzeldatei-Bundle exportieren
echo "==> Baue Flatpak ${APP_ID}"
"${BUILDER[@]}" --force-clean --state-dir=.build/flatpak-state --repo="$REPO_DIR" "$BUILD_DIR" \
    "flatpak/${APP_ID}.yml"

echo "==> Exportiere Einzeldatei-Bundle: ${BUNDLE}"
flatpak build-bundle "$REPO_DIR" "$BUNDLE" "$APP_ID" \
    --runtime-repo=https://flathub.org/repo/flathub.flatpakrepo

echo ""
echo "Fertig: $PWD/$BUNDLE ($(du -h "$BUNDLE" | cut -f1))"
echo "Installation auf Ubuntu, Debian, Arch oder Fedora:"
echo "  flatpak install --user $BUNDLE"
echo "  flatpak run $APP_ID"
