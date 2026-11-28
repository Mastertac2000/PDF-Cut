#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 R. Bruns
"""Sammelt die Lizenztexte aller Bibliotheken im Paket und schreibt eine Übersicht.

Aufruf mit dem Python der Build-Umgebung: paket_lizenzen.py <paket/PDF-CUT>
"""
from __future__ import annotations

import importlib.metadata
import shutil
import subprocess
import sys
from pathlib import Path

# Diese Bibliotheken stammen aus den Python-Paketen, nicht aus dem System
AUS_WHEELS = {"libQt6": "PySide6/Qt", "libicu": "ICU", "libpyside6": "PySide6/Qt",
              "libshiboken6": "PySide6/Qt", "libmupdf": "pymupdf"}
PYTHON_PAKETE = ("PyMuPDF", "PySide6_Essentials", "shiboken6", "pyinstaller", "pyinstaller_hooks_contrib")


def rpm_abfrage(*argumente: str) -> str:
    return subprocess.run(["rpm", "-q", *argumente], capture_output=True, text=True).stdout.strip()


def herkunft(datei: str) -> str:
    """Name des Systempakets, zu dem die gleichnamige Bibliothek gehört; sonst leer."""
    pfad = Path("/usr/lib64") / datei
    if not pfad.exists():
        return ""
    ausgabe = subprocess.run(["rpm", "-qf", "--qf", "%{NAME}\n", str(pfad)], capture_output=True, text=True)
    return ausgabe.stdout.splitlines()[0] if ausgabe.returncode == 0 and ausgabe.stdout else ""


def paket_nach_quelle() -> dict[str, list[str]]:
    """Quellpaket -> daraus gebaute Pakete; Fedora legt Lizenztexte oft nur in einem davon ab."""
    ausgabe = rpm_abfrage("-a", "--qf", "%{NAME} %{SOURCERPM}\n")
    gruppen: dict[str, list[str]] = {}
    for zeile in ausgabe.splitlines():
        name, _, quelle = zeile.partition(" ")
        gruppen.setdefault(quelle, []).append(name)
    return gruppen


def lizenzdateien(name: str, quellen: dict[str, list[str]]) -> list[Path]:
    """Sucht die Lizenztexte beim Paket selbst, dann bei den Geschwistern aus derselben Quelle."""
    dateien = [Path(z) for z in rpm_abfrage("-L", name).splitlines() if z.startswith("/")]
    if any(d.is_file() for d in dateien):
        return dateien
    zeilen_quelle = rpm_abfrage("--qf", "%{SOURCERPM}\n", name).splitlines()
    if not zeilen_quelle:
        return []
    quelle = zeilen_quelle[0]
    grundname = quelle.rsplit("-", 2)[0]
    for kandidat in dict.fromkeys([name, grundname, *quellen.get(quelle, [])]):
        ordner = Path("/usr/share/licenses") / kandidat
        if ordner.is_dir() and any(ordner.iterdir()):
            return [d for d in ordner.rglob("*") if d.is_file()]
        doku = Path("/usr/share/doc") / kandidat
        if doku.is_dir():
            texte = [d for d in doku.rglob("*") if d.is_file()
                     and any(wort in d.name.lower() for wort in ("copying", "licen"))]
            if texte:
                return texte
    return []


def main():
    if len(sys.argv) < 2:
        raise SystemExit("Aufruf: paket_lizenzen.py <paket/PDF-CUT>")
    paket = Path(sys.argv[1])
    ziel = paket / "Drittlizenzen"
    shutil.rmtree(ziel, ignore_errors=True)
    ziel.mkdir()

    zeilen, ohne_text, systempakete = [], [], {}
    for datei in sorted(p.name for p in (paket / "_internal").iterdir() if ".so" in p.name):
        gruppe = next((g for vorsilbe, g in AUS_WHEELS.items() if datei.startswith(vorsilbe)), "")
        if gruppe:
            zeilen.append(f"{datei}\t{gruppe}\tsiehe Ordner {gruppe.split('/')[0]}")
            continue
        name = herkunft(datei)
        if not name:
            zeilen.append(f"{datei}\tunbekannt\tBITTE PRÜFEN")
            ohne_text.append(datei)
            continue
        # Bei mehreren installierten Architekturen liefert rpm eine Zeile je Architektur
        lizenz_zeilen = rpm_abfrage("--qf", "%{LICENSE}\n", name).splitlines()
        systempakete[name] = lizenz_zeilen[0] if lizenz_zeilen else "unbekannt"
        zeilen.append(f"{datei}\t{name}\t{systempakete[name]}")

    quellen = paket_nach_quelle()
    for name in systempakete:
        for datei in lizenzdateien(name, quellen):
            if datei.is_file():
                (ziel / name).mkdir(exist_ok=True)
                shutil.copy(datei, ziel / name / datei.name)
        if not (ziel / name).exists() and not (Path(__file__).with_name("lizenzen") / "ergaenzung" / name).exists():
            ohne_text.append(name)

    # Texte, die das System nicht enthält: aus den Quellarchiven von Qt, ICU und den Systempaketen
    ergaenzung = Path(__file__).with_name("lizenzen") / "ergaenzung"
    if ergaenzung.is_dir():
        shutil.copytree(ergaenzung, ziel, dirs_exist_ok=True)

    for name in PYTHON_PAKETE:
        verteilung = importlib.metadata.distribution(name)
        for datei in verteilung.files or []:
            if any(wort in datei.name.lower() for wort in ("licen", "copying", "notice")):
                ordner = ziel / verteilung.metadata["Name"]
                ordner.mkdir(exist_ok=True)
                shutil.copy(datei.locate(), ordner / datei.name)

    # Die Qt-Pakete enthalten keine Lizenztexte; gewählt wird die LGPLv3, die auf der GPLv3 aufbaut
    for ordner in ("PySide6", "Qt"):
        (ziel / ordner).mkdir(exist_ok=True)
        for text in ("LGPL-3.0.txt", "GPL-3.0.txt"):
            shutil.copy(Path(__file__).with_name("lizenzen") / text, ziel / ordner / text)

    # PyMuPDF-Wheel enthält nur eine kurze COPYING-Notiz; vollständigen AGPLv3-Text dazulegen
    (ziel / "pymupdf").mkdir(exist_ok=True)
    shutil.copy(Path(__file__).with_name("LICENSE"), ziel / "pymupdf" / "AGPL-3.0.txt")

    # Pakete mit GPL-2.0-Anteil erhalten den vollständigen GPLv2-Text, falls nur Verweise/LGPL im RPM lagen
    gpl2 = Path(__file__).with_name("lizenzen") / "GPL-2.0.txt"
    if gpl2.is_file():
        for name, lizenz in systempakete.items():
            if "GPL-2.0" in lizenz and name in ("dbus-libs", "keyutils-libs"):
                (ziel / name).mkdir(exist_ok=True)
                shutil.copy(gpl2, ziel / name / "GPL-2.0.txt")

    kopf = ["PDF-CUT selbst: GNU AGPL, Version 3 oder neuer (siehe LICENSE).",
            "Qt, PySide6 und Shiboken werden unter der LGPLv3 genutzt, PyMuPDF und MuPDF unter der AGPLv3.",
            "Die dynamischen LGPL-Bibliotheken liegen als eigenständige .so-Dateien im Unterordner _internal/",
            "und können gemäß LGPLv3 § 4(d) durch eigene kompatible Versionen ersetzt werden.",
            "Dual-lizenzierte Bibliotheken (z. B. libzstd: BSD-3-Clause OR GPL-2.0-only) werden unter der",
            "mit AGPLv3 kompatiblen Lizenz (BSD-3-Clause) genutzt.",
            "PyInstaller ist nur Bauwerkzeug; seine GPL-Ausnahme erlaubt beliebige Lizenzen für gebaute Programme.",
            "In den Unterordnern von _internal liegen nur Dateien von PySide6/Qt (qtbase, qtsvg, qtwayland),",
            "Shiboken, PyMuPDF und der Python-Standardbibliothek (python3-libs). Die Quellen stehen in Quellarchive/QUELLEN.txt.",
            "", "Bibliothek\tHerkunft\tLizenzangabe des Pakets"]
    fuss = ["", "Lizenztext auf dem Bausystem nicht gefunden, vor der Weitergabe ergänzen:", *ohne_text] if ohne_text else []
    (ziel / "UEBERSICHT.txt").write_text("\n".join(kopf + zeilen + fuss) + "\n", encoding="utf-8")

    print(f"{len(zeilen)} Bibliotheken erfasst, {len(systempakete)} Systempakete.")
    if ohne_text:
        print("Ohne Lizenztext oder Herkunft: " + ", ".join(ohne_text))


if __name__ == "__main__":
    main()
