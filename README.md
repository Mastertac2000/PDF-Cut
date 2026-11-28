# PDF-CUT V1.0

Desktop-Programm zum **Zuschneiden und Drehen von PDF-Seiten** – mit vier direkt verschiebbaren Schnittlinien und millimetergenauer Eingabe. Geschrieben in Python mit PySide6 (Oberfläche) und PyMuPDF (PDF-Bearbeitung).

![PDF-CUT](assets/cut-logo.png)

![PDF-CUT Oberfläche](screenshot.png)

## Funktionen

- PDF öffnen – per Dateidialog oder durch **Drag & Drop** ins Fenster
- Vier Schnittlinien direkt auf der Seite **ziehen** oder Ränder millimetergenau eingeben
- Zuschnitt auf die aktuelle Seite oder relativ auf **alle Seiten** anwenden
- Seiten **drehen, verschieben, entfernen und einfügen** (inkl. Rückgängig)
- **Deutsch & Englisch** direkt in den Einstellungen umschaltbar
- **Dauerhaftes Entfernen** von Seiteninhalten, Kommentaren, Links und vorherigen Außenrändern außerhalb der Schnittlinien – immer standardmäßig aktiv
- Ergebnis als neue PDF speichern – das Original bleibt unverändert

> **Datenschutz-Hinweis:** PDF-CUT entfernt beim Zuschneiden standardmäßig alle Seiteninhalte außerhalb der Schnittlinien dauerhaft (Text, Bilder, Grafiken, Kommentare, Links sowie frühere versteckte Außenränder; Dokument-Metadaten und Dateianhänge bleiben unverändert). Passwortgeschützte PDFs werden beim Speichern ohne Passwortschutz geschrieben (mit vorheriger Warnung).

## Weitere Ansichten

### Dunkelmodus

![PDF-CUT im Dunkelmodus](screenshot-dunkel.png)

### Seiten-Schnellmenü, Einstellungen & Über-Dialog

| Seiten-Schnellmenü | Einstellungen | Über PDF-CUT |
| :---: | :---: | :---: |
| ![Seiten-Schnellmenü](menue.png) | ![Einstellungen](screenshot-einstellungen.png) | ![Über PDF-CUT](screenshot-ueber.png) |

## Installation (Ubuntu, Debian, Arch, Fedora)

### Option 1: Kompaktes Archiv (~200 KB) mit Installer-Skript (empfohlen)

Das Installationsskript richtet PDF-CUT im Benutzerverzeichnis (`~/.local`) inklusive
Startmenü-Eintrag, Icon und Dateizuordnung („Öffnen mit PDF-CUT“) ein – ohne Root-Rechte:

```bash
./install.sh
```

*(Auf Ubuntu/Debian bei Bedarf vorher einmalig `sudo apt install python3-venv` ausführen.)*

Deinstallation:

```bash
./uninstall.sh
```

Alternativ direkt über `pipx` oder `uv`:

```bash
pipx install .
# oder
uv tool install .
```

Zum Erzeugen des kompakten Release-Archivs (`dist/PDF-CUT-1.0.0.tar.gz`) zur Weitergabe:

```bash
./release_archiv.sh
```

### Option 2: Flatpak (distro-unabhängiges Einzelpaket)

Das Flatpak-Manifest liegt unter [`flatpak/`](flatpak/). Mit installiertem `flatpak-builder`
(oder `flatpak install --user flathub org.flatpak.Builder`) entsteht ein fertiges
`.flatpak`-Bundle für Ubuntu, Debian, Arch und Fedora:

```bash
./flatpak/flatpak_bauen.sh
```

Installation des erzeugten Bundles:

```bash
flatpak install --user dist/PDF-CUT-1.0.0-x86_64.flatpak
flatpak run io.github.mastertac2000.PdfCut
```

### Direktstart für Entwicklung

- Python 3.11 oder neuer

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
./start.sh
```

## Lokales PyInstaller-Paket bauen (nur für dasselbe Zielsystem)

Mit dem mitgelieferten Skript entsteht unter `paket/` ein lokales PyInstaller-Paket
(gebunden an die `glibc`-Version des Bausystems):

```bash
./paket_bauen.sh
```

Die enthaltenen Fremd-Bibliotheken und ihre Lizenzen sind in
[`lizenzen/QUELLEN.md`](lizenzen/QUELLEN.md) aufgeführt. Dynamische
LGPL-Bibliotheken (insbesondere Qt/PySide6/Shiboken) liegen austauschbar im
Unterordner `_internal/` des Pakets.

## Über & Unterstützen

**Gefällt dir das Programm?**

In dieses Projekt fließt viel Zeit, Herzblut – und einiges an Kaffee. Alle Inhalte hier bleiben kostenlos. Wenn du meine Arbeit unterstützen möchtest, kannst du mir ganz unkompliziert über PayPal einen Kaffee ausgeben.

*Jeder Euro oder CHF-Franken hilft und motiviert!* ☕💛

[![Einen Kaffee ausgeben (PayPal)](assets/kaffee-button.svg)](https://paypal.me/Mastertac2000)

## Lizenz

AGPL-3.0-or-later – siehe [LICENSE](LICENSE).
Copyright (C) 2026 R. Bruns
