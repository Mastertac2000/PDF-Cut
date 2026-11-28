#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 R. Bruns
"""Lädt die Quellarchive der Bibliotheken und legt sie mit Prüfsummen ins Paket.

Beigelegt werden die Bibliotheken aus den Python-Paketen und alle Systempakete mit GPL oder LGPL in der
Lizenzangabe. Für die übrigen Systempakete genügt ein Verweis, er steht in QUELLEN.txt.
Aufruf: paket_quellen.py <paket/PDF-CUT>. Einmal geladene Archive bleiben in .build/quellen.
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from paket_lizenzen import AUS_WHEELS, herkunft, rpm_abfrage

QT = "https://download.qt.io/official_releases"
OBERE_QUELLEN = [
    "https://files.pythonhosted.org/packages/source/P/PyMuPDF/pymupdf-1.28.2.tar.gz",
    "https://mupdf.com/downloads/archive/mupdf-1.28.2-source.tar.gz",
    f"{QT}/QtForPython/pyside6/PySide6-6.12.0-src/pyside-setup-everywhere-src-6.12.0.tar.xz",
    f"{QT}/qt/6.12/6.12.0/submodules/qtbase-everywhere-src-6.12.0.tar.xz",
    f"{QT}/qt/6.12/6.12.0/submodules/qtsvg-everywhere-src-6.12.0.tar.xz",
    f"{QT}/qt/6.12/6.12.0/submodules/qtwayland-everywhere-src-6.12.0.tar.xz",
    "https://github.com/unicode-org/icu/releases/download/release-73-2/icu4c-73_2-src.tgz",
]


def fedora_quellen(paket: Path) -> dict[str, tuple[str, str]]:
    """Quell-RPM -> (Download-Adresse, Lizenzangabe) für alle Systembibliotheken im Paket."""
    quellen = {}
    for datei in sorted(p.name for p in (paket / "_internal").iterdir() if ".so" in p.name):
        if datei.startswith(tuple(AUS_WHEELS)):
            continue
        name = herkunft(datei)
        if not name:
            continue
        abfrage = rpm_abfrage("--qf", "%{SOURCERPM}\t%{LICENSE}\n", name).splitlines()
        if not abfrage or "\t" not in abfrage[0]:
            continue
        quelle, lizenz = abfrage[0].split("\t", 1)
        teile = re.fullmatch(r"(.+)-([^-]+)-([^-]+)\.src\.rpm", quelle)
        if not teile:
            continue
        adresse = ("https://kojipkgs.fedoraproject.org/packages/"
                   f"{teile[1]}/{teile[2]}/{teile[3]}/src/{quelle}")
        quellen[quelle] = (adresse, lizenz)
    return quellen


def laden(adresse: str, zwischenspeicher: Path) -> Path:
    ziel = zwischenspeicher / adresse.rsplit("/", 1)[1]
    if not ziel.exists():
        teil = ziel.with_name(ziel.name + ".teil")
        subprocess.run(["curl", "-fsSL", "--retry", "2", "-o", str(teil), adresse], check=True)
        teil.rename(ziel)
    return ziel


def main():
    if len(sys.argv) < 2:
        raise SystemExit("Aufruf: paket_quellen.py <paket/PDF-CUT>")
    paket = Path(sys.argv[1])
    zwischenspeicher = Path(__file__).resolve().parent / ".build" / "quellen"
    zwischenspeicher.mkdir(parents=True, exist_ok=True)
    ablage = paket / "Quellarchive"
    shutil.rmtree(ablage, ignore_errors=True)
    ablage.mkdir()

    fedora = fedora_quellen(paket)
    beilegen = list(OBERE_QUELLEN) + [a for a, lizenz in fedora.values() if "GPL" in lizenz]
    summen = []
    for adresse in beilegen:
        datei = laden(adresse, zwischenspeicher)
        ziel_datei = ablage / datei.name
        try:
            os.link(datei, ziel_datei)
        except OSError:
            shutil.copy2(datei, ziel_datei)
        with open(datei, "rb") as handle:
            digest = hashlib.file_digest(handle, "sha256").hexdigest()
        summen.append(f"{digest}  {datei.name}")
    (ablage / "SHA256SUMS").write_text("\n".join(summen) + "\n", encoding="utf-8")

    zeilen = ["Quellen der Bibliotheken dieses Pakets. Mit * markierte Archive liegen hier bei.", ""]
    zeilen += [f"* {a}" for a in OBERE_QUELLEN]
    zeilen += [f"{'* ' if 'GPL' in lizenz else '  '}{a}" for a, lizenz in sorted(fedora.values())]
    (ablage / "QUELLEN.txt").write_text("\n".join(zeilen) + "\n", encoding="utf-8")

    groesse = sum(p.stat().st_size for p in ablage.iterdir()) / 1048576
    print(f"{len(beilegen)} Quellarchive beigelegt ({groesse:.0f} MB), {len(fedora)} Fedora-Quellen verzeichnet.")


if __name__ == "__main__":
    main()
