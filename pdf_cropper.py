#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 R. Bruns
"""
PDF-Zuschneider
===============

Kleines Desktop-Programm zum Laden und Zuschneiden von PDF-Seiten –
mit vier direkt verschiebbaren Schnittlinien und präziser Millimeter-Eingabe.

- PDF öffnen (oder per Drag & Drop hineinziehen)
- Vier Schnittlinien direkt auf der Seite ziehen oder Ränder millimetergenau eingeben
- Zuschnitt auf die aktuelle Seite oder relativ auf alle Seiten anwenden
- Seiten drehen, sortieren, entfernen, einfügen, Rückgängig, Speichern unter

Benötigt: PySide6, PyMuPDF
    pip install PySide6 pymupdf
"""

from __future__ import annotations

import json
import math
import os
import re
import sys
import tempfile
import urllib.error
import urllib.request

import pymupdf
from PySide6.QtCore import QEvent, QPointF, QRectF, QSettings, QSize, Qt, QThread, QTimer, QUrl, Signal
from PySide6.QtGui import (
    QColor,
    QCursor,
    QDesktopServices,
    QKeySequence,
    QShortcut,
    QIcon,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGraphicsScene,
    QGraphicsView,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QStackedWidget,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

# ---------------------------------------------------------------------------
# Hilfen
# ---------------------------------------------------------------------------


THEMES = {
    False: {
        "view_bg": "#eef2f7",
        "shadow": QColor(15, 23, 42, 18),
        "paper_edge": QColor("#ffffff"),
        "overlay": QColor(15, 23, 42, 86),
    },
    True: {
        "view_bg": "#121212",
        "shadow": QColor(0, 0, 0, 90),
        "paper_edge": QColor("#2a2a2a"),
        "overlay": QColor(0, 0, 0, 170),
    },
}

# Auswahl im Setup: interner Schlüssel, Wert
LINE_COLORS = {"Weinrot": "#800020", "Knallrot": "#ff0000", "Blau": "#2563eb", "Schwarz": "#000000"}
LINE_WIDTHS = {"Dünn": 0.8, "Mittel": 1.1, "Dick": 1.8}
DEFAULT_LINE_COLOR = "Weinrot"
DEFAULT_LINE_WIDTH = "Dünn"

LANGUAGES = (("de", "Deutsch"), ("en", "English"))
DEFAULT_LANGUAGE = "de"

STRINGS: dict[str, dict[str, str]] = {
    "de": {
        "subtitle": "Zuschneiden · Drehen · Ordnen",
        "open": "Öffnen",
        "open_tip": "PDF öffnen (Strg+O) – oder Datei ins Fenster ziehen",
        "save_as": "Speichern unter",
        "save_tip": "Als neue PDF-Datei speichern (Strg+S)",
        "undo": "Rückgängig",
        "undo_tip": "Letzten Schritt zurücknehmen (Strg+Z)",
        "zoom_out_tip": "Verkleinern",
        "zoom_cur_tip": "Aktuelle Vergrösserung",
        "zoom_in_tip": "Vergrössern",
        "fit": "Einpassen",
        "fit_tip": "Ganze Seite ins Fenster einpassen",
        "theme_to_light": "Zum hellen Design wechseln",
        "theme_to_dark": "Zum dunklen Design wechseln",
        "setup_tip": "Einstellungen: Sprache, Design sowie Farbe und Stärke der Schnittlinien",
        "about_tip": "Über PDF-CUT: Copyright, Lizenz und verwendete Bibliotheken",
        "sec_pages": "SEITEN",
        "pages_tip": "Seiten per Ziehen verschieben. Mehrere Seiten mit Strg/Shift markieren. Rechtsklick für Optionen.",
        "no_file": "Keine Datei geladen",
        "no_pages": "Keine Seiten",
        "page_n": "Seite {n}",
        "page_of": "Seite {i} von {n}",
        "page_empty": "Seite –",
        "size_fmt": "Format {size}",
        "size_empty": "Format –",
        "pages_info_one": "1 Seite · {size}",
        "pages_info_many": "{n} Seiten · {size}",
        "hover_right": "Seite nach rechts drehen",
        "hover_left": "Seite nach links drehen",
        "hover_delete": "Seite entfernen",
        "sec_crop": "ZUSCHNITT",
        "side_top": "Oben",
        "side_bottom": "Unten",
        "side_left": "Links",
        "side_right": "Rechts",
        "spin_tip": "Abstand der Schnittlinie vom Seitenrand: {side}",
        "apply_crop": "Zuschnitt anwenden",
        "apply_selected": "Auf {n} markierte anwenden",
        "apply_all": "Auf alle Seiten",
        "apply_all_tip": "Wendet die aktuellen Schnittlinien – oder direkt nach „Zuschnitt anwenden“ denselben Zuschnitt – auf alle Seiten an.",
        "full_page": "Ganze Seite",
        "sec_orient": "AUSRICHTUNG",
        "rotate_tip": "Aktuelle Seite drehen",
        "rotate_selected_tip": "{n} markierte Seiten drehen",
        "panel_hint": "Ziehe die vier Schnittlinien auf die gewünschte Position. Doppelklick wendet den Zuschnitt an. Abgeschnittene Inhalte außerhalb der Linien werden dauerhaft von den Seiten entfernt.",
        "ready": "Bereit",
        "welcome_title": "PDF hier ablegen oder öffnen",
        "welcome_sub": "Unterstützt das Zuschneiden einzelner oder aller Seiten.",
        "welcome_btn": "PDF auswählen",
        "setup_title": "Einstellungen",
        "setup_lang": "Sprache",
        "setup_design": "Design",
        "design_light": "Hell",
        "design_dark": "Dunkel",
        "setup_line_color": "Farbe der Schnittlinien",
        "setup_line_width": "Stärke der Schnittlinien",
        "setup_updates": "Updates",
        "setup_check_updates": "Beim Start auf GitHub nach Updates suchen",
        "color_Weinrot": "Weinrot",
        "color_Knallrot": "Knallrot",
        "color_Blau": "Blau",
        "color_Schwarz": "Schwarz",
        "width_Dünn": "Dünn",
        "width_Mittel": "Mittel",
        "width_Dick": "Dick",
        "close": "Schliessen",
        "about_title": "Über PDF-CUT",
        "about_desc": "PDF-Seiten zuschneiden, drehen und ordnen.",
        "donate_q": "Gefällt dir das Programm?",
        "donate_text": "In dieses Projekt fließt viel Zeit, Herzblut – und einiges an Kaffee. Alle Inhalte hier bleiben kostenlos. Wenn du meine Arbeit unterstützen möchtest, kannst du mir ganz unkompliziert über PayPal einen Kaffee ausgeben.",
        "donate_closing": "Jeder Euro oder CHF- Franken hilft und motiviert!",
        "donate_btn": "Einen Kaffee ausgeben (PayPal)",
        "about_agpl": "Freie Software unter der GNU AGPL, Version 3 oder neuer. Ohne jede Gewährleistung. Der Quellcode liegt dem Programmpaket im Ordner „Quellcode“ bei.",
        "about_libs": "Verwendet PySide6/Qt (LGPLv3) und PyMuPDF (AGPLv3). Alle Drittlizenzen liegen im Ordner „Drittlizenzen“.",
        "about_agpl_src": "Freie Software unter der GNU AGPL, Version 3 oder neuer. Ohne jede Gewährleistung.",
        "about_libs_src": "Verwendet PySide6/Qt (LGPLv3) und PyMuPDF (AGPLv3). Hinweise zu Quellen und Lizenzen stehen in „lizenzen/QUELLEN.md“.",
        "show_license": "Lizenz anzeigen",
        "check_updates": "Nach Updates suchen",
        "checking_updates": "Prüfe…",
        "update_title": "Update-Prüfung",
        "update_available": "Eine neue Version von PDF-CUT ist auf GitHub verfügbar:\n\nInstalliert: v{current}\nVerfügbar: {latest}\n\nMöchtest du die Download-Seite im Browser öffnen?",
        "update_open_btn": "Download öffnen",
        "update_later_btn": "Später",
        "update_current": "PDF-CUT v{current} ist auf dem neuesten Stand.",
        "update_error": "Update-Prüfung auf GitHub war nicht möglich (keine Internetverbindung oder noch kein Release veröffentlicht).",
        "license_title": "Lizenz",
        "license_missing": "Die Lizenzdatei fehlt. Den Text finden Sie unter https://www.gnu.org/licenses/agpl-3.0.txt",
        "unsaved_title": "Ungespeicherte Änderungen",
        "unsaved_text": "Es gibt ungespeicherte Änderungen. Möchten Sie diese vorab speichern?",
        "dlg_open_title": "PDF öffnen",
        "dlg_filter_open": "PDF-Dateien (*.pdf);;Alle Dateien (*)",
        "dlg_filter_save": "PDF-Dateien (*.pdf)",
        "dlg_save_title": "PDF speichern",
        "dlg_add_title": "Seiten aus PDF hinzufügen",
        "err_open": "Datei konnte nicht geöffnet werden:\n{exc}",
        "err_not_pdf": "Diese Datei ist kein PDF-Dokument und kann nicht zugeschnitten werden.",
        "err_add_not_pdf": "Die gewählte Datei ist kein PDF-Dokument.",
        "pw_title": "Passwort",
        "pw_open": "Dieses PDF ist geschützt.\nPasswort:",
        "pw_add": "Das einzufügende PDF ist geschützt.\nPasswort:",
        "pw_wrong": "Das Passwort ist nicht korrekt.",
        "err_no_pages": "Dieses PDF enthält keine Seiten.",
        "err_add_no_pages": "Das gewählte PDF enthält keine Seiten.",
        "status_loaded": "{n} Seiten geladen",
        "menu_remove": "{n} Seite(n) entfernen",
        "menu_rot_right": "90° nach rechts drehen",
        "menu_rot_left": "90° nach links drehen",
        "menu_rot_180": "Um 180° drehen",
        "menu_up": "Nach oben verschieben",
        "menu_down": "Nach unten verschieben",
        "menu_blank": "Leere Seite danach einfügen",
        "menu_import": "Seiten aus PDF hinzufügen…",
        "remove_title": "Seite entfernen",
        "remove_multi_title": "Seiten entfernen",
        "remove_keep_one": "Mindestens eine Seite muss erhalten bleiben.",
        "remove_confirm": "{n} markierte Seite(n) wirklich entfernen?",
        "status_removed_one": "Seite {n} entfernt – noch nicht gespeichert, Strg+Z macht es rückgängig",
        "status_removed_many": "{n} Seite(n) entfernt – noch nicht gespeichert",
        "status_moved": "{n} Seite(n) verschoben – noch nicht gespeichert",
        "status_blank": "Leere Seite eingefügt – noch nicht gespeichert",
        "add_title": "PDF hinzufügen",
        "err_insert": "Seiten konnten nicht eingefügt werden:\n{exc}",
        "status_added": "{n} Seite(n) aus {name} hinzugefügt – noch nicht gespeichert",
        "status_bar": "{name}  ·  Seite {i}/{n}  ·  {size}  ·  {rot}°",
        "status_full_page": "Ganze Seite als Schnittbereich",
        "crop_title": "Zuschnitt",
        "crop_hint_first": "Bitte zuerst die Schnittlinien auf der Seite anpassen.",
        "status_no_crop_change": "Keine Schnittlinien verschoben",
        "status_no_other_pages": "Zuschnitt ist bereits auf alle Seiten angewendet",
        "crop_skipped": " ({n} übersprungen)",
        "status_cropped": "Zuschnitt auf {n} Seite(n) angewendet{extra} – noch nicht gespeichert",
        "err_crop_too_big": "Der Zuschnitt ist für die Zielseite(n) zu groß und konnte nicht angewendet werden.",
        "status_lines_reset": "Schnittlinien zurückgesetzt",
        "status_nothing_undo": "Nichts rückgängig zu machen",
        "status_undo_move": "Verschieben rückgängig gemacht",
        "err_undo_restore": "Stand konnte nicht wiederhergestellt werden:\n{exc}",
        "status_undo_doc": "Seiten wiederhergestellt ({n} Seiten)",
        "status_undo_many": "Änderung an {n} Seiten zurückgenommen",
        "status_undo_one": "Änderung an Seite {n} zurückgenommen",
        "status_rotated": "Seite {n} um {angle}° gedreht – noch nicht gespeichert",
        "status_rotated_many": "{n} Seiten um {angle}° gedreht – noch nicht gespeichert",
        "pending_crop_title": "Zuschnitt noch nicht angewendet",
        "pending_crop_text": "Die verschobenen Schnittlinien der aktuellen Seite wurden noch nicht angewendet.\nMöchten Sie den Zuschnitt vor dem Speichern auf diese Seite anwenden?",
        "save_suffix": "_zugeschnitten.pdf",
        "enc_warn_title": "Passwortschutz entfällt",
        "enc_warn_text": "Das ursprüngliche PDF war passwortgeschützt. Beim Überschreiben wird die Datei ohne Passwortschutz gespeichert.\nMöchten Sie trotzdem überschreiben?",
        "enc_warn_copy_text": "Das ursprüngliche PDF war passwortgeschützt. Die neue Kopie wird ohne Passwortschutz gespeichert.\nMöchten Sie fortfahren?",
        "saved_title": "Gespeichert",
        "saved_text": "Das PDF wurde gespeichert:\n{path}",
        "status_saved": "Gespeichert: {path}",
        "save_err_title": "Speichern",
        "save_err_text": "Speichern fehlgeschlagen:\n{exc}",
    },
    "en": {
        "subtitle": "Crop · Rotate · Reorder",
        "open": "Open",
        "open_tip": "Open PDF (Ctrl+O) – or drop a file into the window",
        "save_as": "Save As",
        "save_tip": "Save as a new PDF file (Ctrl+S)",
        "undo": "Undo",
        "undo_tip": "Undo last action (Ctrl+Z)",
        "zoom_out_tip": "Zoom out",
        "zoom_cur_tip": "Current zoom level",
        "zoom_in_tip": "Zoom in",
        "fit": "Fit",
        "fit_tip": "Fit full page to window",
        "theme_to_light": "Switch to light theme",
        "theme_to_dark": "Switch to dark theme",
        "setup_tip": "Settings: language, theme, crop line color and width",
        "about_tip": "About PDF-CUT: copyright, license and libraries",
        "sec_pages": "PAGES",
        "pages_tip": "Drag pages to reorder. Select multiple pages with Ctrl/Shift. Right-click for options.",
        "no_file": "No file loaded",
        "no_pages": "No pages",
        "page_n": "Page {n}",
        "page_of": "Page {i} of {n}",
        "page_empty": "Page –",
        "size_fmt": "Size {size}",
        "size_empty": "Size –",
        "pages_info_one": "1 page · {size}",
        "pages_info_many": "{n} pages · {size}",
        "hover_right": "Rotate page right",
        "hover_left": "Rotate page left",
        "hover_delete": "Remove page",
        "sec_crop": "CROP",
        "side_top": "Top",
        "side_bottom": "Bottom",
        "side_left": "Left",
        "side_right": "Right",
        "spin_tip": "Distance of the crop line from the page edge: {side}",
        "apply_crop": "Apply crop",
        "apply_selected": "Apply to {n} selected",
        "apply_all": "Apply to all pages",
        "apply_all_tip": "Applies the current crop lines – or right after “Apply crop”, the same crop – to all pages.",
        "full_page": "Full page",
        "sec_orient": "ORIENTATION",
        "rotate_tip": "Rotate current page",
        "rotate_selected_tip": "Rotate {n} selected pages",
        "panel_hint": "Drag the four crop lines to the desired position. Double-click to apply the crop. Cropped content outside the lines is permanently removed from the pages.",
        "ready": "Ready",
        "welcome_title": "Drop or open a PDF here",
        "welcome_sub": "Supports cropping single or all pages.",
        "welcome_btn": "Choose PDF",
        "setup_title": "Settings",
        "setup_lang": "Language",
        "setup_design": "Theme",
        "design_light": "Light",
        "design_dark": "Dark",
        "setup_line_color": "Crop line color",
        "setup_line_width": "Crop line width",
        "setup_updates": "Updates",
        "setup_check_updates": "Check GitHub for updates on startup",
        "color_Weinrot": "Burgundy",
        "color_Knallrot": "Bright Red",
        "color_Blau": "Blue",
        "color_Schwarz": "Black",
        "width_Dünn": "Thin",
        "width_Mittel": "Medium",
        "width_Dick": "Thick",
        "close": "Close",
        "about_title": "About PDF-CUT",
        "about_desc": "Crop, rotate and reorder PDF pages.",
        "donate_q": "Do you like this program?",
        "donate_text": "A lot of time, passion – and quite a bit of coffee – goes into this project. Everything here stays free. If you’d like to support my work, you can easily buy me a coffee via PayPal.",
        "donate_closing": "Every euro or CHF franc helps and motivates!",
        "donate_btn": "Buy me a coffee (PayPal)",
        "about_agpl": "Free software under the GNU AGPL, version 3 or later. Provided without any warranty. The source code is included in the “Quellcode” folder.",
        "about_libs": "Uses PySide6/Qt (LGPLv3) and PyMuPDF (AGPLv3). Full third-party licenses are included in the “Drittlizenzen” folder.",
        "about_agpl_src": "Free software under the GNU AGPL, version 3 or later. Provided without any warranty.",
        "about_libs_src": "Uses PySide6/Qt (LGPLv3) and PyMuPDF (AGPLv3). Source and license notes are listed in “lizenzen/QUELLEN.md”.",
        "show_license": "Show license",
        "check_updates": "Check for updates",
        "checking_updates": "Checking…",
        "update_title": "Update check",
        "update_available": "A new version of PDF-CUT is available on GitHub:\n\nInstalled: v{current}\nAvailable: {latest}\n\nWould you like to open the download page in your browser?",
        "update_open_btn": "Open download",
        "update_later_btn": "Later",
        "update_current": "PDF-CUT v{current} is up to date.",
        "update_error": "Could not check GitHub for updates (no internet connection or no release published yet).",
        "license_title": "License",
        "license_missing": "The license file is missing. You can find the text at https://www.gnu.org/licenses/agpl-3.0.txt",
        "unsaved_title": "Unsaved changes",
        "unsaved_text": "There are unsaved changes. Would you like to save them first?",
        "dlg_open_title": "Open PDF",
        "dlg_filter_open": "PDF files (*.pdf);;All files (*)",
        "dlg_filter_save": "PDF files (*.pdf)",
        "dlg_save_title": "Save PDF",
        "dlg_add_title": "Add pages from PDF",
        "err_open": "Could not open file:\n{exc}",
        "err_not_pdf": "This file is not a PDF document and cannot be cropped.",
        "err_add_not_pdf": "The selected file is not a PDF document.",
        "pw_title": "Password",
        "pw_open": "This PDF is password-protected.\nPassword:",
        "pw_add": "The PDF to insert is password-protected.\nPassword:",
        "pw_wrong": "The password is incorrect.",
        "err_no_pages": "This PDF contains no pages.",
        "err_add_no_pages": "The selected PDF contains no pages.",
        "status_loaded": "{n} pages loaded",
        "menu_remove": "Remove {n} page(s)",
        "menu_rot_right": "Rotate 90° right",
        "menu_rot_left": "Rotate 90° left",
        "menu_rot_180": "Rotate 180°",
        "menu_up": "Move up",
        "menu_down": "Move down",
        "menu_blank": "Insert blank page after",
        "menu_import": "Add pages from PDF…",
        "remove_title": "Remove page",
        "remove_multi_title": "Remove pages",
        "remove_keep_one": "At least one page must remain.",
        "remove_confirm": "Really remove {n} selected page(s)?",
        "status_removed_one": "Page {n} removed – not yet saved, press Ctrl+Z to undo",
        "status_removed_many": "{n} page(s) removed – not yet saved",
        "status_moved": "{n} page(s) moved – not yet saved",
        "status_blank": "Blank page inserted – not yet saved",
        "add_title": "Add PDF",
        "err_insert": "Could not insert pages:\n{exc}",
        "status_added": "{n} page(s) added from {name} – not yet saved",
        "status_bar": "{name}  ·  Page {i}/{n}  ·  {size}  ·  {rot}°",
        "status_full_page": "Full page selected for cropping",
        "crop_title": "Crop",
        "crop_hint_first": "Please adjust the crop lines on the page first.",
        "status_no_crop_change": "No crop lines moved",
        "status_no_other_pages": "Crop is already applied to all pages",
        "crop_skipped": " ({n} skipped)",
        "status_cropped": "Crop applied to {n} page(s){extra} – not yet saved",
        "err_crop_too_big": "The crop area is too large for the target page(s) and could not be applied.",
        "status_lines_reset": "Crop lines reset",
        "status_nothing_undo": "Nothing to undo",
        "status_undo_move": "Page move undone",
        "err_undo_restore": "Could not restore previous state:\n{exc}",
        "status_undo_doc": "Pages restored ({n} pages)",
        "status_undo_many": "Changes on {n} pages undone",
        "status_undo_one": "Change on page {n} undone",
        "status_rotated": "Page {n} rotated by {angle}° – not yet saved",
        "status_rotated_many": "{n} pages rotated by {angle}° – not yet saved",
        "pending_crop_title": "Crop not yet applied",
        "pending_crop_text": "The moved crop lines on the current page have not been applied yet.\nWould you like to apply the crop to this page before saving?",
        "save_suffix": "_cropped.pdf",
        "enc_warn_title": "Password protection will be removed",
        "enc_warn_text": "The original PDF was password-protected. Overwriting will save the file without password protection.\nOverwrite anyway?",
        "enc_warn_copy_text": "The original PDF was password-protected. The new copy will be saved without password protection.\nContinue anyway?",
        "saved_title": "Saved",
        "saved_text": "The PDF has been saved:\n{path}",
        "status_saved": "Saved: {path}",
        "save_err_title": "Save",
        "save_err_text": "Saving failed:\n{exc}",
    },
}


def tr(lang: str, key: str, **kwargs) -> str:
    table = STRINGS.get(lang, STRINGS[DEFAULT_LANGUAGE])
    text = table.get(key, STRINGS[DEFAULT_LANGUAGE].get(key, key))
    return text.format(**kwargs) if kwargs else text


APP_VERSION = "1.0.0"
GITHUB_REPO = "Mastertac2000/PDF-Cut"
GITHUB_API_LATEST = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
GITHUB_RELEASES_URL = f"https://github.com/{GITHUB_REPO}/releases/latest"

PT_TO_MM = 25.4 / 72.0
MM_TO_PT = 72.0 / 25.4
RENDER_ZOOM = 2.0          # Renderauflösung der Vorschau (2 = 144 dpi)
MAX_RENDER_DIM = 4096      # Obergrenze der Vorschaupixmap in Pixeln (schützt vor OOM bei A0/CAD-PDFs)
MIN_VIEW_ZOOM = 0.05       # Kleinste zulässige Ansichtsskalierung
MAX_VIEW_ZOOM = 12.0       # Größte zulässige Ansichtsskalierung
MIN_CROP_PX = 24           # kleinste Zuschnittgröße in Szenenpixeln
LOGO_PX = 52               # Logogröße neben dem Schriftzug
MAX_DOC_UNDO = 10          # so viele PDF-Stände merkt sich „Rückgängig“ beim Entfernen und Einfügen


def parse_version(tag: str) -> tuple[int, ...]:
    """Wandelt einen Versions-Tag wie 'v1.2.3' oder '1.0' in ein vergleichbares Zahlen-Tupel um."""
    nums = [int(n) for n in re.findall(r"\d+", tag or "")]
    return tuple(nums) if nums else (0,)


def is_newer_version(latest_tag: str, current: str = APP_VERSION) -> bool:
    """True, wenn latest_tag numerisch neuer ist als current (z. B. v1.0.1 > 1.0.0)."""
    a = parse_version(latest_tag)
    b = parse_version(current)
    n = max(len(a), len(b))
    return a + (0,) * (n - len(a)) > b + (0,) * (n - len(b))


def fetch_latest_release(url: str = GITHUB_API_LATEST, timeout: float = 5.0) -> tuple[str, str]:
    """Fragt das neueste GitHub-Release ab und gibt (tag_name, sichere_download_url) zurück."""
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"PDF-CUT/{APP_VERSION}",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    tag = str(data.get("tag_name") or "").strip()
    if not tag:
        raise ValueError("Kein Versions-Tag in GitHub-Antwort")
    html_url = str(data.get("html_url") or "").strip()
    if not html_url.startswith(f"https://github.com/{GITHUB_REPO}"):
        html_url = GITHUB_RELEASES_URL
    return tag, html_url


class UpdateCheckThread(QThread):
    """Prüft im Hintergrund ohne GUI-Blockade auf eine neuere GitHub-Version."""

    finished_check = Signal(str, str, str)   # status ("update"|"current"|"error"), tag/msg, url

    def __init__(self, parent=None):
        super().__init__(parent)

    def run(self):
        try:
            tag, url = fetch_latest_release()
            if is_newer_version(tag, APP_VERSION):
                self.finished_check.emit("update", tag, url)
            else:
                self.finished_check.emit("current", tag, url)
        except (urllib.error.URLError, TimeoutError, ValueError, OSError) as exc:
            self.finished_check.emit("error", str(exc), GITHUB_RELEASES_URL)


def resource_path(*parts: str) -> str:
    """Pfad zu mitgelieferten Ressourcen – funktioniert direkt, als Python-Paket, im Flatpak und im PyInstaller-Paket."""
    candidates: list[str] = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(os.path.join(meipass, *parts))
    src_dir = os.path.dirname(os.path.abspath(__file__))
    candidates.append(os.path.join(src_dir, *parts))
    candidates.append(os.path.join(sys.prefix, "share", "pdf-cut", *parts))
    candidates.append(os.path.join("/app/share/pdf-cut", *parts))
    for path in candidates:
        if os.path.exists(path):
            return path
    return candidates[0]


def margins_to_pdf_rect(
    page: pymupdf.Page, top: float, bottom: float, left: float, right: float
) -> pymupdf.Rect | None:
    """Rechnet sichtbare Ränder (oben/unten/links/rechts in pt) in eine gültige CropBox der Seite um."""
    vis = page.rect
    x0, y0 = left, top
    x1, y1 = vis.width - right, vis.height - bottom
    if x1 - x0 < 2.0 or y1 - y0 < 2.0:
        return None
    derot = page.derotation_matrix
    origin = (page.cropbox.x0, page.cropbox.y0)
    pts = [
        pymupdf.Point(px, py) * derot + pymupdf.Point(*origin)
        for px, py in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))
    ]
    rect = pymupdf.Rect(
        min(p.x for p in pts), min(p.y for p in pts),
        max(p.x for p in pts), max(p.y for p in pts),
    )
    # Schneiden mit der bestehenden CropBox garantiert auch bei verschobener MediaBox gültige Grenzen
    rect = rect & page.cropbox
    if rect.width < 2.0 or rect.height < 2.0:
        return None
    return rect


def redact_outside_margins(page: pymupdf.Page, target_crop: pymupdf.Rect) -> None:
    """Entfernt Inhalte, Annotationen, Links und vorherige Außenränder außerhalb von target_crop dauerhaft."""
    mb = pymupdf.Rect(page.mediabox)
    full_box = pymupdf.Rect(mb.x0, 0.0, mb.x1, mb.height)
    try:
        # Temporär auf die volle MediaBox aufweiten, damit auch zuvor ausgeblendete Außenränder gelöscht werden
        page.set_cropbox(full_box)
    except ValueError:
        pass

    # PyMuPDF erwartet Schwärzungen und Kommentare in ungedrehten Seitenkoordinaten,
    # Links dagegen in gedrehten (sichtbaren). Darum beide Fassungen des Ausschnitts bilden.
    origin = pymupdf.Point(page.cropbox.x0, page.cropbox.y0)
    w, h = page.cropbox.width, page.cropbox.height
    keep_unrot = pymupdf.Rect(
        target_crop.x0 - origin.x, target_crop.y0 - origin.y,
        target_crop.x1 - origin.x, target_crop.y1 - origin.y,
    ) & pymupdf.Rect(0, 0, w, h)
    keep_vis = (keep_unrot * page.rotation_matrix) & page.rect

    for annot in list(page.annots() or []):
        if not keep_unrot.contains(annot.rect):
            page.delete_annot(annot)
    for link in list(page.get_links() or []):
        link_rect = link.get("from")
        if link_rect is not None and not keep_vis.contains(pymupdf.Rect(link_rect)):
            page.delete_link(link)

    strips = (
        pymupdf.Rect(0, 0, w, keep_unrot.y0),
        pymupdf.Rect(0, keep_unrot.y1, w, h),
        pymupdf.Rect(0, keep_unrot.y0, keep_unrot.x0, keep_unrot.y1),
        pymupdf.Rect(keep_unrot.x1, keep_unrot.y0, w, keep_unrot.y1),
    )
    added = False
    for strip in strips:
        if strip.width > 0.5 and strip.height > 0.5:
            page.add_redact_annot(strip, fill=False)
            added = True
    if added:
        page.apply_redactions(
            images=pymupdf.PDF_REDACT_IMAGE_PIXELS,
            graphics=getattr(pymupdf, "PDF_REDACT_LINE_ART_REMOVE_IF_COVERED", 1),
        )


def fmt_page_size(page: pymupdf.Page) -> str:
    r = page.rect
    return f"{r.width * PT_TO_MM:.0f} × {r.height * PT_TO_MM:.0f} mm"


def new_page_order(count: int, rows: list[int], target: int) -> list[int]:
    """Neue Seitenfolge, wenn die Seiten „rows“ vor die bisherige Position „target“ wandern."""
    moved = sorted(rows)
    rest = [i for i in range(count) if i not in moved]
    insert_at = target - sum(row < target for row in moved)
    return rest[:insert_at] + moved + rest[insert_at:]


# ---------------------------------------------------------------------------
# Seitenleiste mit verschiebbaren Seiten
# ---------------------------------------------------------------------------

def page_tool_icon(kind: str, color: str) -> QIcon:
    """Liniensymbol für die Seitenleiste: „right“, „left“ oder „delete“."""
    pixmap = QPixmap(48, 48)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.scale(2.4, 2.4)                 # Gezeichnet wird in einem Raster von 20 × 20
    painter.setPen(QPen(QColor(color), 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    painter.setBrush(Qt.NoBrush)

    if kind == "delete":
        c = QColor(color)
        # Moderner abgerundeter Papierkorb mit weicher Kontur, zarter Füllung & geschwungenem Griff
        fill = QColor(c)
        fill.setAlpha(34)

        body = QPainterPath()
        body.moveTo(5.6, 6.8)
        body.lineTo(14.4, 6.8)
        body.lineTo(13.7, 15.6)
        body.quadTo(13.55, 17.2, 11.9, 17.2)
        body.lineTo(8.1, 17.2)
        body.quadTo(6.45, 17.2, 6.3, 15.6)
        body.closeSubpath()

        painter.setPen(Qt.NoPen)
        painter.setBrush(fill)
        painter.drawPath(body)

        painter.setPen(QPen(c, 1.55, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(body)

        # Abgerundeter Deckel mit kleinem Bogengriff
        lid = QPainterPath()
        lid.moveTo(4.0, 6.2)
        lid.lineTo(16.0, 6.2)
        lid.moveTo(7.7, 6.0)
        lid.cubicTo(7.7, 3.6, 12.3, 3.6, 12.3, 6.0)
        painter.drawPath(lid)

        # Drei saubere Rillen im Korpus
        painter.setPen(QPen(c, 1.3, Qt.SolidLine, Qt.RoundCap))
        painter.drawLine(QPointF(8.1, 9.4), QPointF(8.4, 14.5))
        painter.drawLine(QPointF(10.0, 9.4), QPointF(10.0, 14.5))
        painter.drawLine(QPointF(11.9, 9.4), QPointF(11.6, 14.5))
    else:
        if kind == "left":                  # Gespiegelt ergibt sich die Gegenrichtung
            painter.translate(20, 0)
            painter.scale(-1, 1)
        radius, end_angle = 6.2, math.radians(25)
        path = QPainterPath()
        arc = QRectF(10 - radius, 10 - radius, radius * 2, radius * 2)
        path.arcMoveTo(arc, -35)
        path.arcTo(arc, -35, -300)
        painter.drawPath(path)
        tip = QPointF(10 + radius * math.cos(end_angle), 10 - radius * math.sin(end_angle))
        heading = math.atan2(math.cos(end_angle), math.sin(end_angle))
        for spread in (math.radians(145), math.radians(-145)):
            painter.drawLine(tip, tip + QPointF(math.cos(heading + spread), math.sin(heading + spread)) * 3.6)

    painter.end()
    return QIcon(pixmap)


class PageItemDelegate(QStyledItemDelegate):
    """Zeichnet das Vorschaubild oben und die Seitenzahl zentriert darunter."""

    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        option.decorationPosition = QStyleOptionViewItem.Top
        option.displayAlignment = Qt.AlignHCenter | Qt.AlignVCenter


class PageList(QListWidget):
    """Meldet das Ablegen nur; die Reihenfolge ändert das Hauptfenster im Dokument und in der Liste."""

    pages_dropped = Signal(int)
    page_action = Signal(str, int)      # „right“, „left“ oder „delete“ und die betroffene Seite

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setItemDelegate(PageItemDelegate(self))
        self.setDragDropMode(QAbstractItemView.InternalMove)
        self.setDefaultDropAction(Qt.MoveAction)
        self.setDropIndicatorShown(True)
        self.setMouseTracking(True)

        self.hover_row = -1
        self.hover_bar = QFrame(self.viewport(), objectName="pageBar")
        bar_layout = QVBoxLayout(self.hover_bar)
        bar_layout.setContentsMargins(3, 3, 3, 3)
        bar_layout.setSpacing(1)
        self.hover_buttons = {}
        for kind in ("right", "left", "delete"):
            button = QToolButton(self.hover_bar)
            button.setIconSize(QSize(20, 20))
            button.setFocusPolicy(Qt.NoFocus)
            button.clicked.connect(lambda _checked=False, k=kind: self._hover_clicked(k))
            bar_layout.addWidget(button)
            self.hover_buttons[kind] = button
        self.set_language(DEFAULT_LANGUAGE)
        self.set_dark(False)
        self.hover_bar.hide()

    def set_language(self, lang: str):
        for kind, key in (("right", "hover_right"), ("left", "hover_left"), ("delete", "hover_delete")):
            self.hover_buttons[kind].setToolTip(tr(lang, key))

    def set_dark(self, dark: bool):
        color = "#e5e5e5" if dark else "#333333"
        del_color = "#f87171" if dark else "#dc2626"
        for kind, button in self.hover_buttons.items():
            button.setIcon(page_tool_icon(kind, del_color if kind == "delete" else color))
        background, border, hover = (
            ("#2a2a2a", "#5a5a5a", "#3d3d3d") if dark else ("#ffffff", "#b9c3d3", "#e8edf5")
        )
        self.hover_bar.setStyleSheet(
            f"QFrame#pageBar {{ background: {background}; border: 1px solid {border}; border-radius: 6px; }}"
            f"QToolButton {{ background: transparent; border: none; border-radius: 4px; padding: 2px; }}"
            f"QToolButton:hover {{ background: {hover}; }}"
        )
        self.hover_bar.adjustSize()

    def _hover_clicked(self, kind: str):
        if 0 <= self.hover_row < self.count():
            self.page_action.emit(kind, self.hover_row)

    def show_hover_bar(self, row: int):
        item = self.item(row)
        if item is None:
            return
        self.hover_row = row
        rect = self.visualItemRect(item)
        bar = self.hover_bar
        highest_x = max(2, self.viewport().width() - bar.width() - 2)
        highest_y = max(2, self.viewport().height() - bar.height() - 2)
        x = max(2, min(rect.right() - bar.width() - 6, highest_x))
        y = max(2, min(rect.center().y() - bar.height() // 2, highest_y))
        bar.move(x, y)
        bar.show()
        bar.raise_()

    def hide_hover_bar(self):
        self.hover_row = -1
        self.hover_bar.hide()

    def refresh_hover(self):
        """Richtet die Leiste nach der Mausposition aus, etwa nach dem Rollen oder Entfernen."""
        pos = self.viewport().mapFromGlobal(QCursor.pos())
        if not self.viewport().rect().contains(pos):
            self.hide_hover_bar()
            return
        item = self.itemAt(pos)
        if item is not None:
            self.show_hover_bar(self.row(item))
        elif self.hover_row >= self.count():
            self.hide_hover_bar()
        elif self.hover_row >= 0:           # Im Abstand zwischen zwei Seiten: Leiste bleibt bei ihrer Seite
            self.show_hover_bar(self.hover_row)

    def mouseMoveEvent(self, event):
        super().mouseMoveEvent(event)
        if event.buttons() == Qt.NoButton:
            item = self.itemAt(event.position().toPoint())
            if item is not None:
                self.show_hover_bar(self.row(item))

    def viewportEvent(self, event):
        if event.type() == QEvent.Leave:
            self.refresh_hover()
        return super().viewportEvent(event)

    def leaveEvent(self, event):
        self.refresh_hover()
        super().leaveEvent(event)

    def scrollContentsBy(self, dx, dy):
        super().scrollContentsBy(dx, dy)
        if self.hover_bar.isVisible():
            self.refresh_hover()

    def startDrag(self, supported_actions):
        self.hide_hover_bar()
        super().startDrag(supported_actions)

    def drop_row(self, y: int) -> int:
        for row in range(self.count()):
            if y < self.visualItemRect(self.item(row)).center().y():
                return row
        return self.count()

    def dropEvent(self, event):
        if event.source() is not self:
            event.ignore()
            return
        # IgnoreAction: Qt selbst soll keine Einträge verschieben oder entfernen
        event.setDropAction(Qt.IgnoreAction)
        event.accept()
        self.pages_dropped.emit(self.drop_row(event.position().toPoint().y()))


# ---------------------------------------------------------------------------
# Vorschau mit Zuschneide-Rechteck
# ---------------------------------------------------------------------------

class PageView(QGraphicsView):
    cropChanged = Signal(object)
    doubleClicked = Signal()
    zoomChanged = Signal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        self.setDragMode(QGraphicsView.NoDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorViewCenter)
        self.dark = False
        self.theme = THEMES[False]
        self.line_color = QColor(LINE_COLORS[DEFAULT_LINE_COLOR])
        self.line_width = LINE_WIDTHS[DEFAULT_LINE_WIDTH]
        self.setBackgroundBrush(QColor(self.theme["view_bg"]))
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)

        self.scene_ = QGraphicsScene(self)
        self.setScene(self.scene_)

        self.page_rect = QRectF()
        self.crop_rect: QRectF | None = None
        self.has_page = False
        self.render_zoom = RENDER_ZOOM

        self._mode = None          # None | "edge"
        self._edge = None
        self.hover_edge = None
        self._start_rect = QRectF()

    # -- Seite anzeigen ----------------------------------------------------

    def show_page(self, page: pymupdf.Page):
        max_dim = max(page.rect.width, page.rect.height, 1.0)
        self.render_zoom = max(0.1, min(RENDER_ZOOM, MAX_RENDER_DIM / max_dim))

        matrix = pymupdf.Matrix(self.render_zoom, self.render_zoom)
        pix = page.get_pixmap(matrix=matrix, alpha=False)
        image = QImage(
            pix.samples, pix.width, pix.height, pix.stride, QImage.Format_RGB888
        ).copy()
        pixmap = QPixmap.fromImage(image)

        self.scene_.clear()
        self.scene_.addPixmap(pixmap)
        self.page_rect = QRectF(0, 0, pixmap.width(), pixmap.height())
        self.scene_.setSceneRect(self.page_rect.adjusted(-24, -24, 24, 24))
        self.crop_rect = None
        self.has_page = True
        self.viewport().update()
        self.fit_page()

    def clear_page(self):
        self.scene_.clear()
        self.has_page = False
        self.crop_rect = None
        self.page_rect = QRectF()
        self.viewport().update()

    def fit_page(self):
        if not self.has_page:
            return
        self.fitInView(self.page_rect.adjusted(-10, -10, 10, 10), Qt.KeepAspectRatio)
        self.zoomChanged.emit(self.view_scale)

    def zoom_by(self, factor: float):
        if not self.has_page or factor <= 0:
            return
        current = self.view_scale
        target = max(MIN_VIEW_ZOOM, min(MAX_VIEW_ZOOM, current * factor))
        actual = target / current
        if abs(actual - 1.0) > 1e-4:
            self.scale(actual, actual)
        self.zoomChanged.emit(self.view_scale)

    def set_theme(self, dark: bool):
        self.dark = bool(dark)
        self.theme = THEMES[self.dark]
        self.setBackgroundBrush(QColor(self.theme["view_bg"]))
        self.viewport().update()

    # -- Eigenschaften -----------------------------------------------------

    @property
    def view_scale(self) -> float:
        scale = self.transform().m11()
        return scale if scale > 0.001 else 1.0

    def set_crop_rect(self, rect: QRectF | None, notify: bool = True):
        if rect is None:
            self.crop_rect = None
        else:
            self.crop_rect = self.clamp_rect(rect)
        self.viewport().update()
        if notify:
            self.cropChanged.emit(self.crop_rect)

    def crop_margins_pt(self) -> tuple[float, float, float, float] | None:
        """Aktuelle sichtbare Schnittabstände (oben, unten, links, rechts) in PDF-Punkten."""
        if not self.has_page or self.crop_rect is None:
            return None
        z = self.render_zoom
        p = self.page_rect
        r = self.crop_rect
        return (
            max(0.0, (r.top() - p.top()) / z),
            max(0.0, (p.bottom() - r.bottom()) / z),
            max(0.0, (r.left() - p.left()) / z),
            max(0.0, (p.right() - r.right()) / z),
        )

    def has_modified_crop(self) -> bool:
        """True, wenn mindestens eine Schnittlinie vom Seitenrand weggezogen wurde."""
        if not self.has_page or self.crop_rect is None:
            return False
        p = self.page_rect
        r = self.crop_rect
        return (
            abs(r.left() - p.left()) > 0.5
            or abs(r.top() - p.top()) > 0.5
            or abs(r.right() - p.right()) > 0.5
            or abs(r.bottom() - p.bottom()) > 0.5
        )

    # -- Geometrie ---------------------------------------------------------

    def min_crop_size(self) -> tuple[float, float]:
        return (
            min(MIN_CROP_PX, max(1.0, self.page_rect.width())),
            min(MIN_CROP_PX, max(1.0, self.page_rect.height())),
        )

    def clamp_rect(self, rect: QRectF) -> QRectF:
        page = self.page_rect
        if page.isEmpty():
            return QRectF()
        min_w, min_h = self.min_crop_size()
        r = QRectF(rect).normalized()

        if r.width() < min_w:
            r.setWidth(min_w)
        if r.height() < min_h:
            r.setHeight(min_h)

        left = max(page.left(), min(r.left(), page.right() - min_w))
        right = min(page.right(), max(r.right(), left + min_w))
        top = max(page.top(), min(r.top(), page.bottom() - min_h))
        bottom = min(page.bottom(), max(r.bottom(), top + min_h))
        return QRectF(left, top, right - left, bottom - top)

    def hit_edge(self, pos: QPointF) -> str | None:
        """Naechste der vier Ziehlinien unter der Maus."""
        if self.crop_rect is None:
            return None

        tol = 10 / self.view_scale
        r = self.crop_rect
        candidates = []

        if r.left() - tol <= pos.x() <= r.right() + tol:
            candidates.append(("top", abs(pos.y() - r.top())))
            candidates.append(("bottom", abs(pos.y() - r.bottom())))
        if r.top() - tol <= pos.y() <= r.bottom() + tol:
            candidates.append(("left", abs(pos.x() - r.left())))
            candidates.append(("right", abs(pos.x() - r.right())))

        candidates = [c for c in candidates if c[1] <= tol]
        if not candidates:
            return None
        candidates.sort(key=lambda c: c[1])
        return candidates[0][0]

    def drag_edge(self, rect: QRectF, edge: str, pos: QPointF) -> QRectF:
        page = self.page_rect
        min_w, min_h = self.min_crop_size()
        x0, y0, x1, y1 = rect.left(), rect.top(), rect.right(), rect.bottom()
        # Kanten stoppen sauber vor der gegenüberliegenden Linie statt sich zu überkreuzen
        if edge == "top":
            y0 = max(page.top(), min(pos.y(), y1 - min_h))
        elif edge == "bottom":
            y1 = min(page.bottom(), max(pos.y(), y0 + min_h))
        elif edge == "left":
            x0 = max(page.left(), min(pos.x(), x1 - min_w))
        elif edge == "right":
            x1 = min(page.right(), max(pos.x(), x0 + min_w))
        return QRectF(x0, y0, x1 - x0, y1 - y0)

    # -- Maus --------------------------------------------------------------

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton or not self.has_page:
            super().mousePressEvent(event)
            return

        pos = self.mapToScene(event.position().toPoint())
        if not self.page_rect.adjusted(-26, -26, 26, 26).contains(pos):
            super().mousePressEvent(event)
            return

        edge = self.hit_edge(pos)
        if edge is None:
            super().mousePressEvent(event)
            return

        self._mode = "edge"
        self._edge = edge
        self._start_rect = QRectF(self.crop_rect)
        event.accept()

    def mouseMoveEvent(self, event):
        pos = self.mapToScene(event.position().toPoint())

        if self._mode == "edge" and self.crop_rect is not None:
            self.crop_rect = self.drag_edge(self._start_rect, self._edge, pos)
            self.viewport().update()
            self.cropChanged.emit(self.crop_rect)
            event.accept()
            return

        if self.has_page:
            edge = self.hit_edge(pos)
            if edge in ("top", "bottom"):
                self.viewport().setCursor(Qt.SizeVerCursor)
            elif edge in ("left", "right"):
                self.viewport().setCursor(Qt.SizeHorCursor)
            else:
                self.viewport().setCursor(Qt.ArrowCursor)

            if edge != self.hover_edge:
                self.hover_edge = edge
                self.viewport().update()

        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._mode:
            self._mode = None
            self._edge = None
            if self.crop_rect is not None:
                self.cropChanged.emit(self.crop_rect)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() != Qt.LeftButton or not self.has_page:
            super().mouseDoubleClickEvent(event)
            return

        pos = self.mapToScene(event.position().toPoint())
        if not self.page_rect.adjusted(-20, -20, 20, 20).contains(pos):
            super().mouseDoubleClickEvent(event)
            return

        self._mode = None
        self._edge = None
        if self.crop_rect is not None:
            self.doubleClicked.emit()
        event.accept()

    def drawBackground(self, painter: QPainter, rect: QRectF):
        painter.fillRect(rect, QColor(self.theme["view_bg"]))
        if self.has_page:
            painter.setPen(Qt.NoPen)
            painter.setBrush(self.theme["shadow"])
            painter.drawRoundedRect(
                self.page_rect.adjusted(-5, -3, 7, 9), 6, 6
            )
            painter.setBrush(self.theme["paper_edge"])
            painter.drawRect(self.page_rect)

    def drawForeground(self, painter: QPainter, rect: QRectF):
        if not self.has_page or self.crop_rect is None:
            return

        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        scale = self.view_scale
        crop = self.crop_rect
        page = self.page_rect

        # Bereich ausserhalb des Schnitts dezent abdunkeln
        path = QPainterPath()
        path.setFillRule(Qt.OddEvenFill)
        path.addRect(page)
        path.addRect(crop)
        painter.fillPath(path, self.theme["overlay"])

        # Vier einzelne Ziehlinien, die ueber die Seite hinauslaufen
        ext = 18 / scale
        active = self.hover_edge
        if self._mode == "edge" and self._edge:
            active = self._edge

        lines = [
            ("top", QPointF(crop.left() - ext, crop.top()),
                    QPointF(crop.right() + ext, crop.top())),
            ("bottom", QPointF(crop.left() - ext, crop.bottom()),
                       QPointF(crop.right() + ext, crop.bottom())),
            ("left", QPointF(crop.left(), crop.top() - ext),
                     QPointF(crop.left(), crop.bottom() + ext)),
            ("right", QPointF(crop.right(), crop.top() - ext),
                      QPointF(crop.right(), crop.bottom() + ext)),
        ]

        for name, p1, p2 in lines:
            is_active = active == name
            pen = QPen(self.line_color)
            pen.setWidthF(self.line_width * (2 if is_active else 1) / scale)
            pen.setCapStyle(Qt.RoundCap)
            painter.setPen(pen)
            painter.drawLine(p1, p2)

        # Greifbalken in der Mitte der Linien
        grip_len = 28 / scale
        grip_w = 4 / scale
        cx, cy = crop.center().x(), crop.center().y()
        painter.setPen(Qt.NoPen)
        painter.setBrush(self.line_color)
        painter.drawRoundedRect(
            QRectF(cx - grip_len / 2, crop.top() - grip_w / 2, grip_len, grip_w),
            3 / scale, 3 / scale)
        painter.drawRoundedRect(
            QRectF(cx - grip_len / 2, crop.bottom() - grip_w / 2, grip_len, grip_w),
            3 / scale, 3 / scale)
        painter.drawRoundedRect(
            QRectF(crop.left() - grip_w / 2, cy - grip_len / 2, grip_w, grip_len),
            3 / scale, 3 / scale)
        painter.drawRoundedRect(
            QRectF(crop.right() - grip_w / 2, cy - grip_len / 2, grip_w, grip_len),
            3 / scale, 3 / scale)

        painter.restore()

    def leaveEvent(self, event):
        if self.hover_edge is not None:
            self.hover_edge = None
            self.viewport().update()
        super().leaveEvent(event)

    def wheelEvent(self, event):
        if event.modifiers() & Qt.ControlModifier:
            self.zoom_by(1.15 if event.angleDelta().y() > 0 else 1 / 1.15)
            event.accept()
        else:
            super().wheelEvent(event)


# ---------------------------------------------------------------------------
# Hauptfenster
# ---------------------------------------------------------------------------

QSS_LIGHT = """
* {
    font-family: "Inter", "Noto Sans", "Segoe UI", "DejaVu Sans", sans-serif;
    font-size: 13px;
    color: #1f2937;
}
QMainWindow, QWidget#root {
    background: #f3f5f9;
}
QFrame#toolbar, QFrame#panel, QFrame#canvasPanel {
    background: #ffffff;
    border: 1px solid #e3e8ef;
    border-radius: 14px;
}
QLabel#title {
    font-size: 18px;
    font-weight: 800;
    letter-spacing: -0.3px;
    color: #0f172a;
}
QLabel#versionBadge {
    font-size: 10px;
    font-weight: 700;
    color: #2563eb;
    background: #eef4ff;
    border: 1px solid #dbe7ff;
    border-radius: 6px;
    padding: 1px 6px;
}
QLabel#subtitle {
    font-size: 11.5px;
    font-weight: 500;
    color: #64748b;
}
QLabel#section {
    font-size: 11px;
    font-weight: 700;
    color: #8a94a6;
    letter-spacing: 1px;
}
QLabel#hint {
    color: #6b7280;
    font-size: 11px;
}
QLabel#value {
    color: #1f2937;
    font-weight: 600;
}
QPushButton {
    background: #ffffff;
    border: 1px solid #d7dce5;
    border-radius: 9px;
    padding: 8px 13px;
    font-weight: 600;
    outline: none;
}
QPushButton:hover {
    background: #f7f9fc;
    border-color: #b9c3d3;
}
QPushButton:pressed {
    background: #eef2f7;
}
QPushButton:disabled {
    color: #b6bfcc;
    background: #fafbfc;
}
QPushButton#primary {
    background: #2563eb;
    border: 1px solid #2563eb;
    color: #ffffff;
}
QPushButton#primary:hover {
    background: #1d4ed8;
    border-color: #1d4ed8;
}
QPushButton#soft {
    background: #eef4ff;
    border: 1px solid #dbe7ff;
    color: #1d4ed8;
}
QPushButton#soft:hover {
    background: #e2ecff;
}
QPushButton#primary:disabled {
    background: #c4d4f4;
    border-color: #c4d4f4;
    color: #ffffff;
}
QPushButton#soft:disabled {
    background: #f4f6fa;
    border-color: #e8ecf2;
    color: #b6bfcc;
}
QPushButton:checked {
    background: #2563eb;
    border-color: #2563eb;
    color: #ffffff;
}
QPushButton#tool, QPushButton#iconBtn, QPushButton#zoomBtn {
    background: transparent;
    border: 1px solid transparent;
    border-radius: 9px;
    color: #374151;
}
QPushButton#tool { padding: 8px 12px; }
QPushButton#iconBtn { padding: 0; }
QPushButton#zoomBtn { padding: 5px 9px; border-radius: 7px; min-width: 18px; }
QPushButton#tool:hover, QPushButton#iconBtn:hover, QPushButton#zoomBtn:hover {
    background: #f1f4f9;
    border-color: #e3e8ef;
}
QPushButton#tool:pressed, QPushButton#iconBtn:pressed, QPushButton#zoomBtn:pressed {
    background: #e6ebf3;
}
QPushButton#tool:disabled, QPushButton#zoomBtn:disabled {
    background: transparent;
    border-color: transparent;
    color: #b6bfcc;
}
QPushButton#iconBtn:checked {
    background: transparent;
    border-color: transparent;
}
QFrame#zoomGroup {
    background: #f6f8fb;
    border: 1px solid #e3e8ef;
    border-radius: 10px;
}
QFrame#toolSep {
    background: #e3e8ef;
    border: none;
}
QLabel#zoomLabel {
    color: #374151;
    font-weight: 600;
    min-width: 48px;
    padding: 0 2px;
}
QListWidget {
    background: transparent;
    border: none;
    outline: none;
}
QListWidget::item {
    padding: 6px;
    border-radius: 10px;
    color: #4b5563;
}
QListWidget::item:selected {
    background: #eef4ff;
    color: #1d4ed8;
}
QListWidget::item:hover {
    background: #f7f9fc;
}
QDoubleSpinBox {
    background: #ffffff;
    border: 1px solid #d7dce5;
    border-radius: 8px;
    padding: 5px 7px;
}
QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {
    width: 0;
    border: none;
}
QDoubleSpinBox:focus {
    border: 1px solid #2563eb;
}
QDoubleSpinBox:disabled {
    background: #fafbfc;
    color: #b6bfcc;
    border-color: #e8ecf2;
}
QScrollBar:vertical {
    background: transparent;
    width: 10px;
    margin: 2px;
}
QScrollBar::handle:vertical {
    background: #cfd6e0;
    border-radius: 4px;
    min-height: 30px;
}
QScrollBar::handle:vertical:hover {
    background: #b6c0ce;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}
QScrollBar:horizontal {
    background: transparent;
    height: 10px;
    margin: 2px;
}
QScrollBar::handle:horizontal {
    background: #cfd6e0;
    border-radius: 4px;
    min-width: 30px;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0;
}
QStatusBar {
    background: transparent;
    color: #6b7280;
}
QMenu {
    background: #ffffff;
    border: 1px solid #e3e8ef;
    border-radius: 10px;
    padding: 6px;
}
QMenu::item {
    padding: 7px 16px;
    border-radius: 6px;
    color: #1f2937;
}
QMenu::item:selected {
    background: #eef4ff;
    color: #1d4ed8;
}
QMenu::separator {
    height: 1px;
    background: #eef1f5;
    margin: 4px 8px;
}
QDialog#setupDialog, QMessageBox {
    background: #ffffff;
}
QDialog#setupDialog QComboBox {
    background: #ffffff;
    border: 1px solid #d7dce5;
    border-radius: 6px;
    padding: 4px 8px;
}
QDialog#setupDialog QComboBox QAbstractItemView {
    background: #ffffff;
    selection-background-color: #2563eb;
    selection-color: #ffffff;
}
QMessageBox QLabel {
    color: #1f2937;
}
QFrame#dropZone {
    border: 2px dashed #d4d4d4;
    border-radius: 16px;
    background: #fbfcfe;
}
QLabel#dropIcon {
    font-size: 34px;
    color: #94a3b8;
}
QLabel#dropTitle {
    font-size: 16px;
    font-weight: 700;
    color: #3f3f3f;
}
"""



DIALOG_QSS_LIGHT = """
QFileDialog, QFileDialog QWidget {
    background: #ffffff;
    color: #1f2937;
}
QFileDialog QLabel, QFileDialog QCheckBox, QFileDialog QRadioButton {
    background: transparent;
    color: #1f2937;
}
QFileDialog QLineEdit {
    background: #ffffff;
    color: #1f2937;
    border: 1px solid #d7dce5;
    border-radius: 8px;
    padding: 6px 8px;
    selection-background-color: #2563eb;
    selection-color: #ffffff;
}
QFileDialog QComboBox {
    background: #ffffff;
    color: #1f2937;
    border: 1px solid #d7dce5;
    border-radius: 8px;
    padding: 5px 8px;
}
QFileDialog QComboBox QAbstractItemView {
    background: #ffffff;
    color: #1f2937;
    border: 1px solid #d7dce5;
    selection-background-color: #eef4ff;
    selection-color: #1d4ed8;
}
QFileDialog QPushButton {
    background: #ffffff;
    color: #1f2937;
    border: 1px solid #d7dce5;
    border-radius: 8px;
    padding: 6px 14px;
    font-weight: 600;
}
QFileDialog QPushButton:hover { background: #f7f9fc; }
QFileDialog QPushButton:disabled { color: #b6bfcc; background: #fafbfc; }
QFileDialog QPushButton:default {
    background: #2563eb;
    color: #ffffff;
    border-color: #2563eb;
}
QFileDialog QListView, QFileDialog QTreeView {
    background: #ffffff;
    color: #1f2937;
    border: 1px solid #e3e8ef;
    border-radius: 10px;
    alternate-background-color: #f8fafc;
}
QFileDialog QListView::item, QFileDialog QTreeView::item {
    padding: 4px;
    color: #1f2937;
}
QFileDialog QListView::item:selected, QFileDialog QTreeView::item:selected {
    background: #eef4ff;
    color: #1d4ed8;
}
QFileDialog QHeaderView::section {
    background: #f7f9fc;
    color: #6b7280;
    border: none;
    border-bottom: 1px solid #e3e8ef;
    padding: 5px;
}
QFileDialog QToolButton {
    background: transparent;
    color: #4b5563;
    border: none;
    border-radius: 6px;
    padding: 4px;
}
QFileDialog QToolButton:hover { background: #eef4ff; }
QFileDialog QScrollBar:vertical {
    background: transparent;
    width: 10px;
    margin: 2px;
}
QFileDialog QScrollBar::handle:vertical {
    background: #cfd6e0;
    border-radius: 4px;
    min-height: 30px;
}
QFileDialog QScrollBar::add-line:vertical,
QFileDialog QScrollBar::sub-line:vertical { height: 0; }
QFileDialog QScrollBar:horizontal {
    background: transparent;
    height: 10px;
    margin: 2px;
}
QFileDialog QScrollBar::handle:horizontal {
    background: #cfd6e0;
    border-radius: 4px;
    min-width: 30px;
}
QFileDialog QScrollBar::add-line:horizontal,
QFileDialog QScrollBar::sub-line:horizontal { width: 0; }
"""



DIALOG_QSS_DARK = """
QFileDialog, QFileDialog QWidget {
    background: #1a1a1a;
    color: #f2f2f2;
}
QFileDialog QLabel, QFileDialog QCheckBox, QFileDialog QRadioButton {
    background: transparent;
    color: #f2f2f2;
}
QFileDialog QLineEdit {
    background: #161616;
    color: #f2f2f2;
    border: 1px solid #333333;
    border-radius: 8px;
    padding: 6px 8px;
    selection-background-color: #2563eb;
    selection-color: #ffffff;
}
QFileDialog QComboBox {
    background: #161616;
    color: #f2f2f2;
    border: 1px solid #333333;
    border-radius: 8px;
    padding: 5px 8px;
}
QFileDialog QComboBox QAbstractItemView {
    background: #1a1a1a;
    color: #f2f2f2;
    border: 1px solid #333333;
    selection-background-color: #2a2a2a;
    selection-color: #ffffff;
}
QFileDialog QPushButton {
    background: #232323;
    color: #f2f2f2;
    border: 1px solid #333333;
    border-radius: 8px;
    padding: 6px 14px;
    font-weight: 600;
}
QFileDialog QPushButton:hover { background: #2c2c2c; }
QFileDialog QPushButton:disabled { color: #6e6e6e; background: #161616; }
QFileDialog QPushButton:default {
    background: #2563eb;
    color: #ffffff;
    border-color: #2563eb;
}
QFileDialog QListView, QFileDialog QTreeView {
    background: #1a1a1a;
    color: #f2f2f2;
    border: 1px solid #2e2e2e;
    border-radius: 10px;
    alternate-background-color: #242424;
}
QFileDialog QListView::item, QFileDialog QTreeView::item {
    padding: 4px;
    color: #f2f2f2;
}
QFileDialog QListView::item:selected, QFileDialog QTreeView::item:selected {
    background: #2a2a2a;
    color: #ffffff;
}
QFileDialog QHeaderView::section {
    background: #161616;
    color: #a3a3a3;
    border: none;
    border-bottom: 1px solid #2e2e2e;
    padding: 5px;
}
QFileDialog QToolButton {
    background: transparent;
    color: #d4d4d4;
    border: none;
    border-radius: 6px;
    padding: 4px;
}
QFileDialog QToolButton:hover { background: #2a2a2a; }
QFileDialog QScrollBar:vertical {
    background: transparent;
    width: 10px;
    margin: 2px;
}
QFileDialog QScrollBar::handle:vertical {
    background: #3f3f3f;
    border-radius: 4px;
    min-height: 30px;
}
QFileDialog QScrollBar::add-line:vertical,
QFileDialog QScrollBar::sub-line:vertical { height: 0; }
QFileDialog QScrollBar:horizontal {
    background: transparent;
    height: 10px;
    margin: 2px;
}
QFileDialog QScrollBar::handle:horizontal {
    background: #3f3f3f;
    border-radius: 4px;
    min-width: 30px;
}
QFileDialog QScrollBar::add-line:horizontal,
QFileDialog QScrollBar::sub-line:horizontal { width: 0; }
"""


QSS_DARK = """
* {
    font-family: "Inter", "Noto Sans", "Segoe UI", "DejaVu Sans", sans-serif;
    font-size: 13px;
    color: #f2f2f2;
}
QMainWindow, QWidget#root {
    background: #121212;
}
QFrame#toolbar, QFrame#panel, QFrame#canvasPanel {
    background: #1a1a1a;
    border: 1px solid #2e2e2e;
    border-radius: 14px;
}
QLabel#title {
    font-size: 18px;
    font-weight: 800;
    letter-spacing: -0.3px;
    color: #f8fafc;
}
QLabel#versionBadge {
    font-size: 10px;
    font-weight: 700;
    color: #60a5fa;
    background: #172554;
    border: 1px solid #1e3a8a;
    border-radius: 6px;
    padding: 1px 6px;
}
QLabel#subtitle {
    font-size: 11.5px;
    font-weight: 500;
    color: #9ca3af;
}
QLabel#section {
    font-size: 11px;
    font-weight: 700;
    color: #8a8a8a;
    letter-spacing: 1px;
}
QLabel#hint {
    color: #a3a3a3;
    font-size: 11px;
}
QLabel#value {
    color: #f2f2f2;
    font-weight: 600;
}
QPushButton {
    background: #232323;
    border: 1px solid #333333;
    border-radius: 9px;
    padding: 8px 13px;
    font-weight: 600;
    color: #f2f2f2;
    outline: none;
}
QPushButton:hover {
    background: #2c2c2c;
    border-color: #3f3f3f;
}
QPushButton:pressed {
    background: #1a1a1a;
}
QPushButton:disabled {
    color: #6e6e6e;
    background: #161616;
}
QPushButton#primary {
    background: #2563eb;
    border: 1px solid #2563eb;
    color: #ffffff;
}
QPushButton#primary:hover {
    background: #1d4ed8;
    border-color: #1d4ed8;
}
QPushButton#soft {
    background: #2a2a2a;
    border: 1px solid #3a3a3a;
    color: #ffffff;
}
QPushButton#soft:hover {
    background: #333333;
}
QPushButton#primary:disabled {
    background: #2f2f2f;
    border-color: #2f2f2f;
    color: #8a8a8a;
}
QPushButton#soft:disabled {
    background: #1a1a1a;
    border-color: #262626;
    color: #6e6e6e;
}
QPushButton:checked {
    background: #2563eb;
    border-color: #2563eb;
    color: #ffffff;
}
QPushButton#tool, QPushButton#iconBtn, QPushButton#zoomBtn {
    background: transparent;
    border: 1px solid transparent;
    border-radius: 9px;
    color: #e5e5e5;
}
QPushButton#tool { padding: 8px 12px; }
QPushButton#iconBtn { padding: 0; }
QPushButton#zoomBtn { padding: 5px 9px; border-radius: 7px; min-width: 18px; }
QPushButton#tool:hover, QPushButton#iconBtn:hover, QPushButton#zoomBtn:hover {
    background: #262626;
    border-color: #333333;
}
QPushButton#tool:pressed, QPushButton#iconBtn:pressed, QPushButton#zoomBtn:pressed {
    background: #1f1f1f;
}
QPushButton#tool:disabled, QPushButton#zoomBtn:disabled {
    background: transparent;
    border-color: transparent;
    color: #6e6e6e;
}
QPushButton#iconBtn:checked {
    background: transparent;
    border-color: transparent;
}
QFrame#zoomGroup {
    background: #141414;
    border: 1px solid #333333;
    border-radius: 10px;
}
QFrame#toolSep {
    background: #333333;
    border: none;
}
QLabel#zoomLabel {
    color: #e5e5e5;
    font-weight: 600;
    min-width: 48px;
    padding: 0 2px;
}
QListWidget {
    background: transparent;
    border: none;
    outline: none;
}
QListWidget::item {
    padding: 6px;
    border-radius: 10px;
    color: #d4d4d4;
}
QListWidget::item:selected {
    background: #2a2a2a;
    color: #ffffff;
}
QListWidget::item:hover {
    background: #242424;
}
QDoubleSpinBox {
    background: #161616;
    border: 1px solid #333333;
    border-radius: 8px;
    padding: 5px 7px;
    color: #f2f2f2;
}
QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {
    width: 0;
    border: none;
}
QDoubleSpinBox:focus {
    border: 1px solid #3b82f6;
}
QDoubleSpinBox:disabled {
    background: #121212;
    color: #6e6e6e;
    border-color: #262626;
}
QScrollBar:vertical {
    background: transparent;
    width: 10px;
    margin: 2px;
}
QScrollBar::handle:vertical {
    background: #3f3f3f;
    border-radius: 4px;
    min-height: 30px;
}
QScrollBar::handle:vertical:hover {
    background: #6e6e6e;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}
QScrollBar:horizontal {
    background: transparent;
    height: 10px;
    margin: 2px;
}
QScrollBar::handle:horizontal {
    background: #3f3f3f;
    border-radius: 4px;
    min-width: 30px;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0;
}
QStatusBar {
    background: transparent;
    color: #a3a3a3;
}
QMenu {
    background: #1a1a1a;
    border: 1px solid #2e2e2e;
    border-radius: 10px;
    padding: 6px;
}
QMenu::item {
    padding: 7px 16px;
    border-radius: 6px;
    color: #f2f2f2;
}
QMenu::item:selected {
    background: #2a2a2a;
    color: #ffffff;
}
QMenu::separator {
    height: 1px;
    background: #2e2e2e;
    margin: 4px 8px;
}
QDialog#setupDialog, QMessageBox {
    background: #1a1a1a;
}
QDialog#setupDialog QComboBox {
    background: #262626;
    border: 1px solid #4a4a4a;
    border-radius: 6px;
    padding: 4px 8px;
}
QDialog#setupDialog QComboBox QAbstractItemView {
    background: #262626;
    selection-background-color: #2563eb;
}
QMessageBox QLabel {
    color: #f2f2f2;
}
QFrame#dropZone {
    border: 2px dashed #3f3f3f;
    border-radius: 16px;
    background: #161616;
}
QLabel#dropIcon {
    font-size: 34px;
    color: #6e6e6e;
}
QLabel#dropTitle {
    font-size: 16px;
    font-weight: 700;
    color: #f2f2f2;
}
"""


class CleanCheckBox(QCheckBox):
    """Checkbox mit selbst gezeichnetem Indikator – zuverlässig sichtbar in jedem Hell-/Dunkel-Theme."""

    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.PointingHandCursor)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        box_size = 18
        y = (self.height() - box_size) / 2.0
        box = QRectF(1.0, y, box_size, box_size)

        dark = bool(getattr(self.window(), "window_", None) and self.window().window_.dark)
        if self.isChecked():
            painter.setPen(QPen(QColor("#2563eb"), 1.5))
            painter.setBrush(QColor("#2563eb"))
            painter.drawRoundedRect(box, 4.5, 4.5)
            pen = QPen(QColor("#ffffff"), 2.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            path = QPainterPath()
            path.moveTo(box.left() + 4.2, box.top() + 9.2)
            path.lineTo(box.left() + 7.6, box.top() + 12.8)
            path.lineTo(box.left() + 14.0, box.top() + 5.6)
            painter.drawPath(path)
        else:
            bg = QColor("#262626") if dark else QColor("#ffffff")
            border = QColor("#5a5a5a") if dark else QColor("#94a3b8")
            painter.setPen(QPen(border, 1.5))
            painter.setBrush(bg)
            painter.drawRoundedRect(box, 4.5, 4.5)

        text_color = QColor("#f2f2f2") if dark else QColor("#1f2937")
        painter.setPen(text_color)
        text_rect = QRectF(box.right() + 9.0, 0.0, max(0.0, self.width() - box.right() - 9.0), self.height())
        painter.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft, self.text())
        painter.end()

    def sizeHint(self) -> QSize:
        hint = super().sizeHint()
        fm = self.fontMetrics()
        w = 18 + 10 + fm.horizontalAdvance(self.text()) + 6
        return QSize(max(hint.width(), w), max(hint.height(), 24))


class SetupDialog(QDialog):
    """Kleines Setup: Änderungen gelten sofort und bleiben gespeichert."""

    def __init__(self, window: "MainWindow"):
        super().__init__(window)
        self.window_ = window
        self.setObjectName("setupDialog")
        self.setMinimumWidth(340)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 16)
        layout.setSpacing(14)
        form = QFormLayout()
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(10)

        self.lbl_lang = QLabel()
        self.language = QComboBox()
        for code, label in LANGUAGES:
            self.language.addItem(label, code)
        lang_idx = next((i for i, (code, _) in enumerate(LANGUAGES) if code == window.lang), 0)
        self.language.setCurrentIndex(lang_idx)
        self.language.currentIndexChanged.connect(self._language_changed)
        form.addRow(self.lbl_lang, self.language)

        self.lbl_design = QLabel()
        self.design = QComboBox()
        self.design.addItem("", False)
        self.design.addItem("", True)
        self.design.setCurrentIndex(1 if window.dark else 0)
        self.design.currentIndexChanged.connect(
            lambda: (window.set_dark_mode(self.design.currentData()), self.chk_updates.update())
        )
        form.addRow(self.lbl_design, self.design)

        self.lbl_color = QLabel()
        self.color = QComboBox()
        for key in LINE_COLORS:
            self.color.addItem("", key)
        color_idx = list(LINE_COLORS).index(window.line_color_name)
        self.color.setCurrentIndex(color_idx)
        self.color.currentIndexChanged.connect(self._line_style_changed)
        form.addRow(self.lbl_color, self.color)

        self.lbl_width = QLabel()
        self.width = QComboBox()
        for key in LINE_WIDTHS:
            self.width.addItem("", key)
        width_idx = list(LINE_WIDTHS).index(window.line_width_name)
        self.width.setCurrentIndex(width_idx)
        self.width.currentIndexChanged.connect(self._line_style_changed)
        form.addRow(self.lbl_width, self.width)

        self.lbl_updates = QLabel()
        self.chk_updates = CleanCheckBox()
        self.chk_updates.setChecked(window.check_updates_enabled)
        self.chk_updates.toggled.connect(window.set_check_updates)
        form.addRow(self.lbl_updates, self.chk_updates)
        layout.addLayout(form)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.btn_close = QPushButton()
        self.btn_close.setObjectName("primary")
        self.btn_close.clicked.connect(self.accept)
        buttons.addWidget(self.btn_close)
        layout.addLayout(buttons)

        self.retranslate()

    def retranslate(self):
        lang = self.window_.lang
        self.setWindowTitle(tr(lang, "setup_title"))
        self.lbl_lang.setText(tr(lang, "setup_lang"))
        self.lbl_design.setText(tr(lang, "setup_design"))
        self.lbl_color.setText(tr(lang, "setup_line_color"))
        self.lbl_width.setText(tr(lang, "setup_line_width"))
        self.lbl_updates.setText(tr(lang, "setup_updates"))
        self.chk_updates.setText(tr(lang, "setup_check_updates"))
        self.design.setItemText(0, tr(lang, "design_light"))
        self.design.setItemText(1, tr(lang, "design_dark"))
        for i, key in enumerate(LINE_COLORS):
            self.color.setItemText(i, tr(lang, f"color_{key}"))
        for i, key in enumerate(LINE_WIDTHS):
            self.width.setItemText(i, tr(lang, f"width_{key}"))
        self.btn_close.setText(tr(lang, "close"))

    def _language_changed(self):
        code = self.language.currentData()
        if code:
            self.window_.set_language(code)
            self.retranslate()

    def _line_style_changed(self):
        color_key = self.color.currentData()
        width_key = self.width.currentData()
        if color_key and width_key:
            self.window_.set_line_style(color_key, width_key)


PAYPAL_URL = "https://paypal.me/Mastertac2000"


def _coffee_pixmap(size: int = 18, monochrome: str | None = None) -> QPixmap:
    """Zeichnet ein kleines Kaffeetassen-Symbol (☕) per QPainter."""
    ratio = 2.0
    pix = QPixmap(round(size * ratio), round(size * ratio))
    pix.fill(Qt.transparent)
    pix.setDevicePixelRatio(ratio)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(size / 24.0, size / 24.0)

    if monochrome:
        pen = QPen(QColor(monochrome), 1.8)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        # Tassenkörper
        cup = QPainterPath()
        cup.moveTo(4, 9.5)
        cup.lineTo(16, 9.5)
        cup.lineTo(15.2, 16.5)
        cup.quadTo(14.8, 19.5, 11.8, 19.5)
        cup.lineTo(8.2, 19.5)
        cup.quadTo(5.2, 19.5, 4.8, 16.5)
        cup.closeSubpath()
        p.drawPath(cup)
        # Henkel
        handle = QPainterPath()
        handle.moveTo(16, 11.2)
        handle.cubicTo(20.2, 11.2, 20.2, 16.2, 15.5, 16.2)
        p.drawPath(handle)
        # Untertasse
        p.drawLine(QPointF(3.5, 21.5), QPointF(17.0, 21.5))
        # Dampf
        for sx in (8.2, 11.8):
            steam = QPainterPath()
            steam.moveTo(sx, 7.2)
            steam.cubicTo(sx - 1.2, 5.6, sx + 1.2, 4.4, sx, 2.8)
            p.drawPath(steam)
    else:
        # Untertasse
        p.setPen(QPen(QColor("#94a3b8"), 1.3, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(QColor("#e2e8f0"))
        p.drawRoundedRect(QRectF(2.5, 19.2, 16.0, 2.6), 1.3, 1.3)
        # Henkel
        p.setPen(QPen(QColor("#94a3b8"), 2.0, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        handle = QPainterPath()
        handle.moveTo(15.8, 11.0)
        handle.cubicTo(20.6, 11.0, 20.6, 16.4, 15.3, 16.4)
        p.drawPath(handle)
        # Tassenkörper
        cup = QPainterPath()
        cup.moveTo(4.0, 9.5)
        cup.lineTo(16.0, 9.5)
        cup.lineTo(15.2, 16.5)
        cup.quadTo(14.8, 19.4, 11.8, 19.4)
        cup.lineTo(8.2, 19.4)
        cup.quadTo(5.2, 19.4, 4.8, 16.5)
        cup.closeSubpath()
        p.setPen(QPen(QColor("#94a3b8"), 1.3, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(QColor("#ffffff"))
        p.drawPath(cup)
        # Kaffee-Oberfläche
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#6f4e37"))
        p.drawEllipse(QRectF(4.8, 8.2, 10.4, 2.7))
        # Dampf
        p.setPen(QPen(QColor("#9ca3af"), 1.5, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        for sx in (8.2, 11.8):
            steam = QPainterPath()
            steam.moveTo(sx, 6.6)
            steam.cubicTo(sx - 1.3, 5.1, sx + 1.3, 3.9, sx, 2.4)
            p.drawPath(steam)

    p.end()
    return pix


def _heart_pixmap(size: int = 18) -> QPixmap:
    """Zeichnet ein gelbes Herz-Symbol (💛) per QPainter."""
    ratio = 2.0
    pix = QPixmap(round(size * ratio), round(size * ratio))
    pix.fill(Qt.transparent)
    pix.setDevicePixelRatio(ratio)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(size / 24.0, size / 24.0)

    heart = QPainterPath()
    heart.moveTo(12.0, 20.6)
    heart.cubicTo(11.4, 20.1, 3.2, 14.5, 3.2, 8.9)
    heart.cubicTo(3.2, 5.6, 5.8, 3.6, 8.5, 3.6)
    heart.cubicTo(10.3, 3.6, 11.5, 4.6, 12.0, 5.9)
    heart.cubicTo(12.5, 4.6, 13.7, 3.6, 15.5, 3.6)
    heart.cubicTo(18.2, 3.6, 20.8, 5.6, 20.8, 8.9)
    heart.cubicTo(20.8, 14.5, 12.6, 20.1, 12.0, 20.6)
    heart.closeSubpath()

    p.setPen(QPen(QColor("#d97706"), 1.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(QColor("#facc15"))
    p.drawPath(heart)

    # Kleiner Glanzpunkt links oben
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#fef9c3"))
    p.drawEllipse(QRectF(6.2, 6.2, 3.0, 2.0))
    p.end()
    return pix


class CopyrightDialog(QDialog):
    """Programmangaben, verwendete Bibliotheken und Spendenhinweis."""

    def __init__(self, window: "MainWindow"):
        super().__init__(window)
        self.window_ = window
        self.lang = window.lang
        self.setObjectName("setupDialog")   # Gleicher Hintergrund wie das Setup
        self.setWindowTitle(tr(self.lang, "about_title"))
        self.setFixedWidth(460)
        self.dark = window.dark
        dark = self.dark
        muted = "#a3a3a3" if dark else "#64748b"

        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 24, 26, 20)
        layout.setSpacing(0)
        layout.setSizeConstraint(QLayout.SetFixedSize)

        def text(content: str, style: str = "", after: int = 0) -> QLabel:
            label = QLabel(content)
            label.setAlignment(Qt.AlignCenter)
            label.setWordWrap(True)
            label.setFixedWidth(408)
            label.setStyleSheet(style)
            layout.addWidget(label)
            layout.addSpacing(after)
            return label

        logo = QPixmap(resource_path("assets", "cut-logo.png"))
        if not logo.isNull():
            ratio = self.devicePixelRatioF()
            logo = logo.scaled(round(104 * ratio), round(104 * ratio),
                               Qt.KeepAspectRatio, Qt.SmoothTransformation)
            logo.setDevicePixelRatio(ratio)
            logo_label = text("", after=12)
            logo_label.setPixmap(logo)

        text("PDF-CUT", "font-size: 20px; font-weight: 700;", 2)
        text("Version 1.0", f"color: {muted};", 12)
        text(tr(self.lang, "about_desc"), after=8)
        text("© 2026 R. Bruns", "font-weight: 600;", 18)

        donation = QFrame()
        donation.setObjectName("donation")
        donation.setFixedWidth(408)
        donation.setStyleSheet(
            "QFrame#donation { background: %s; border: 1px solid %s; border-radius: 10px; }"
            % (("#262626", "#3d3d3d") if dark else ("#eef4ff", "#dbe7ff"))
        )
        box = QVBoxLayout(donation)
        box.setContentsMargins(16, 14, 16, 16)
        box.setSpacing(8)
        for content, style in (
                (tr(self.lang, "donate_q"), "font-weight: 600;"),
                (tr(self.lang, "donate_text"), "")):
            line = QLabel(content)
            line.setAlignment(Qt.AlignCenter)
            line.setWordWrap(True)
            line.setFixedWidth(374)
            line.setStyleSheet("background: transparent; border: none; " + style)
            box.addWidget(line)

        closing_row = QHBoxLayout()
        closing_row.setContentsMargins(0, 0, 0, 4)
        closing_row.setSpacing(5)
        closing_row.addStretch(1)
        closing_lbl = QLabel(tr(self.lang, "donate_closing"))
        closing_lbl.setStyleSheet("background: transparent; border: none; font-weight: 500;")
        closing_row.addWidget(closing_lbl)
        for pix in (_coffee_pixmap(17), _heart_pixmap(17)):
            ico = QLabel()
            ico.setPixmap(pix)
            ico.setStyleSheet("background: transparent; border: none;")
            closing_row.addWidget(ico)
        closing_row.addStretch(1)
        box.addLayout(closing_row)

        coffee_btn = QPushButton("  " + tr(self.lang, "donate_btn"))
        coffee_btn.setObjectName("coffeeBtn")
        coffee_btn.setIcon(QIcon(_coffee_pixmap(18, monochrome="#ffffff")))
        coffee_btn.setIconSize(QSize(18, 18))
        coffee_btn.setCursor(Qt.PointingHandCursor)
        coffee_btn.setToolTip(PAYPAL_URL)
        coffee_btn.setStyleSheet("""
            QPushButton#coffeeBtn {
                color: #ffffff;
                font-weight: 600;
                font-size: 13px;
                padding: 9px 20px;
                border: none;
                border-radius: 18px;
                background: qlineargradient(
                    x1:0, y1:0, x2:1, y2:1,
                    stop:0 #003087, stop:0.5 #0070ba, stop:1 #00a8e8
                );
            }
            QPushButton#coffeeBtn:hover {
                background: qlineargradient(
                    x1:0, y1:0, x2:1, y2:1,
                    stop:0 #003b9e, stop:0.5 #0082d6, stop:1 #1ab8f5
                );
            }
            QPushButton#coffeeBtn:pressed {
                background: qlineargradient(
                    x1:0, y1:0, x2:1, y2:1,
                    stop:0 #002569, stop:0.5 #005b99, stop:1 #008cc2
                );
            }
        """)
        coffee_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(PAYPAL_URL)))
        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        btn_row.addWidget(coffee_btn)
        btn_row.addStretch(1)
        box.addLayout(btn_row)

        layout.addWidget(donation)
        layout.addSpacing(16)

        suffix = "" if getattr(sys, "frozen", False) else "_src"
        text(tr(self.lang, f"about_agpl{suffix}"), f"color: {muted}; font-size: 11px;", 6)
        text(tr(self.lang, f"about_libs{suffix}"), f"color: {muted}; font-size: 11px;", 16)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.btn_updates = QPushButton(tr(self.lang, "check_updates"))
        self.btn_updates.setObjectName("checkUpdatesBtn")
        self.btn_updates.clicked.connect(self._check_updates)
        buttons.addWidget(self.btn_updates)
        show_license = QPushButton(tr(self.lang, "show_license"))
        show_license.clicked.connect(self.show_license)
        buttons.addWidget(show_license)
        close = QPushButton(tr(self.lang, "close"))
        close.setObjectName("primary")
        close.clicked.connect(self.accept)
        buttons.addWidget(close)
        buttons.addStretch(1)
        layout.addLayout(buttons)

    def _check_updates(self):
        self.btn_updates.setEnabled(False)
        self.btn_updates.setText(tr(self.lang, "checking_updates"))

        def _restore():
            try:
                self.btn_updates.setEnabled(True)
                self.btn_updates.setText(tr(self.lang, "check_updates"))
            except RuntimeError:
                pass

        self.window_.check_for_updates(silent=False, on_done=_restore)

    def show_license(self):
        path = resource_path("LICENSE")
        try:
            with open(path, encoding="utf-8") as handle:
                content = handle.read()
        except OSError:
            content = tr(self.lang, "license_missing")

        dialog = QDialog(self, objectName="setupDialog")
        dialog.setWindowTitle(tr(self.lang, "license_title"))
        dialog.resize(680, 560)
        layout = QVBoxLayout(dialog)
        viewer = QPlainTextEdit(content)
        viewer.setReadOnly(True)
        fg, bg, border = ("#f2f2f2", "#161616", "#333333") if self.dark else ("#1f2937", "#ffffff", "#d7dce5")
        viewer.setStyleSheet(
            f"QPlainTextEdit {{ color: {fg}; background: {bg}; border: 1px solid {border}; "
            "border-radius: 8px; padding: 8px; font-family: monospace; font-size: 12px; }"
        )
        layout.addWidget(viewer, 1)
        close = QPushButton(tr(self.lang, "close"))
        close.setObjectName("primary")
        close.clicked.connect(dialog.accept)
        layout.addWidget(close, 0, Qt.AlignRight)
        dialog.exec()


# ---------------------------------------------------------------------------
# Symbole der Werkzeugleiste: mit QPainter gezeichnet (keine fremden Icon-Dateien),
# Strichstärke und Farbe passend zum hellen bzw. dunklen Design
# ---------------------------------------------------------------------------

def tool_icon(name: str, color: str, size: int = 18) -> QIcon:
    ratio = 2.0
    pix = QPixmap(round(size * ratio), round(size * ratio))
    pix.fill(Qt.transparent)
    pix.setDevicePixelRatio(ratio)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    pen = QPen(QColor(color), 1.7)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    k = size / 24.0          # gezeichnet auf einem 24er-Raster
    p.scale(k, k)
    path = QPainterPath()
    if name == "open":       # Ordner
        path.moveTo(3, 7); path.lineTo(3, 18); path.quadTo(3, 20, 5, 20); path.lineTo(19, 20)
        path.quadTo(21, 20, 21, 18); path.lineTo(21, 10); path.quadTo(21, 8, 19, 8); path.lineTo(12, 8)
        path.lineTo(10, 5); path.lineTo(5, 5); path.quadTo(3, 5, 3, 7)
    elif name == "save":     # Pfeil nach unten in eine Ablage
        path.moveTo(12, 4); path.lineTo(12, 14)
        path.moveTo(8, 10); path.lineTo(12, 14); path.lineTo(16, 10)
        path.moveTo(4, 15); path.lineTo(4, 18); path.quadTo(4, 20, 6, 20); path.lineTo(18, 20)
        path.quadTo(20, 20, 20, 18); path.lineTo(20, 15)
    elif name == "undo":     # gebogener Pfeil zurück
        path.moveTo(9, 14); path.lineTo(4, 9); path.lineTo(9, 4)
        path.moveTo(4, 9); path.lineTo(15, 9); path.cubicTo(18.5, 9, 20.5, 11.5, 20.5, 14.5)
        path.cubicTo(20.5, 17.5, 18.5, 20, 15, 20); path.lineTo(11, 20)
    elif name == "minus":
        path.moveTo(6, 12); path.lineTo(18, 12)
    elif name == "plus":
        path.moveTo(6, 12); path.lineTo(18, 12); path.moveTo(12, 6); path.lineTo(12, 18)
    elif name == "fit":      # vier Ecken
        for x, y, dx, dy in ((4, 4, 1, 1), (20, 4, -1, 1), (4, 20, 1, -1), (20, 20, -1, -1)):
            path.moveTo(x, y + 5 * dy); path.lineTo(x, y); path.lineTo(x + 5 * dx, y)
    elif name == "moon":
        path.moveTo(20, 14.5)
        path.cubicTo(18.8, 15.3, 17.3, 15.7, 15.8, 15.7); path.cubicTo(11.6, 15.7, 8.3, 12.4, 8.3, 8.2)
        path.cubicTo(8.3, 6.6, 8.7, 5.1, 9.5, 4); path.cubicTo(5.9, 5.2, 3.5, 8.6, 3.5, 12.4)
        path.cubicTo(3.5, 17.2, 7.3, 21, 12.1, 21); path.cubicTo(15.9, 21, 19.2, 18.5, 20, 14.5)
    elif name == "sun":
        path.addEllipse(QPointF(12, 12), 4, 4)
        for i in range(8):
            a = math.radians(i * 45)
            path.moveTo(12 + 7 * math.cos(a), 12 + 7 * math.sin(a))
            path.lineTo(12 + 9.5 * math.cos(a), 12 + 9.5 * math.sin(a))
    elif name == "settings":  # drei Schieberegler
        for y, x in ((6, 15), (12, 8), (18, 13)):
            path.moveTo(4, y); path.lineTo(x - 2.2, y); path.moveTo(x + 2.2, y); path.lineTo(20, y)
            path.addEllipse(QPointF(x, y), 2.2, 2.2)
    elif name == "info":
        path.addEllipse(QPointF(12, 12), 9, 9)
        path.moveTo(12, 11); path.lineTo(12, 16.5)
    p.drawPath(path)
    if name == "info":
        p.setPen(Qt.NoPen); p.setBrush(QColor(color)); p.drawEllipse(QPointF(12, 7.8), 1.15, 1.15)
    p.end()
    return QIcon(pix)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PDF-CUT V1.0")
        self.resize(1240, 840)
        self.setAcceptDrops(True)

        self.doc: pymupdf.Document | None = None
        self.current_path: str | None = None
        self.page_index = 0
        # Je Arbeitsschritt ein Eintrag: ("pages", [(Seite, Zuschnitt, Drehung), …]),
        # ("move", Reihenfolge zum Zurückstellen) oder ("doc", PDF-Stand, aktuelle Seite)
        self.undo_stack: list[tuple] = []
        self.dirty = False
        self._saved_undo_depth: int | None = 0
        self._was_encrypted = False
        self._updating_spins = False
        self._last_applied_crop: tuple[set[int], tuple[float, float, float, float]] | None = None
        self._update_thread: UpdateCheckThread | None = None

        settings = QSettings("PDF-CUT", "PDF-CUT")
        saved_lang = settings.value("language", DEFAULT_LANGUAGE, type=str)
        self.lang = saved_lang if saved_lang in STRINGS else DEFAULT_LANGUAGE
        self.check_updates_enabled = settings.value("check_updates", True, type=bool)

        icon_path = resource_path("assets", "icon.png")
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))

        self._build_ui()
        self._set_enabled(False)

        self.dark = settings.value("dark", False, type=bool)
        self.btn_theme.setChecked(self.dark)
        self.btn_theme.toggled.connect(self.set_dark_mode)
        self.set_dark_mode(self.dark)
        self.set_line_style(
            settings.value("line_color", DEFAULT_LINE_COLOR, type=str),
            settings.value("line_width", DEFAULT_LINE_WIDTH, type=str),
            save=False,
        )
        self.retranslate_ui()

        QShortcut(QKeySequence.Open, self, self.open_dialog)
        QShortcut(QKeySequence.Save, self, self.save_dialog)
        QShortcut(QKeySequence.Undo, self, self.undo)
        QShortcut(QKeySequence.ZoomIn, self, lambda: self.zoom(1.2))
        QShortcut(QKeySequence.ZoomOut, self, lambda: self.zoom(1 / 1.2))
        QShortcut(QKeySequence("Ctrl+0"), self, self.zoom_fit)
        delete_shortcut = QShortcut(QKeySequence.Delete, self.page_list)
        delete_shortcut.setContext(Qt.WidgetShortcut)
        delete_shortcut.activated.connect(lambda: self.remove_selected_pages(True))

        self.setFocus()     # Beim Start keinen Knopf vorab auswählen

        if self.check_updates_enabled and os.environ.get("QT_QPA_PLATFORM") != "offscreen":
            QTimer.singleShot(1500, lambda: self.check_for_updates(silent=True))

    def t(self, key: str, **kwargs) -> str:
        return tr(self.lang, key, **kwargs)

    def set_language(self, lang: str, save: bool = True):
        self.lang = lang if lang in STRINGS else DEFAULT_LANGUAGE
        self.retranslate_ui()
        if save:
            QSettings("PDF-CUT", "PDF-CUT").setValue("language", self.lang)

    def retranslate_ui(self):
        self.lbl_subtitle.setText(self.t("subtitle"))
        self.btn_open.setText(self.t("open"))
        self.btn_open.setToolTip(self.t("open_tip"))
        self.btn_save.setToolTip(self.t("save_tip"))
        self.btn_undo.setToolTip(self.t("undo_tip"))
        self.btn_zoom_out.setToolTip(self.t("zoom_out_tip"))
        self.zoom_label.setToolTip(self.t("zoom_cur_tip"))
        self.btn_zoom_in.setToolTip(self.t("zoom_in_tip"))
        self.btn_fit.setToolTip(self.t("fit_tip"))
        self.btn_setup.setToolTip(self.t("setup_tip"))
        self.btn_copyright.setToolTip(self.t("about_tip"))
        self.btn_theme.setToolTip(
            self.t("theme_to_light") if getattr(self, "dark", False) else self.t("theme_to_dark")
        )
        self._toolbar_texte = {
            self.btn_save: self.t("save_as"),
            self.btn_undo: self.t("undo"),
            self.btn_fit: self.t("fit"),
        }
        for knopf, text in self._toolbar_texte.items():
            knopf.setText("" if self._toolbar_kompakt else text)

        self.lbl_pages_section.setText(self.t("sec_pages"))
        self.page_list.setToolTip(self.t("pages_tip"))
        self.page_list.set_language(self.lang)
        for i in range(self.page_list.count()):
            self.page_list.item(i).setText(self.t("page_n", n=i + 1))

        self.lbl_crop_section.setText(self.t("sec_crop"))
        for key, lab in self.spin_labels.items():
            side_text = self.t(f"side_{key}")
            lab.setText(side_text)
            self.spins[key].setToolTip(self.t("spin_tip", side=side_text.lower()))
        self.btn_apply_all.setText(self.t("apply_all"))
        self.btn_apply_all.setToolTip(self.t("apply_all_tip"))
        self.btn_reset.setText(self.t("full_page"))
        self.lbl_orient_section.setText(self.t("sec_orient"))
        self._update_selection_ui()
        self.lbl_hint.setText(self.t("panel_hint"))

        self.lbl_welcome_title.setText(self.t("welcome_title"))
        self.lbl_welcome_sub.setText(self.t("welcome_sub"))
        self.btn_welcome_open.setText(self.t("welcome_btn"))

        if self.doc is None or len(self.doc) == 0:
            self.lbl_page.setText(self.t("page_empty"))
            self.lbl_size.setText(self.t("size_empty"))
            self.page_info.setText(self.t("no_file") if self.doc is None else self.t("no_pages"))
            self.statusBar().showMessage(self.t("ready"))
        else:
            page = self.doc[self.page_index]
            size = fmt_page_size(page)
            self.lbl_page.setText(self.t("page_of", i=self.page_index + 1, n=len(self.doc)))
            self.lbl_size.setText(self.t("size_fmt", size=size))
            self.page_info.setText(
                self.t("pages_info_one", size=size) if len(self.doc) == 1
                else self.t("pages_info_many", n=len(self.doc), size=size)
            )
            self.update_status()

    # -- Aufbau ------------------------------------------------------------

    def _build_ui(self):
        root = QWidget(objectName="root")
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(14, 14, 14, 10)
        outer.setSpacing(12)

        # Werkzeugleiste
        toolbar = QFrame(objectName="toolbar")
        tlay = QHBoxLayout(toolbar)
        tlay.setContentsMargins(16, 10, 16, 10)
        tlay.setSpacing(10)

        logo = QPixmap(resource_path("assets", "cut-logo.png"))
        if not logo.isNull():
            ratio = self.devicePixelRatioF()
            logo = logo.scaled(
                round(LOGO_PX * ratio), round(LOGO_PX * ratio),
                Qt.KeepAspectRatio, Qt.SmoothTransformation,
            )
            logo.setDevicePixelRatio(ratio)
            logo_label = QLabel()
            logo_label.setPixmap(logo)
            tlay.addWidget(logo_label)

        brand = QVBoxLayout()
        brand.setSpacing(2)
        brand.setContentsMargins(0, 0, 0, 0)
        title_row = QHBoxLayout()
        title_row.setSpacing(7)
        title_row.setContentsMargins(0, 0, 0, 0)
        title = QLabel("PDF-CUT", objectName="title")
        badge = QLabel("v1.0", objectName="versionBadge")
        title_row.addWidget(title)
        title_row.addWidget(badge, 0, Qt.AlignVCenter)
        title_row.addStretch(1)
        self.lbl_subtitle = QLabel(self.t("subtitle"), objectName="subtitle")
        brand.addLayout(title_row)
        brand.addWidget(self.lbl_subtitle)
        tlay.addLayout(brand)
        tlay.addSpacing(16)

        def trenner():
            linie = QFrame(objectName="toolSep")
            linie.setFixedSize(1, 26)
            return linie

        # Datei: Öffnen ist die Hauptaktion, daneben Speichern und Rückgängig
        self.btn_open = QPushButton(self.t("open"))
        self.btn_open.setObjectName("primary")
        self.btn_open.clicked.connect(self.open_dialog)
        tlay.addWidget(self.btn_open)

        self.btn_save = QPushButton(self.t("save_as"))
        self.btn_save.setObjectName("tool")
        self.btn_save.clicked.connect(self.save_dialog)
        tlay.addWidget(self.btn_save)

        self.btn_undo = QPushButton(self.t("undo"))
        self.btn_undo.setObjectName("tool")
        self.btn_undo.clicked.connect(self.undo)
        tlay.addWidget(self.btn_undo)

        tlay.addStretch(1)

        # Ansicht: Zoom als zusammenhängende Gruppe
        zoom = QFrame(objectName="zoomGroup")
        zlay = QHBoxLayout(zoom)
        zlay.setContentsMargins(3, 3, 3, 3)
        zlay.setSpacing(2)
        self.btn_zoom_out = QPushButton(objectName="zoomBtn")
        self.btn_zoom_out.clicked.connect(lambda: self.zoom(1 / 1.2))
        zlay.addWidget(self.btn_zoom_out)
        self.zoom_label = QLabel("–", objectName="zoomLabel")   # ohne PDF ein Gedankenstrich
        self.zoom_label.setAlignment(Qt.AlignCenter)
        zlay.addWidget(self.zoom_label)
        self.btn_zoom_in = QPushButton(objectName="zoomBtn")
        self.btn_zoom_in.clicked.connect(lambda: self.zoom(1.2))
        zlay.addWidget(self.btn_zoom_in)
        zlay.addWidget(trenner())
        self.btn_fit = QPushButton(self.t("fit"), objectName="zoomBtn")
        self.btn_fit.clicked.connect(lambda: self.zoom_fit())
        zlay.addWidget(self.btn_fit)
        tlay.addWidget(zoom)

        tlay.addSpacing(6)
        tlay.addWidget(trenner())
        tlay.addSpacing(6)

        # Programm: Design, Einstellungen, Info als schlichte Symbolknöpfe
        self.btn_theme = QPushButton(objectName="iconBtn")
        self.btn_theme.setCheckable(True)
        self.btn_setup = QPushButton(objectName="iconBtn")
        self.btn_setup.clicked.connect(self.show_setup)
        self.btn_copyright = QPushButton(objectName="iconBtn")
        self.btn_copyright.clicked.connect(self.show_copyright)
        for knopf in (self.btn_theme, self.btn_setup, self.btn_copyright):
            knopf.setFixedSize(36, 36)
            tlay.addWidget(knopf)
        self.update_toolbar_icons()
        # Texte für den kompakten Modus (schmales Fenster: nur Symbole)
        self._toolbar_texte = {
            self.btn_save: self.t("save_as"),
            self.btn_undo: self.t("undo"),
            self.btn_fit: self.t("fit"),
        }
        self._toolbar_kompakt = False

        outer.addWidget(toolbar)

        # Inhalt: Seiten | Vorschau | Einstellungen
        content = QHBoxLayout()
        content.setSpacing(12)
        outer.addLayout(content, 1)

        # Seitenleiste
        side = QFrame(objectName="panel")
        side.setFixedWidth(196)
        slay = QVBoxLayout(side)
        slay.setContentsMargins(12, 12, 12, 12)
        slay.setSpacing(8)
        self.lbl_pages_section = QLabel(self.t("sec_pages"), objectName="section")
        slay.addWidget(self.lbl_pages_section)

        self.page_list = PageList()
        self.page_list.setIconSize(QSize(120, 150))
        self.page_list.setSpacing(4)
        self.page_list.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.page_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.page_list.customContextMenuRequested.connect(self.show_page_menu)
        self.page_list.currentRowChanged.connect(self.goto_page)
        self.page_list.itemSelectionChanged.connect(self._update_selection_ui)
        self.page_list.pages_dropped.connect(self.move_selected_pages)
        self.page_list.page_action.connect(self.on_page_action)
        slay.addWidget(self.page_list, 1)

        self.page_info = QLabel(self.t("no_file"), objectName="hint")
        self.page_info.setWordWrap(True)
        slay.addWidget(self.page_info)
        content.addWidget(side)

        # Vorschau
        canvas = QFrame(objectName="canvasPanel")
        clay = QVBoxLayout(canvas)
        clay.setContentsMargins(6, 6, 6, 6)
        clay.setSpacing(0)

        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_welcome())
        self.view = PageView()
        self.view.cropChanged.connect(self.on_crop_changed)
        self.view.doubleClicked.connect(self.apply_current)
        self.view.zoomChanged.connect(self.on_zoom_changed)
        self.stack.addWidget(self.view)
        self.stack.setCurrentIndex(0)
        clay.addWidget(self.stack)
        content.addWidget(canvas, 1)

        # Einstellungen
        panel = QFrame(objectName="panel")
        panel.setFixedWidth(286)
        play = QVBoxLayout(panel)
        play.setContentsMargins(16, 14, 16, 14)
        play.setSpacing(9)

        self.lbl_crop_section = QLabel(self.t("sec_crop"), objectName="section")
        play.addWidget(self.lbl_crop_section)

        self.lbl_file = QLabel("–")
        self.lbl_file.setWordWrap(True)
        self.lbl_file.setObjectName("value")
        play.addWidget(self.lbl_file)

        self.lbl_page = QLabel(self.t("page_empty"))
        self.lbl_page.setObjectName("hint")
        play.addWidget(self.lbl_page)

        self.lbl_size = QLabel(self.t("size_empty"))
        self.lbl_size.setObjectName("hint")
        play.addWidget(self.lbl_size)

        line = QFrame(objectName="toolSep")
        line.setFixedHeight(1)
        play.addWidget(line)
        play.addSpacing(2)

        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(7)
        self.spins = {}
        self.spin_labels = {}
        for row, key in enumerate(("top", "bottom", "left", "right")):
            lab = QLabel(self.t(f"side_{key}"), objectName="hint")
            spin = QDoubleSpinBox()
            spin.setDecimals(1)
            spin.setRange(0.0, 9999.0)
            spin.setSuffix(" mm")
            spin.setSingleStep(1.0)
            spin.setAlignment(Qt.AlignRight)
            spin.setKeyboardTracking(False)     # Wert gilt nach Enter oder Tab, nicht je Ziffer
            spin.valueChanged.connect(lambda _value, side=key: self.on_spin_changed(side))
            grid.addWidget(lab, row, 0)
            grid.addWidget(spin, row, 1)
            self.spin_labels[key] = lab
            self.spins[key] = spin
        play.addLayout(grid)

        play.addSpacing(4)

        self.btn_apply = QPushButton(self.t("apply_crop"))
        self.btn_apply.setObjectName("primary")
        self.btn_apply.clicked.connect(lambda: self.apply_crop(False))
        play.addWidget(self.btn_apply)

        self.btn_apply_all = QPushButton(self.t("apply_all"))
        self.btn_apply_all.setObjectName("soft")
        self.btn_apply_all.clicked.connect(lambda: self.apply_crop(True))
        play.addWidget(self.btn_apply_all)

        self.btn_reset = QPushButton(self.t("full_page"))
        self.btn_reset.clicked.connect(self.select_full_page)
        play.addWidget(self.btn_reset)

        play.addSpacing(8)
        self.lbl_orient_section = QLabel(self.t("sec_orient"), objectName="section")
        play.addWidget(self.lbl_orient_section)

        rot_row = QHBoxLayout()
        rot_row.setSpacing(6)
        self.btn_rot_left = QPushButton("↺ 90°")
        self.btn_rot_left.clicked.connect(lambda: self.rotate_page(-90))
        self.btn_rot_right = QPushButton("↻ 90°")
        self.btn_rot_right.clicked.connect(lambda: self.rotate_page(90))
        self.btn_rot_180 = QPushButton("180°")
        self.btn_rot_180.clicked.connect(lambda: self.rotate_page(180))
        for button in (self.btn_rot_left, self.btn_rot_right, self.btn_rot_180):
            rot_row.addWidget(button, 1)
        play.addLayout(rot_row)

        play.addStretch(1)

        self.lbl_hint = QLabel(self.t("panel_hint"), objectName="hint")
        self.lbl_hint.setWordWrap(True)
        play.addWidget(self.lbl_hint)

        content.addWidget(panel)

        self.statusBar().showMessage(self.t("ready"))

    def _build_welcome(self) -> QWidget:
        zone = QFrame(objectName="dropZone")
        lay = QVBoxLayout(zone)
        lay.setAlignment(Qt.AlignCenter)
        lay.setSpacing(8)

        icon = QLabel("PDF", objectName="dropIcon")
        icon.setAlignment(Qt.AlignCenter)
        self.lbl_welcome_title = QLabel(self.t("welcome_title"), objectName="dropTitle")
        self.lbl_welcome_title.setAlignment(Qt.AlignCenter)
        self.lbl_welcome_sub = QLabel(self.t("welcome_sub"), objectName="hint")
        self.lbl_welcome_sub.setAlignment(Qt.AlignCenter)

        self.btn_welcome_open = QPushButton(self.t("welcome_btn"))
        self.btn_welcome_open.setObjectName("primary")
        self.btn_welcome_open.setFixedWidth(160)
        self.btn_welcome_open.clicked.connect(self.open_dialog)

        lay.addWidget(icon)
        lay.addWidget(self.lbl_welcome_title)
        lay.addWidget(self.lbl_welcome_sub)
        lay.addSpacing(6)
        lay.addWidget(self.btn_welcome_open, 0, Qt.AlignHCenter)
        return zone

    def _set_enabled(self, enabled: bool):
        for widget in (
            self.btn_save, self.btn_zoom_in, self.btn_zoom_out,
            self.btn_fit, self.btn_apply, self.btn_apply_all, self.btn_reset,
            self.btn_rot_left, self.btn_rot_right, self.btn_rot_180,
        ):
            widget.setEnabled(enabled)
        for spin in self.spins.values():
            spin.setEnabled(enabled)
        self._update_undo_button()

    def _update_undo_button(self):
        can_undo = self.doc is not None and (bool(self.undo_stack) or self.view.has_modified_crop())
        self.btn_undo.setEnabled(can_undo)

    def _push_undo(self, entry: tuple):
        """Legt einen Undo-Schritt ab und hält den gespeicherten Referenzstand konsistent."""
        if self._saved_undo_depth is not None and len(self.undo_stack) < self._saved_undo_depth:
            # Neuer Änderungszweig nach Undo über den gespeicherten Stand hinaus
            self._saved_undo_depth = None
        self.undo_stack.append(entry)
        self._set_dirty(True)

    def _sync_dirty_after_undo(self):
        self._set_dirty(self._saved_undo_depth is None or len(self.undo_stack) != self._saved_undo_depth)

    def _set_dirty(self, dirty: bool):
        self.dirty = bool(dirty)
        name = os.path.basename(self.current_path) if self.current_path else ""
        prefix = "* " if self.dirty else ""
        self.setWindowTitle(f"{prefix}{name} – PDF-CUT V1.0" if name else "PDF-CUT V1.0")

    def _confirm_discard_changes(self) -> bool:
        """Fragt bei ungespeicherten Änderungen nach; gibt True zurück, wenn fortgefahren werden darf."""
        if self.doc is None or (not self.dirty and not self.view.has_modified_crop()):
            return True
        answer = QMessageBox.question(
            self,
            self.t("unsaved_title"),
            self.t("unsaved_text"),
            QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel,
            QMessageBox.Save,
        )
        if answer == QMessageBox.Cancel:
            return False
        if answer == QMessageBox.Save:
            return self.save_dialog()
        return True

    # -- Datei laden -------------------------------------------------------

    def set_dark_mode(self, enabled: bool):
        self.dark = bool(enabled)

        if self.btn_theme.isChecked() != self.dark:
            self.btn_theme.blockSignals(True)
            self.btn_theme.setChecked(self.dark)
            self.btn_theme.blockSignals(False)

        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(QSS_DARK if self.dark else QSS_LIGHT)
        self.view.set_theme(self.dark)
        self.page_list.set_dark(self.dark)
        self.update_toolbar_icons()
        QSettings("PDF-CUT", "PDF-CUT").setValue("dark", self.dark)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # Unter dieser Breite passen die Beschriftungen nicht mehr neben Zoom und Symbolknöpfe
        kompakt = self.width() < 1180
        if getattr(self, "_toolbar_texte", None) and kompakt != self._toolbar_kompakt:
            self._toolbar_kompakt = kompakt
            for knopf, text in self._toolbar_texte.items():
                knopf.setText("" if kompakt else text)

    def update_toolbar_icons(self):
        dark = getattr(self, "dark", False)
        farbe = "#e5e5e5" if dark else "#374151"
        groesse = QSize(18, 18)
        for knopf, name, f in (
            (self.btn_open, "open", "#ffffff"), (self.btn_save, "save", farbe), (self.btn_undo, "undo", farbe),
            (self.btn_zoom_out, "minus", farbe), (self.btn_zoom_in, "plus", farbe), (self.btn_fit, "fit", farbe),
            (self.btn_theme, "sun" if dark else "moon", farbe), (self.btn_setup, "settings", farbe),
            (self.btn_copyright, "info", farbe),
        ):
            knopf.setIcon(tool_icon(name, f))
            knopf.setIconSize(groesse)
        self.btn_theme.setToolTip(self.t("theme_to_light") if dark else self.t("theme_to_dark"))

    def set_line_style(self, color: str, width: str, save: bool = True):
        self.line_color_name = color if color in LINE_COLORS else DEFAULT_LINE_COLOR
        self.line_width_name = width if width in LINE_WIDTHS else DEFAULT_LINE_WIDTH
        self.view.line_color = QColor(LINE_COLORS[self.line_color_name])
        self.view.line_width = LINE_WIDTHS[self.line_width_name]
        self.view.viewport().update()
        if save:
            settings = QSettings("PDF-CUT", "PDF-CUT")
            settings.setValue("line_color", self.line_color_name)
            settings.setValue("line_width", self.line_width_name)

    def set_check_updates(self, enabled: bool):
        self.check_updates_enabled = bool(enabled)
        QSettings("PDF-CUT", "PDF-CUT").setValue("check_updates", self.check_updates_enabled)

    def check_for_updates(self, silent: bool = False, on_done=None):
        """Startet eine Hintergrund-Abfrage auf das neueste GitHub-Release."""
        if self._update_thread is not None and self._update_thread.isRunning():
            return
        thread = UpdateCheckThread(self)
        self._update_thread = thread

        def _handle(status: str, info: str, url: str):
            if self._update_thread is thread:
                self._update_thread = None
            thread.deleteLater()
            if on_done is not None:
                on_done()
            if status == "update":
                box = QMessageBox(self)
                box.setWindowTitle(self.t("update_title"))
                box.setIcon(QMessageBox.Information)
                box.setText(self.t("update_available", current=APP_VERSION, latest=info))
                btn_open = box.addButton(self.t("update_open_btn"), QMessageBox.AcceptRole)
                box.addButton(self.t("update_later_btn"), QMessageBox.RejectRole)
                box.exec()
                if box.clickedButton() is btn_open:
                    QDesktopServices.openUrl(QUrl(url))
            elif status == "current" and not silent:
                QMessageBox.information(
                    self, self.t("update_title"), self.t("update_current", current=APP_VERSION)
                )
            elif status == "error" and not silent:
                QMessageBox.warning(self, self.t("update_title"), self.t("update_error"))

        thread.finished_check.connect(_handle)
        thread.start()

    def show_setup(self):
        SetupDialog(self).exec()

    def show_copyright(self):
        CopyrightDialog(self).exec()

    def dialog_qss(self) -> str:
        return DIALOG_QSS_DARK if getattr(self, "dark", False) else DIALOG_QSS_LIGHT

    def open_dialog(self):
        path = self.choose_pdf(self.t("dlg_open_title"))
        if path:
            self.open_pdf(path)

    def choose_pdf(self, title: str) -> str | None:
        settings = QSettings("PDF-CUT", "PDF-CUT")
        start_dir = (
            os.path.dirname(self.current_path)
            if self.current_path and os.path.isdir(os.path.dirname(self.current_path))
            else settings.value("last_dir", "", type=str)
        )
        dialog = QFileDialog(self, title, start_dir if start_dir and os.path.isdir(start_dir) else "")
        dialog.setFileMode(QFileDialog.ExistingFile)
        dialog.setNameFilter(self.t("dlg_filter_open"))
        dialog.setOption(QFileDialog.DontUseNativeDialog, True)
        dialog.setStyleSheet(self.dialog_qss())
        if dialog.exec():
            files = dialog.selectedFiles()
            if files:
                settings.setValue("last_dir", os.path.dirname(files[0]))
                return files[0]
        return None

    def open_pdf(self, path: str):
        if not self._confirm_discard_changes():
            return
        try:
            doc = pymupdf.open(path)
        except Exception as exc:
            QMessageBox.critical(self, self.t("dlg_open_title"), self.t("err_open", exc=exc))
            return

        if not doc.is_pdf:
            doc.close()
            QMessageBox.warning(self, self.t("dlg_open_title"), self.t("err_not_pdf"))
            return

        was_encrypted = bool(doc.is_encrypted)
        if doc.needs_pass:
            password, ok = QInputDialog.getText(
                self, self.t("pw_title"), self.t("pw_open"), QLineEdit.Password
            )
            if not ok:
                doc.close()
                return
            if not doc.authenticate(password):
                QMessageBox.warning(self, self.t("pw_title"), self.t("pw_wrong"))
                doc.close()
                return

        if len(doc) == 0:
            doc.close()
            QMessageBox.information(self, self.t("dlg_open_title"), self.t("err_no_pages"))
            return

        if self.doc is not None:
            self.doc.close()

        self.doc = doc
        self.current_path = path
        self._was_encrypted = was_encrypted
        self.page_index = 0
        self.undo_stack.clear()
        self._last_applied_crop = None
        self._saved_undo_depth = 0
        self._set_dirty(False)
        self.stack.setCurrentIndex(1)
        self.rebuild_page_list(select=0)

        self.lbl_file.setText(os.path.basename(path))
        self.statusBar().showMessage(self.t("status_loaded", n=len(doc)))

    def _renumber_page_list(self, select: int):
        """Aktualisiert Beschriftungen „Seite N“ / „Page N“ und die aktuelle Auswahl ohne Neu-Rendern."""
        if self.doc is None or len(self.doc) == 0:
            self.page_index = 0
            self.view.clear_page()
            self.stack.setCurrentIndex(0)
            self._set_enabled(False)
            self.lbl_page.setText(self.t("page_empty"))
            self.lbl_size.setText(self.t("size_empty"))
            self.page_info.setText(self.t("no_pages"))
            return

        index = max(0, min(select, len(self.doc) - 1))
        self.page_index = index

        self.page_list.blockSignals(True)
        for i in range(self.page_list.count()):
            self.page_list.item(i).setText(self.t("page_n", n=i + 1))
        self.page_list.clearSelection()
        self.page_list.setCurrentRow(index)
        self.page_list.blockSignals(False)

        self.show_page(index)
        self._set_enabled(True)
        self._update_selection_ui()

    def rebuild_page_list(self, select: int | None = None):
        if self.doc is None:
            return

        self.page_list.blockSignals(True)
        self.page_list.clear()
        for i, page in enumerate(self.doc):
            icon = self.make_thumbnail(page)
            self.page_list.addItem(QListWidgetItem(icon, self.t("page_n", n=i + 1)))
        self.page_list.blockSignals(False)

        index = self.page_index if select is None else select
        self._renumber_page_list(index)

    # -- Seiten verwalten -------------------------------------------------

    def selected_page_rows(self) -> list[int]:
        return sorted(
            {self.page_list.row(item) for item in self.page_list.selectedItems()},
            reverse=True,
        )

    def target_page_indices(self) -> list[int]:
        """Markierte Seiten (aufsteigend) oder die aktuelle Seite, falls nichts markiert ist."""
        if self.doc is None or len(self.doc) == 0:
            return []
        rows = sorted(
            i for i in {self.page_list.row(item) for item in self.page_list.selectedItems()}
            if 0 <= i < len(self.doc)
        )
        if rows:
            return rows
        return [self.page_index] if 0 <= self.page_index < len(self.doc) else []

    def _update_selection_ui(self):
        """Passt Zuschnitt-Knopf und Dreh-Tooltips an, wenn mehrere Seiten markiert sind."""
        selected_count = len(self.target_page_indices()) if self.doc is not None else 0
        if selected_count > 1:
            self.btn_apply.setText(self.t("apply_selected", n=selected_count))
            rot_tip = self.t("rotate_selected_tip", n=selected_count)
        else:
            self.btn_apply.setText(self.t("apply_crop"))
            rot_tip = self.t("rotate_tip")
        for button in (self.btn_rot_left, self.btn_rot_right, self.btn_rot_180):
            button.setToolTip(rot_tip)

    def show_page_menu(self, pos):
        if self.doc is None or len(self.doc) == 0:
            return

        item = self.page_list.itemAt(pos)
        if item is not None and item not in self.page_list.selectedItems():
            self.page_list.setCurrentItem(item)

        selected = self.page_list.selectedItems()
        menu = QMenu(self)

        if selected:
            rot_right = menu.addAction(self.t("menu_rot_right"))
            rot_right.triggered.connect(lambda: self.rotate_page(90))
            rot_left = menu.addAction(self.t("menu_rot_left"))
            rot_left.triggered.connect(lambda: self.rotate_page(-90))
            rot_180 = menu.addAction(self.t("menu_rot_180"))
            rot_180.triggered.connect(lambda: self.rotate_page(180))
            menu.addSeparator()

            del_color = "#f87171" if self.dark else "#dc2626"
            remove_action = menu.addAction(
                page_tool_icon("delete", del_color),
                self.t("menu_remove", n=len(selected)),
            )
            remove_action.triggered.connect(lambda: self.remove_selected_pages(True))
            rows = self.selected_page_rows()
            up_action = menu.addAction(self.t("menu_up"))
            up_action.setEnabled(rows != list(range(len(rows) - 1, -1, -1)))
            up_action.triggered.connect(lambda: self.move_selected_pages(max(0, min(rows) - 1)))
            down_action = menu.addAction(self.t("menu_down"))
            count = len(self.doc)
            down_action.setEnabled(rows != list(range(count - 1, count - len(rows) - 1, -1)))
            down_action.triggered.connect(lambda: self.move_selected_pages(min(count, max(rows) + 2)))
            menu.addSeparator()

        blank_action = menu.addAction(
            self.style().standardIcon(QStyle.SP_FileIcon),
            self.t("menu_blank"),
        )
        blank_action.triggered.connect(lambda: self.insert_blank_page())

        import_action = menu.addAction(
            self.style().standardIcon(QStyle.SP_DialogOpenButton),
            self.t("menu_import"),
        )
        import_action.triggered.connect(lambda: self.insert_pages_from_pdf())

        menu.exec(self.page_list.viewport().mapToGlobal(pos))

    def on_page_action(self, action: str, row: int):
        """Knöpfe der Leiste an einer Seite: Sie wirken nur auf diese Seite."""
        if self.doc is None or not 0 <= row < len(self.doc):
            return
        if action == "delete":
            self.remove_page(row)
        else:
            self.rotate_page(90 if action == "right" else -90, row)
        self.page_list.refresh_hover()

    def remove_page(self, row: int):
        """Entfernt ohne Rückfrage: Die Leiste soll schnell sein, und Rückgängig holt die Seite zurück."""
        if self.doc is None or not 0 <= row < len(self.doc):
            return
        if len(self.doc) <= 1:
            QMessageBox.information(self, self.t("remove_title"), self.t("remove_keep_one"))
            return
        self.remember_document()
        self.doc.delete_page(row)
        self.page_list.blockSignals(True)
        self.page_list.takeItem(row)
        self.page_list.blockSignals(False)
        select = self.page_index - 1 if row < self.page_index else self.page_index
        self._set_dirty(True)
        self._renumber_page_list(select)
        self.statusBar().showMessage(self.t("status_removed_one", n=row + 1))

    def remember_document(self, snapshot: bytes | None = None):
        """Merkt sich den komprimierten PDF-Stand, bevor Seiten entfernt oder eingefügt werden."""
        self._last_applied_crop = None
        data = self.doc.tobytes(deflate=True) if snapshot is None else snapshot
        self._push_undo(("doc", data, self.page_index))
        # Ganze PDF-Stände brauchen Speicher: Nur die letzten behalten, ältere Schritte entfallen
        stands = [i for i, entry in enumerate(self.undo_stack) if entry[0] == "doc"]
        if len(stands) > MAX_DOC_UNDO:
            dropped = stands[0] + 1
            del self.undo_stack[:dropped]
            if self._saved_undo_depth is not None:
                self._saved_undo_depth = (
                    self._saved_undo_depth - dropped if self._saved_undo_depth >= dropped else None
                )

    def move_selected_pages(self, target: int):
        """Verschiebt die markierten Seiten vor die Position „target“."""
        if self.doc is None:
            return
        rows = self.selected_page_rows()
        count = len(self.doc)
        order = new_page_order(count, rows, target)
        if not rows or order == list(range(count)):
            return

        self._last_applied_crop = None
        self._push_undo(("move", [order.index(i) for i in range(count)]))
        self.apply_page_order(order, [order.index(row) for row in rows])
        self._update_undo_button()
        self.statusBar().showMessage(self.t("status_moved", n=len(rows)))

    def apply_page_order(self, order: list[int], selected: list[int]):
        """Ordnet Dokument und Vorschaubilder neu; Zuschnitte und Drehungen bleiben bei ihrer Seite."""
        current = order.index(self.page_index)
        icons = [self.page_list.item(i).icon() for i in order]
        self.doc.select(order)

        self.page_list.blockSignals(True)
        for row, icon in enumerate(icons):
            self.page_list.item(row).setIcon(icon)
        self.page_list.clearSelection()
        self.page_list.setCurrentRow(current)
        for row in selected:
            self.page_list.item(row).setSelected(True)
        self.page_list.blockSignals(False)

        self.page_index = current
        self.show_page(current)

    def remove_selected_pages(self, confirm: bool = True):
        if self.doc is None:
            return

        rows = self.selected_page_rows()
        if not rows:
            return

        if len(rows) >= len(self.doc):
            QMessageBox.information(self, self.t("remove_multi_title"), self.t("remove_keep_one"))
            return

        if confirm:
            answer = QMessageBox.question(
                self,
                self.t("remove_multi_title"),
                self.t("remove_confirm", n=len(rows)),
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                return

        self.remember_document()
        self.page_list.blockSignals(True)
        for row in rows:
            self.doc.delete_page(row)
            self.page_list.takeItem(row)
        self.page_list.blockSignals(False)

        new_index = max(0, rows[-1] - 1)
        self._set_dirty(True)
        self._renumber_page_list(new_index)
        self.statusBar().showMessage(self.t("status_removed_many", n=len(rows)))

    def insert_blank_page(self):
        if self.doc is None or len(self.doc) == 0:
            return

        page = self.doc[self.page_index]
        rotation = page.rotation
        media = pymupdf.Rect(page.mediabox)
        cropbox = pymupdf.Rect(page.cropbox)
        width = media.width
        height = media.height
        # CropBox relativ zur (0,0)-MediaBox der neuen Seite abbilden:
        # In PyMuPDF liegt cropbox.y bereits im Top-Down-System ab 0.0, nur x ist gegen media.x0 verschoben
        rel_crop = pymupdf.Rect(
            cropbox.x0 - media.x0, cropbox.y0,
            cropbox.x1 - media.x0, cropbox.y1,
        )

        pos = self.page_index + 1
        self.remember_document()
        new_page = self.doc.new_page(pno=pos, width=width, height=height)
        new_page.set_rotation(rotation)
        clamped = rel_crop & new_page.mediabox
        if clamped.width >= 2.0 and clamped.height >= 2.0:
            try:
                new_page.set_cropbox(clamped)
            except ValueError:
                pass

        self.page_list.blockSignals(True)
        self.page_list.insertItem(pos, QListWidgetItem(self.make_thumbnail(new_page), self.t("page_n", n=pos + 1)))
        self.page_list.blockSignals(False)
        self._set_dirty(True)
        self._renumber_page_list(pos)
        self.statusBar().showMessage(self.t("status_blank"))

    def insert_pages_from_pdf(self):
        if self.doc is None:
            return
        path = self.choose_pdf(self.t("dlg_add_title"))
        if path:
            self.insert_pages_from_path(path)

    def insert_pages_from_path(self, path: str):
        if self.doc is None:
            return
        try:
            src = pymupdf.open(path)
        except Exception as exc:
            QMessageBox.critical(self, self.t("add_title"), self.t("err_open", exc=exc))
            return

        try:
            if not src.is_pdf:
                QMessageBox.warning(self, self.t("add_title"), self.t("err_add_not_pdf"))
                return

            if src.needs_pass:
                password, ok = QInputDialog.getText(
                    self, self.t("pw_title"), self.t("pw_add"), QLineEdit.Password
                )
                if not ok:
                    return
                if not src.authenticate(password):
                    QMessageBox.warning(self, self.t("pw_title"), self.t("pw_wrong"))
                    return

            count = len(src)
            if count == 0:
                QMessageBox.information(self, self.t("add_title"), self.t("err_add_no_pages"))
                return

            start = min(self.page_index + 1, len(self.doc))
            snapshot = self.doc.tobytes(deflate=True)
            try:
                self.doc.insert_pdf(src, start_at=start)
            except Exception as exc:
                QMessageBox.critical(self, self.t("add_title"), self.t("err_insert", exc=exc))
                return
            self.remember_document(snapshot)
        finally:
            src.close()

        self.page_list.blockSignals(True)
        for offset in range(count):
            idx = start + offset
            self.page_list.insertItem(
                idx, QListWidgetItem(self.make_thumbnail(self.doc[idx]), self.t("page_n", n=idx + 1))
            )
        self.page_list.blockSignals(False)
        self._set_dirty(True)
        self._renumber_page_list(start)
        self.statusBar().showMessage(self.t("status_added", n=count, name=os.path.basename(path)))

    def make_thumbnail(self, page: pymupdf.Page) -> QIcon:
        try:
            # Obergrenze (240 px) verhindert riesige Thumbnails bei A0-/CAD-PDFs
            max_dim = max(page.rect.width, page.rect.height, 1.0)
            zoom = max(0.01, min(0.22, 240.0 / max_dim))
            pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
            image = QImage(
                pix.samples, pix.width, pix.height, pix.stride, QImage.Format_RGB888
            ).copy()
            pm = QPixmap.fromImage(image)
        except Exception:
            pm = QPixmap(80, 110)
            pm.fill(QColor("#eef2f7"))

        canvas = QPixmap(pm.width() + 10, pm.height() + 10)
        canvas.fill(Qt.transparent)
        painter = QPainter(canvas)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(QColor("#d7dce5"), 1))
        painter.setBrush(QColor("#ffffff"))
        painter.drawRoundedRect(0.5, 0.5, canvas.width() - 1, canvas.height() - 1, 4, 4)
        painter.drawPixmap(5, 5, pm)
        painter.end()
        return QIcon(canvas)

    # -- Seiten ------------------------------------------------------------

    def goto_page(self, index: int):
        if self.doc is None or index < 0 or index >= len(self.doc):
            return
        self.page_index = index
        self.show_page(index)

    def show_page(self, index: int):
        if self.doc is None or not 0 <= index < len(self.doc):
            return
        page = self.doc[index]
        size = fmt_page_size(page)
        self.view.show_page(page)
        self.view.set_crop_rect(QRectF(self.view.page_rect))
        self.zoom_label.setText(f"{self.view.view_scale * 100:.0f}%")
        self.lbl_page.setText(self.t("page_of", i=index + 1, n=len(self.doc)))
        self.lbl_size.setText(self.t("size_fmt", size=size))
        self.page_info.setText(
            self.t("pages_info_one", size=size) if len(self.doc) == 1
            else self.t("pages_info_many", n=len(self.doc), size=size)
        )
        self.clear_spins()
        self._update_undo_button()
        self.update_status()

    def update_status(self):
        if self.doc is None or not 0 <= self.page_index < len(self.doc):
            return
        page = self.doc[self.page_index]
        self.statusBar().showMessage(
            self.t(
                "status_bar",
                name=os.path.basename(self.current_path or ""),
                i=self.page_index + 1,
                n=len(self.doc),
                size=fmt_page_size(page),
                rot=page.rotation,
            )
        )

    # -- Zuschnitt ---------------------------------------------------------

    def on_crop_changed(self, rect: QRectF | None):
        if self._updating_spins:
            return
        if rect is None:
            self.clear_spins()
            self._update_undo_button()
            return
        self._updating_spins = True
        to_mm = PT_TO_MM / self.view.render_zoom
        page = self.view.page_rect
        self.spins["top"].setValue((rect.top() - page.top()) * to_mm)
        self.spins["bottom"].setValue((page.bottom() - rect.bottom()) * to_mm)
        self.spins["left"].setValue((rect.left() - page.left()) * to_mm)
        self.spins["right"].setValue((page.right() - rect.right()) * to_mm)
        self._updating_spins = False
        self._update_undo_button()

    def clear_spins(self):
        self._updating_spins = True
        for spin in self.spins.values():
            spin.setValue(0.0)
        self._updating_spins = False

    def on_spin_changed(self, side: str):
        """Bewegt nur die Linie der geänderten Seite; sie kann die gegenüberliegende nicht überholen."""
        if self._updating_spins or not self.view.has_page or self.view.crop_rect is None:
            return
        distance = self.spins[side].value() * MM_TO_PT * self.view.render_zoom
        page = self.view.page_rect
        min_w, min_h = self.view.min_crop_size()
        rect = QRectF(self.view.crop_rect)
        if side == "top":
            rect.setTop(min(page.top() + distance, rect.bottom() - min_h))
        elif side == "bottom":
            rect.setBottom(max(page.bottom() - distance, rect.top() + min_h))
        elif side == "left":
            rect.setLeft(min(page.left() + distance, rect.right() - min_w))
        else:
            rect.setRight(max(page.right() - distance, rect.left() + min_w))
        self.view.set_crop_rect(rect)       # Meldet zurück und zeigt so auch einen begrenzten Wert

    def select_full_page(self):
        if not self.view.has_page:
            return
        self.view.set_crop_rect(QRectF(self.view.page_rect))
        self.statusBar().showMessage(self.t("status_full_page"))

    def apply_current(self):
        self.apply_crop(False)

    def apply_crop(self, all_pages: bool):
        if self.doc is None or self.view.crop_rect is None:
            QMessageBox.information(self, self.t("crop_title"), self.t("crop_hint_first"))
            return

        # Eingetippte Millimeterwerte in den Feldern auch ohne Enter/Tab sofort übernehmen
        for spin in self.spins.values():
            spin.interpretText()

        margins = self.view.crop_margins_pt()
        if margins is not None and self.view.has_modified_crop():
            targets = list(range(len(self.doc))) if all_pages else self.target_page_indices()
        elif all_pages and self._last_applied_crop is not None:
            done_set, margins = self._last_applied_crop
            targets = [i for i in range(len(self.doc)) if i not in done_set]
            if not targets:
                self.statusBar().showMessage(self.t("status_no_other_pages"))
                return
        else:
            self.statusBar().showMessage(self.t("status_no_crop_change"))
            return

        top, bottom, left, right = margins
        snapshot = self.doc.tobytes(deflate=True)

        before = []
        skipped = 0
        for index in targets:
            page = self.doc[index]
            rect = margins_to_pdf_rect(page, top, bottom, left, right)
            if rect is None:
                skipped += 1
                continue

            old_crop = pymupdf.Rect(page.cropbox)
            try:
                # Ziel-CropBox zuerst validieren, dann Inhalte außerhalb dauerhaft entfernen
                page.set_cropbox(rect)
                redact_outside_margins(page, rect)
                page.set_cropbox(rect)
            except ValueError:
                try:
                    page.set_cropbox(old_crop)
                except ValueError:
                    pass
                skipped += 1
                continue

            before.append((index, old_crop, page.rotation))
            self.page_list.item(index).setIcon(self.make_thumbnail(page))

        if before:
            self.remember_document(snapshot)
            applied_indices = {idx for idx, _, _ in before}
            self._last_applied_crop = None if all_pages else (applied_indices, (top, bottom, left, right))
            self.show_page(self.page_index)
            extra = self.t("crop_skipped", n=skipped) if skipped else ""
            self.statusBar().showMessage(self.t("status_cropped", n=len(before), extra=extra))
        elif skipped:
            QMessageBox.warning(self, self.t("crop_title"), self.t("err_crop_too_big"))

    def undo(self):
        if self.doc is None:
            return
        # Noch nicht angewendete Linien sind immer der neueste Schritt: Jeder andere setzt sie zurück
        if self.view.has_modified_crop():
            self.show_page(self.page_index)
            self.statusBar().showMessage(self.t("status_lines_reset"))
            return
        if not self.undo_stack:
            self._update_undo_button()
            self.statusBar().showMessage(self.t("status_nothing_undo"))
            return
        entry = self.undo_stack.pop()
        self._last_applied_crop = None
        if entry[0] == "move":
            order = entry[1]
            self.apply_page_order(order, [order.index(self.page_index)])
            self._sync_dirty_after_undo()
            self._update_undo_button()
            self.statusBar().showMessage(self.t("status_undo_move"))
            return
        if entry[0] == "doc":
            old_doc = self.doc
            try:
                restored = pymupdf.open("pdf", entry[1])
            except Exception as exc:
                QMessageBox.critical(self, self.t("undo"), self.t("err_undo_restore", exc=exc))
                return
            self.doc = restored
            self.stack.setCurrentIndex(1)
            self.rebuild_page_list(select=entry[2])
            old_doc.close()
            self._sync_dirty_after_undo()
            self._update_undo_button()
            self.statusBar().showMessage(self.t("status_undo_doc", n=len(self.doc)))
            return

        changed = entry[1]
        for index, old_crop, old_rot in changed:
            if not 0 <= index < len(self.doc):
                continue
            page = self.doc[index]
            try:
                page.set_cropbox(old_crop)
            except ValueError:
                pass
            page.set_rotation(old_rot)
            self.page_list.item(index).setIcon(self.make_thumbnail(page))
        if self.page_index in [index for index, _, _ in changed]:
            self.show_page(self.page_index)
        elif changed:               # Die betroffene Seite zeigen, damit die Änderung sichtbar ist
            self.page_list.clearSelection()
            self.page_list.setCurrentRow(changed[0][0])
        self._sync_dirty_after_undo()
        self._update_undo_button()
        self.statusBar().showMessage(
            self.t("status_undo_many", n=len(changed)) if len(changed) > 1
            else self.t("status_undo_one", n=changed[0][0] + 1)
        )

    def rotate_page(self, angle: int, index: int | None = None):
        if self.doc is None:
            return
        if index is None:
            targets = self.target_page_indices()
        else:
            targets = [index] if 0 <= index < len(self.doc) else []
        if not targets:
            return

        before = []
        for idx in targets:
            page = self.doc[idx]
            before.append((idx, pymupdf.Rect(page.cropbox), page.rotation))
            page.set_rotation((page.rotation + angle) % 360)
            self.page_list.item(idx).setIcon(self.make_thumbnail(page))

        self._last_applied_crop = None
        self._push_undo(("pages", before))
        if self.page_index in targets:      # Sonst blieben gezogene Linien der gezeigten Seite nicht erhalten
            self.show_page(self.page_index)
        else:
            self._update_undo_button()
        if len(targets) == 1:
            self.statusBar().showMessage(self.t("status_rotated", n=targets[0] + 1, angle=angle))
        else:
            self.statusBar().showMessage(self.t("status_rotated_many", n=len(targets), angle=angle))

    def on_zoom_changed(self, scale: float):
        self.zoom_label.setText(f"{scale * 100:.0f}%")

    def zoom(self, factor: float):
        if self.view.has_page:
            self.view.zoom_by(factor)

    def zoom_fit(self):
        if self.view.has_page:
            self.view.fit_page()

    # -- Speichern ---------------------------------------------------------

    def save_dialog(self) -> bool:
        if self.doc is None:
            return False

        # Hinweis, wenn Schnittlinien verschoben, aber noch nicht angewendet wurden
        if self.view.has_modified_crop():
            answer = QMessageBox.question(
                self,
                self.t("pending_crop_title"),
                self.t("pending_crop_text"),
                QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel,
                QMessageBox.Yes,
            )
            if answer == QMessageBox.Cancel:
                return False
            if answer == QMessageBox.Yes:
                self.apply_crop(False)

        base = os.path.splitext(os.path.basename(self.current_path or "dokument.pdf"))[0]
        suggested = os.path.join(
            os.path.dirname(self.current_path or ""), f"{base}{self.t('save_suffix')}"
        )

        dialog = QFileDialog(self, self.t("dlg_save_title"))
        dialog.setAcceptMode(QFileDialog.AcceptSave)
        dialog.setFileMode(QFileDialog.AnyFile)
        dialog.setNameFilter(self.t("dlg_filter_save"))
        dialog.setDefaultSuffix("pdf")
        dialog.selectFile(suggested)
        dialog.setOption(QFileDialog.DontUseNativeDialog, True)
        dialog.setStyleSheet(self.dialog_qss())

        if dialog.exec():
            files = dialog.selectedFiles()
            if files:
                return self.save_pdf(files[0])
        return False

    def save_pdf(self, path: str, notify: bool = True) -> bool:
        if self.doc is None:
            return False
        if not path.lower().endswith(".pdf"):
            path += ".pdf"

        same = (
            self.current_path is not None
            and os.path.realpath(path) == os.path.realpath(self.current_path)
        )
        if self._was_encrypted:
            answer = QMessageBox.warning(
                self,
                self.t("enc_warn_title"),
                self.t("enc_warn_text" if same else "enc_warn_copy_text"),
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No if same else QMessageBox.Yes,
            )
            if answer != QMessageBox.Yes:
                return False

        target_dir = os.path.dirname(os.path.abspath(path)) or "."
        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile(
                dir=target_dir, prefix=".pdfcut_", suffix=".tmp", delete=False
            ) as handle:
                tmp_path = handle.name

            # Immer erst atomar in eine temporäre Datei schreiben
            self.doc.save(tmp_path, garbage=4, deflate=True)

            if same:
                # Vor dem Schließen der offenen Datei Ziel ersetzen; bei Fehler bleibt self.doc offen
                old_doc = self.doc
                old_doc.close()
                try:
                    os.replace(tmp_path, path)
                    tmp_path = None
                    self.doc = pymupdf.open(path)
                except Exception:
                    # Fallback: Arbeitsstand aus Temp-Datei oder Original wieder öffnen, damit self.doc nie geschlossen bleibt
                    recovery = tmp_path if tmp_path and os.path.exists(tmp_path) else path
                    try:
                        self.doc = pymupdf.open(recovery)
                    except Exception:
                        self.doc = None
                        self.current_path = None
                        self.undo_stack.clear()
                        self._saved_undo_depth = 0
                        self._set_dirty(False)
                        self.lbl_file.setText("–")
                        self.page_list.clear()
                        self._renumber_page_list(0)
                    raise
                self.current_path = path
                self._was_encrypted = False
            else:
                os.replace(tmp_path, path)
                tmp_path = None

            self._saved_undo_depth = len(self.undo_stack)
            self._set_dirty(False)
            self.statusBar().showMessage(self.t("status_saved", path=path))
            if notify:
                QMessageBox.information(
                    self, self.t("saved_title"), self.t("saved_text", path=path)
                )
            return True
        except Exception as exc:
            QMessageBox.critical(self, self.t("save_err_title"), self.t("save_err_text", exc=exc))
            return False
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass

    # -- Drag & Drop -------------------------------------------------------

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.toLocalFile().lower().endswith(".pdf"):
                    event.acceptProposedAction()
                    return
        event.ignore()

    def dropEvent(self, event):
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            if path.lower().endswith(".pdf"):
                event.acceptProposedAction()
                QTimer.singleShot(0, lambda p=path: self.open_pdf(p))
                return
        event.ignore()

    def closeEvent(self, event):
        if not self._confirm_discard_changes():
            event.ignore()
            return
        if self._update_thread is not None and self._update_thread.isRunning():
            self._update_thread.disconnect()
            self._update_thread.quit()
            self._update_thread.wait(500)
        if self.doc is not None:
            self.doc.close()
            self.doc = None
        super().closeEvent(event)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("PDF-CUT")
    app.setApplicationVersion("1.0")
    # Gleich wie der Fenstertitel, sonst hängt Qt den Namen ein zweites Mal an
    app.setApplicationDisplayName("PDF-CUT V1.0")

    settings = QSettings("PDF-CUT", "PDF-CUT")
    dark = settings.value("dark", False, type=bool)

    icon_path = resource_path("assets", "icon.png")
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))

    app.setStyleSheet(QSS_DARK if dark else QSS_LIGHT)
    window = MainWindow()
    window.show()

    if len(sys.argv) > 1:
        path = sys.argv[1]
        if os.path.isfile(path):
            window.open_pdf(path)

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
