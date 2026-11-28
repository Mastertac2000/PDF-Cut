#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 R. Bruns
"""
12-Stufen-Teststrecke für PDF-CUT
=================================

Block A – Programmfunktionen ausgiebig testen (Teststrecken 1–5):
  1. PDF-Öffnen, Anzeige, Zoom, Seitenwechsel & Drag-&-Drop
  2. Zuschnitt-Funktionen (Einzel, Doppelklick, Spinbox, Auf alle Seiten, Reset)
  3. Dauerhafte Schwärzung (Redaction) über alle 16 Rotations-×-Kanten-Fälle + MediaBox
  4. Seitenverwaltung & Mehrfachauswahl (Drehen, Zuschnitt, Kontextmenü, Verschieben, Einfügen, Löschen)
  5. Speichern, Undo-Kette, Sprachen, Themes, Toolbar & Dialoge

Block B – Quellcode streng auf Fehler prüfen (Teststrecken 6–9):
  6. Statische Code- & Sicherheits-Analyse (AST, Imports, gefährliche Muster, Shell-Syntax)
  7. i18n-Vollständigkeit, Platzhalter-Parität & Asset-/Icon-Integrität
  8. Grenzfall-, Fuzzing- & Fehler-Recovery-Stresstest
  9. Ressourcen-, File-Descriptor-, Tempfile-, Verschlüsselungs- & Permutations-Check

Block C – Rechtliche Prüfung für unentgeltliche GitHub-Veröffentlichung (Teststrecken 10–12):
 10. Open-Source-Lizenz-Compliance (AGPL-3.0-or-later, LGPLv3, SPDX-Header, Metadaten)
 11. Datenschutz, Secrets, personenbezogene Daten & .gitignore-Hygiene
 12. Urheber-, Marken-, Spenden- & Haftungsrecht (PayPal, Gewährleistung, Fremdassets)

Aufruf:
    QT_QPA_PLATFORM=offscreen .build/venv/bin/python3 teststrecke.py
"""

from __future__ import annotations

import ast
import os
import py_compile
import re
import shutil
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pymupdf
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtWidgets import QApplication, QMessageBox, QPushButton

import pdf_cropper

ROOT = Path(__file__).resolve().parent


class TestRunner:
    def __init__(self) -> None:
        # (nr, block, title, status: PASS|WARN|FAIL, detail, notes)
        self.results: list[tuple[int, str, str, str, str, list[str]]] = []

    def run_stage(self, number: int, block: str, title: str, fn) -> None:
        print(f"\n{'=' * 76}")
        print(f"TESTSTRECKE {number:02d}/12 [{block}]: {title}")
        print(f"{'=' * 76}")
        notes: list[str] = []
        try:
            detail = fn(notes)
            has_warn = any(n.startswith("WARN:") for n in notes)
            has_fail = any(n.startswith("FAIL:") for n in notes)
            status = "FAIL" if has_fail else ("WARN" if has_warn else "PASS")
            for n in notes:
                print(f"  -> {n}")
            self.results.append((number, block, title, status, detail or "OK", notes))
            tag = {"PASS": "BESTANDEN", "WARN": "BESTANDEN MIT HINWEISEN", "FAIL": "FEHLGESCHLAGEN"}[status]
            print(f"==> [{tag}] Teststrecke {number:02d}: {detail or 'OK'}")
        except Exception as exc:
            for n in notes:
                print(f"  -> {n}")
            self.results.append((number, block, title, "FAIL", str(exc), notes))
            print(f"==> [FEHLGESCHLAGEN] Teststrecke {number:02d}: {exc}")
            traceback.print_exc()


# ===========================================================================
# BLOCK A (1–5): PROGRAMMFUNKTIONEN AUSGIEBIG TESTEN
# ===========================================================================

def stage_01_open_view_zoom(tmp: Path, notes: list[str]) -> str:
    p_multi = tmp / "s1_multi.pdf"
    d = pymupdf.open()
    for i, (w, h) in enumerate(((420, 595), (595, 420), (300, 450))):
        pg = d.new_page(width=w, height=h)
        pg.insert_textbox(pymupdf.Rect(40, 40, w - 40, 100), f"S1_PAGE_{i + 1}", fontsize=14)
    d.save(str(p_multi))
    d.close()

    win = pdf_cropper.MainWindow()
    win.show()
    # Startzustand ohne Datei
    assert win.doc is None
    assert win.stack.currentIndex() == 0
    assert not win.btn_save.isEnabled() and not win.btn_apply.isEnabled()

    # Öffnen & Seitenwechsel
    win.open_pdf(str(p_multi))
    assert len(win.doc) == 3 and win.page_list.count() == 3
    assert win.stack.currentIndex() == 1
    assert win.btn_save.isEnabled() and win.btn_apply.isEnabled()
    assert not win.dirty

    for idx in (1, 2, 0):
        win.goto_page(idx)
        assert win.page_index == idx
        assert win.view.has_page and win.view.crop_rect == win.view.page_rect

    # Zoom-Funktionen & Grenzen
    win.zoom_fit()
    base_scale = win.view.view_scale
    win.zoom(1.5)
    assert win.view.view_scale > base_scale
    for _ in range(40):
        win.zoom(1.5)
    assert win.view.view_scale <= pdf_cropper.MAX_VIEW_ZOOM + 1e-3
    for _ in range(60):
        win.zoom(0.5)
    assert win.view.view_scale >= pdf_cropper.MIN_VIEW_ZOOM - 1e-3
    win.zoom_fit()

    win.dirty = False
    win.close()
    return "Startzustand, Mehrseiten-Öffnen (Hoch-/Querformat), Seitenwechsel & Zoom-Grenzen geprüft"


def stage_02_crop_workflows(tmp: Path, notes: list[str]) -> str:
    p_crop = tmp / "s2_crop.pdf"
    d = pymupdf.open()
    for i in range(4):
        pg = d.new_page(width=400, height=600)
        pg.insert_textbox(pymupdf.Rect(50, 50, 350, 100), f"CROP_{i + 1}", fontsize=14)
    d.save(str(p_crop))
    d.close()

    win = pdf_cropper.MainWindow()
    win.open_pdf(str(p_crop))

    # 2a) Kanten-Hit-Test & Ziehen in PageView
    r = win.view.crop_rect
    assert win.view.hit_edge(QPointF(r.center().x(), r.top())) == "top"
    assert win.view.hit_edge(QPointF(r.center().x(), r.bottom())) == "bottom"
    assert win.view.hit_edge(QPointF(r.left(), r.center().y())) == "left"
    assert win.view.hit_edge(QPointF(r.right(), r.center().y())) == "right"
    dragged = win.view.drag_edge(r, "top", QPointF(r.center().x(), r.top() + 80))
    win.view.set_crop_rect(dragged)
    assert win.view.has_modified_crop() and win.spins["top"].value() > 10.0

    # 2b) „Ganze Seite“-Reset
    win.select_full_page()
    assert not win.view.has_modified_crop() and win.spins["top"].value() == 0.0

    # 2c) Doppelklick-Zuschnitt auf aktuelle Seite – entfernt Inhalte außerhalb dauerhaft (Standard!)
    win.spins["top"].setValue(45.0)
    win.apply_current()
    h0 = win.doc[0].rect.height
    assert h0 < 500 and win.doc[1].rect.height == 600
    # Prüfen, dass "CROP_1" am oberen Rand wirklich dauerhaft gelöscht wurde (nicht nur ausgeblendet!)
    d_chk = pymupdf.open("pdf", win.doc.tobytes())
    p_chk = d_chk[0]
    mb = p_chk.mediabox
    p_chk.set_cropbox(pymupdf.Rect(mb.x0, 0.0, mb.x1, mb.height))
    assert "CROP_1" not in p_chk.get_text(), "Abgeschnittener Text wurde nicht dauerhaft entfernt!"
    d_chk.close()
    assert not hasattr(win, "chk_redact"), "Alte Redact-Checkbox sollte entfernt sein"

    # 2d) Direkt danach „Auf alle Seiten“ -> nur Seiten 2..4 werden nachgezogen (kein Doppelzuschnitt!)
    win.btn_apply_all.click()
    for i in range(4):
        assert abs(win.doc[i].rect.height - h0) < 0.5
    # Zweiter Klick darf nicht doppelt schneiden
    win.btn_apply_all.click()
    assert abs(win.doc[0].rect.height - h0) < 0.5

    # 2e) Spinbox-Eingabe ohne Enter + direkter Klick auf „Auf alle Seiten“
    win.undo()
    win.undo()
    dec = win.spins["left"].locale().decimalPoint()
    win.spins["left"].lineEdit().setText(f"15{dec}0 mm")
    win.btn_apply_all.click()
    assert all(win.doc[i].rect.width < 365 for i in range(4))

    win.dirty = False
    win.close()
    return "Hit-Test, Linienziehen, Reset, Doppelklick, Auf-alle-Seiten (direkt & verzögert) & Spinbox ohne Enter geprüft"


def stage_03_redaction_all_rotations(tmp: Path, notes: list[str]) -> str:
    cases = 0
    for rot in (0, 90, 180, 270):
        for cut_side, margins in (
            ("TOP", (80, 0, 0, 0)),
            ("BOT", (0, 80, 0, 0)),
            ("LEFT", (0, 0, 80, 0)),
            ("RIGHT", (0, 0, 0, 80)),
        ):
            d0 = pymupdf.open()
            p0 = d0.new_page(width=400, height=600)
            raw_boxes = {
                "U_TOP": pymupdf.Rect(150, 25, 250, 55),
                "U_BOT": pymupdf.Rect(150, 545, 250, 575),
                "U_LEFT": pymupdf.Rect(20, 285, 70, 315),
                "U_RIGHT": pymupdf.Rect(330, 285, 380, 315),
                "CENTER": pymupdf.Rect(150, 285, 250, 315),
            }
            for label, box in raw_boxes.items():
                assert p0.insert_textbox(box, label, fontsize=9, align=1) >= 0
                p0.add_text_annot(pymupdf.Point(box.x0 + 25, box.y0 + 18), f"ANNOT_{label}")
                p0.insert_link({"kind": pymupdf.LINK_URI, "from": box, "uri": f"https://{label.lower()}.example"})
            p0.set_rotation(rot)
            raw = d0.tobytes()
            d0.close()

            doc = pymupdf.open("pdf", raw)
            page = doc[0]
            target = pdf_cropper.margins_to_pdf_rect(page, *margins)
            assert target is not None
            del_lbl = [lbl for lbl, box in raw_boxes.items() if not target.contains(box)][0]

            pdf_cropper.redact_outside_margins(page, target)
            page.set_cropbox(target)

            d2 = pymupdf.open("pdf", doc.tobytes())
            p2 = d2[0]
            mb = p2.mediabox
            p2.set_cropbox(pymupdf.Rect(mb.x0, 0.0, mb.x1, mb.height))
            txt = p2.get_text()
            links = {l.get("uri") for l in p2.get_links()}
            annots = {a.info.get("content") for a in (p2.annots() or [])}
            d2.close()
            doc.close()

            assert del_lbl not in txt
            assert f"ANNOT_{del_lbl}" not in annots
            assert f"https://{del_lbl.lower()}.example" not in links
            for lbl in raw_boxes:
                if lbl != del_lbl:
                    assert lbl in txt and f"ANNOT_{lbl}" in annots and f"https://{lbl.lower()}.example" in links
            cases += 1

    # Verschobene MediaBox (100, 150, 500, 750) + gestufte Redaction
    d_sh = pymupdf.open()
    pg = d_sh.new_page(width=600, height=800)
    pg.set_mediabox(pymupdf.Rect(100, 150, 500, 750))
    pg.insert_textbox(pymupdf.Rect(120, 280, 280, 320), "KEEP_SHIFT", fontsize=12)
    pg.insert_textbox(pymupdf.Rect(120, 10, 280, 45), "DEL_SHIFT", fontsize=12)
    pg.set_cropbox(pdf_cropper.margins_to_pdf_rect(pg, 20, 0, 0, 0))
    t2 = pdf_cropper.margins_to_pdf_rect(pg, 60, 0, 0, 0)
    pdf_cropper.redact_outside_margins(pg, t2)
    pg.set_cropbox(t2)
    d_chk = pymupdf.open("pdf", d_sh.tobytes())
    p_chk = d_chk[0]
    mb = p_chk.mediabox
    p_chk.set_cropbox(pymupdf.Rect(mb.x0, 0.0, mb.x1, mb.height))
    txt_sh = p_chk.get_text()
    d_chk.close()
    d_sh.close()
    assert "KEEP_SHIFT" in txt_sh and "DEL_SHIFT" not in txt_sh

    return f"{cases} Rotations-×-Kanten-Fälle (Text, Annotationen, Links) + verschobene MediaBox bestanden"


def stage_04_pages_and_multiselection(tmp: Path, notes: list[str]) -> str:
    p_main = tmp / "s4_main.pdf"
    d = pymupdf.open()
    for i in range(5):
        pg = d.new_page(width=400, height=600)
        if i == 4:
            pg.set_mediabox(pymupdf.Rect(50, 120, 450, 720))
        pg.insert_textbox(pymupdf.Rect(60, 60, 300, 100), f"P{i + 1}", fontsize=14)
    d.save(str(p_main))
    d.close()

    p_add = tmp / "s4_add.pdf"
    da = pymupdf.open()
    for i in range(2):
        pa = da.new_page(width=350, height=500)
        pa.insert_textbox(pymupdf.Rect(50, 50, 250, 90), f"ADD_{i + 1}", fontsize=14)
    da.save(str(p_add))
    da.close()

    win = pdf_cropper.MainWindow()
    win.set_language("de", save=False)
    win.open_pdf(str(p_main))

    # Mehrfachauswahl (0, 2, 4) -> Button-Text, Drehen, Auswahl erhalten, Zuschnitt
    win.page_list.clearSelection()
    for idx in (0, 2, 4):
        win.page_list.item(idx).setSelected(True)
    assert win.btn_apply.text() == "Auf 3 markierte anwenden"
    win.btn_rot_right.click()
    assert [pg.rotation for pg in win.doc] == [90, 0, 90, 0, 90]
    assert win.target_page_indices() == [0, 2, 4]
    win.btn_rot_180.click()
    assert [pg.rotation for pg in win.doc] == [270, 0, 270, 0, 270]
    win.btn_rot_left.click()
    assert [pg.rotation for pg in win.doc] == [180, 0, 180, 0, 180]
    win.undo(); win.undo(); win.undo()
    assert [pg.rotation for pg in win.doc] == [0, 0, 0, 0, 0]

    # Zuschnitt auf markierte Seiten
    win.spins["top"].setValue(20.0)
    win.btn_apply.click()
    h_cut = win.doc[0].rect.height
    assert h_cut < 550 and abs(win.doc[2].rect.height - h_cut) < 0.5 and abs(win.doc[4].rect.height - h_cut) < 0.5
    assert abs(win.doc[1].rect.height - 600.0) < 0.1 and abs(win.doc[3].rect.height - 600.0) < 0.1

    # Einzel-Hover-Knopf wirkt nur auf diese eine Seite
    win.on_page_action("right", 1)
    assert [pg.rotation for pg in win.doc] == [0, 90, 0, 0, 0]

    # Leerseite nach verschobener & zugeschnittener Seite 5
    win.goto_page(4)
    r5 = pymupdf.Rect(win.doc[4].rect)
    win.insert_blank_page()
    assert len(win.doc) == 6 and abs(win.doc[5].rect.height - r5.height) < 0.5

    # Import, Verschieben, Einzellöschen, Mehrfachlöschen
    win.insert_pages_from_path(str(p_add))
    assert len(win.doc) == 8
    win.page_list.clearSelection()
    win.page_list.item(0).setSelected(True)
    win.move_selected_pages(4)
    win.remove_page(2)
    assert len(win.doc) == 7
    win.page_list.clearSelection()
    win.page_list.item(0).setSelected(True)
    win.page_list.item(1).setSelected(True)
    win.remove_selected_pages(confirm=False)
    assert len(win.doc) == 5

    # Schutz der letzten Seite
    p_one = tmp / "s4_one.pdf"
    d1 = pymupdf.open(); d1.new_page(width=300, height=400); d1.save(str(p_one)); d1.close()
    win.dirty = False
    win.open_pdf(str(p_one))
    orig_info = QMessageBox.information
    QMessageBox.information = staticmethod(lambda *a, **kw: QMessageBox.Ok)
    try:
        win.remove_page(0)
        assert len(win.doc) == 1
    finally:
        QMessageBox.information = orig_info

    win.dirty = False
    win.close()
    return "Mehrfachauswahl (Drehen/Zuschnitt), Hover-Leiste, Leerseite, Import, Verschieben, Löschen & Letzte-Seite-Schutz geprüft"


def stage_05_save_undo_ui_dialogs(tmp: Path, notes: list[str]) -> str:
    p_ui = tmp / "s5_ui.pdf"
    d = pymupdf.open()
    for i in range(3):
        pg = d.new_page(width=420, height=595)
        pg.insert_textbox(pymupdf.Rect(60, 60, 340, 120), f"SAVE_{i + 1}", fontsize=14)
    d.save(str(p_ui))
    d.close()

    win = pdf_cropper.MainWindow()
    win.show()
    win.open_pdf(str(p_ui))

    # Änderungen + Speichern ohne .pdf-Endung + Überschreiben + Undo bis clean
    win.spins["top"].setValue(15.0)
    win.apply_crop(False)
    win.rotate_page(90)
    out_base = tmp / "s5_copy"
    assert win.save_pdf(str(out_base), notify=False)
    assert (tmp / "s5_copy.pdf").exists() and not win.dirty
    win.rotate_page(90)
    assert win.save_pdf(str(p_ui), notify=False)
    assert not win.dirty

    # Undo-Kette zurücksetzen
    win.open_pdf(str(p_ui))
    win.rotate_page(90)
    win.spins["bottom"].setValue(10.0)
    win.apply_crop(True)
    win.insert_blank_page()
    while win.undo_stack:
        win.undo()
    assert len(win.doc) == 3 and not win.dirty

    # Toolbar-Kompaktmodus
    win.resize(980, 720)
    QApplication.processEvents()
    assert win._toolbar_kompakt and win.btn_save.text() == ""
    win.resize(1300, 820)
    QApplication.processEvents()
    assert not win._toolbar_kompakt and win.btn_save.text() != ""

    # Sprach- & Theme-Wechsel + SetupDialog + CopyrightDialog
    for lang in ("de", "en"):
        win.set_language(lang, save=False)
        for dark in (False, True):
            win.set_dark_mode(dark)
            QApplication.processEvents()
            # SetupDialog prüfen (inkl. Update-Checkbox)
            sd = pdf_cropper.SetupDialog(win)
            sd.show(); QApplication.processEvents()
            assert sd.windowTitle() == pdf_cropper.tr(lang, "setup_title")
            assert sd.chk_updates.text() == pdf_cropper.tr(lang, "setup_check_updates")
            sd.close()
            # CopyrightDialog prüfen (inkl. PayPal- & Update-Button)
            cd = pdf_cropper.CopyrightDialog(win)
            cd.show(); QApplication.processEvents()
            btn = cd.findChild(QPushButton, "coffeeBtn")
            assert btn is not None and pdf_cropper.tr(lang, "donate_btn") in btn.text()
            assert btn.toolTip() == pdf_cropper.PAYPAL_URL
            upd = cd.findChild(QPushButton, "checkUpdatesBtn")
            assert upd is not None and upd.text() == pdf_cropper.tr(lang, "check_updates")
            cd.close()

    # GitHub-Update-Logik (Versionsvergleich & sichere URL-Prüfung, ohne echtes Netzwerk)
    assert pdf_cropper.parse_version("v1.2.3") == (1, 2, 3)
    assert pdf_cropper.is_newer_version("v1.0.1", "1.0.0")
    assert pdf_cropper.is_newer_version("1.1", "1.0.0")
    assert not pdf_cropper.is_newer_version("v1.0", "1.0.0")
    assert not pdf_cropper.is_newer_version("v0.9.9", "1.0.0")

    import io, json, urllib.request
    orig_urlopen = urllib.request.urlopen

    class _FakeResp(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *a): pass

    try:
        # Gültiges GitHub-Release
        payload = json.dumps({"tag_name": "v1.2.0", "html_url": f"https://github.com/{pdf_cropper.GITHUB_REPO}/releases/tag/v1.2.0"}).encode()
        urllib.request.urlopen = lambda *_a, **_kw: _FakeResp(payload)
        tag, url = pdf_cropper.fetch_latest_release()
        assert tag == "v1.2.0" and url.endswith("/releases/tag/v1.2.0")

        # Fremde / unsichere Redirect-URL wird auf GITHUB_RELEASES_URL zurückgesetzt
        bad_payload = json.dumps({"tag_name": "v1.2.0", "html_url": "https://evil.example/malware"}).encode()
        urllib.request.urlopen = lambda *_a, **_kw: _FakeResp(bad_payload)
        tag2, url2 = pdf_cropper.fetch_latest_release()
        assert tag2 == "v1.2.0" and url2 == pdf_cropper.GITHUB_RELEASES_URL
    finally:
        urllib.request.urlopen = orig_urlopen

    win.set_language("de", save=False)
    win.set_dark_mode(False)
    win.dirty = False
    win.close()
    return "Speichern, Undo-Kette, DE/EN, Hell/Dunkel, Setup-/Über-Dialog & GitHub-Update-Prüfung getestet"


# ===========================================================================
# BLOCK B (6–9): QUELLCODE STRENG AUF FEHLER PRÜFEN
# ===========================================================================

def stage_06_static_code_audit(notes: list[str]) -> str:
    py_files = [ROOT / "pdf_cropper.py", ROOT / "paket_lizenzen.py", ROOT / "paket_quellen.py"]
    for p in py_files:
        py_compile.compile(str(p), doraise=True)
        src = p.read_text(encoding="utf-8")
        tree = ast.parse(src)

        # Keine bare excepts, kein eval/exec/pickle, keine mutable defaults, keine shell=True
        for node in ast.walk(tree):
            if isinstance(node, ast.ExceptHandler):
                assert node.type is not None, f"{p.name}:{node.lineno} bare except"
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for dflt in node.args.defaults + [x for x in node.args.kw_defaults if x is not None]:
                    assert not isinstance(dflt, (ast.List, ast.Dict, ast.Set)), (
                        f"{p.name}:{node.lineno} mutable default in {node.name}"
                    )
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name) and node.func.id in ("eval", "exec", "__import__"):
                    raise AssertionError(f"{p.name}:{node.lineno} unsicherer Aufruf {node.func.id}()")
                for kw in node.keywords:
                    if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                        raise AssertionError(f"{p.name}:{node.lineno} subprocess mit shell=True")
            if isinstance(node, ast.Dict):
                seen = set()
                for k in node.keys:
                    if isinstance(k, ast.Constant) and isinstance(k.value, str):
                        assert k.value not in seen, f"{p.name}:{node.lineno} doppelter Dict-Key '{k.value}'"
                        seen.add(k.value)

        # Ungenutzte Imports in jeder Python-Datei prüfen
        imported = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    imported[a.asname or a.name.split(".")[0]] = node.lineno
            elif isinstance(node, ast.ImportFrom) and node.module != "__future__":
                for a in node.names:
                    imported[a.asname or a.name] = node.lineno
        used = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
        unused = [(ln, nm) for nm, ln in imported.items() if nm not in used]
        assert not unused, f"{p.name} ungenutzte Imports: {unused}"

    sh_files = sorted(list(ROOT.glob("*.sh")) + list((ROOT / "flatpak").glob("*.sh")))
    for sh in sh_files:
        proc = subprocess.run(["bash", "-n", str(sh)], capture_output=True, text=True)
        assert proc.returncode == 0, f"Shell-Syntaxfehler in {sh.name}: {proc.stderr}"

    return f"{len(py_files)} Python-Dateien (AST, Sicherheit, Imports, Dicts) & {len(sh_files)} Shell-Skripte fehlerfrei"


def stage_07_i18n_and_assets_integrity(notes: list[str]) -> str:
    de_keys = set(pdf_cropper.STRINGS["de"])
    en_keys = set(pdf_cropper.STRINGS["en"])
    assert de_keys == en_keys, f"i18n-Differenz: {de_keys ^ en_keys}"

    ph_re = re.compile(r"\{(\w+)\}")
    for key in sorted(de_keys):
        assert pdf_cropper.STRINGS["de"][key].strip(), f"Leerer DE-Text für '{key}'"
        assert pdf_cropper.STRINGS["en"][key].strip(), f"Leerer EN-Text für '{key}'"
        p_de = set(ph_re.findall(pdf_cropper.STRINGS["de"][key]))
        p_en = set(ph_re.findall(pdf_cropper.STRINGS["en"][key]))
        assert p_de == p_en, f"Platzhalter-Mismatch bei '{key}': {p_de} vs {p_en}"

    tree = ast.parse((ROOT / "pdf_cropper.py").read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            fn = node.func
            arg = None
            if isinstance(fn, ast.Name) and fn.id == "tr" and len(node.args) >= 2:
                arg = node.args[1]
            elif isinstance(fn, ast.Attribute) and fn.attr == "t" and len(node.args) >= 1:
                arg = node.args[0]
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                assert arg.value in de_keys, f"Unbekannter i18n-Key '{arg.value}' (Zeile {node.lineno})"

    required_assets = [
        "LICENSE",
        "assets/cut-logo.png", "assets/icon.png", "assets/icon.ico",
        "assets/icon.svg", "assets/icon-klein.svg",
        *[f"assets/icon-{s}.png" for s in (16, 32, 48, 64, 128, 256, 512)],
        *[f"assets/hicolor/{s}x{s}/apps/pdf-cut.png" for s in (16, 32, 48, 64, 128, 256, 512)],
        "assets/hicolor/scalable/apps/pdf-cut.svg",
    ]
    for rel in required_assets:
        p = ROOT / rel
        assert p.exists() and p.stat().st_size > 0, f"Asset fehlt/leer: {rel}"

    return f"{len(de_keys)} i18n-Schlüssel (DE/EN + Platzhalter) & {len(required_assets)} Assets konsistent"


def stage_08_fuzzing_and_recovery(tmp: Path, notes: list[str]) -> str:
    orig_crit = QMessageBox.critical
    orig_warn = QMessageBox.warning
    orig_info = QMessageBox.information
    orig_quest = QMessageBox.question
    QMessageBox.critical = staticmethod(lambda *a, **kw: QMessageBox.Ok)
    QMessageBox.warning = staticmethod(lambda *a, **kw: QMessageBox.Yes)
    QMessageBox.information = staticmethod(lambda *a, **kw: QMessageBox.Ok)
    QMessageBox.question = staticmethod(lambda *a, **kw: QMessageBox.Discard)
    try:
        win = pdf_cropper.MainWindow()
        # Aktionen ohne geladenes Dokument
        win.select_full_page(); win.zoom(1.2); win.zoom_fit(); win.undo()
        win.rotate_page(90); win.insert_blank_page(); win.remove_selected_pages(False)
        win.move_selected_pages(0); win.page_list.show_hover_bar(0); win.page_list._hover_clicked("delete")

        # Negative MediaBox, winzige 8x8pt Seite, riesige 5000x5000pt CAD-Seite
        p_neg = tmp / "s8_neg.pdf"
        dn = pymupdf.open(); pg = dn.new_page(width=500, height=500)
        pg.set_mediabox(pymupdf.Rect(-200, -100, 300, 400)); dn.save(str(p_neg)); dn.close()
        win.open_pdf(str(p_neg)); win.spins["top"].setValue(20.0); win.apply_crop(False)

        p_tiny = tmp / "s8_tiny.pdf"
        dt = pymupdf.open(); dt.new_page(width=8, height=8); dt.save(str(p_tiny)); dt.close()
        win.dirty = False; win.open_pdf(str(p_tiny)); win.spins["top"].setValue(1.0); win.apply_crop(False)

        p_cad = tmp / "s8_cad.pdf"
        dc = pymupdf.open(); dc.new_page(width=5000, height=5000); dc.save(str(p_cad)); dc.close()
        win.dirty = False; win.open_pdf(str(p_cad))
        assert win.view.page_rect.width() <= pdf_cropper.MAX_RENDER_DIM + 2
        pm_sizes = win.page_list.item(0).icon().availableSizes()
        assert max(max(s.width(), s.height()) for s in pm_sizes) <= 260

        # Kaputte Dateien, 0-Byte, Nicht-PDF, Verzeichnis, Sonderzeichen
        p_good = tmp / "Märchen #1 (Test) [2026].pdf"
        dg = pymupdf.open()
        for _ in range(3):
            dg.new_page(width=400, height=600)
        dg.save(str(p_good)); dg.close()
        win.dirty = False; win.open_pdf(str(p_good))

        (tmp / "zero.pdf").write_bytes(b"")
        (tmp / "corrupt.pdf").write_bytes(b"%PDF-1.7\nBROKEN!!!")
        (tmp / "plain.txt").write_text("Kein PDF", encoding="utf-8")
        for bad in (tmp / "zero.pdf", tmp / "corrupt.pdf", tmp / "plain.txt", tmp):
            win.open_pdf(str(bad))
        assert win.doc is not None and win.current_path == str(p_good)

        # Zustands-Stresstests: _last_applied_crop Reset, remove_page Bounds, Spinbox 9999, MAX_DOC_UNDO, Branching
        win.spins["top"].setValue(20.0); win.apply_crop(False)
        win.rotate_page(90)
        assert win._last_applied_crop is None
        win.remove_page(-1); win.remove_page(999)
        for s in ("top", "bottom", "left", "right"):
            win.spins[s].setValue(9999.0)
        assert win.view.page_rect.contains(win.view.crop_rect)
        win.select_full_page()

        # Undo-Branching nach Speichern
        win.save_pdf(str(tmp / "s8_branch.pdf"), notify=False)
        assert not win.dirty
        win.undo(); assert win.dirty
        win.rotate_page(180); assert win.dirty

        # MAX_DOC_UNDO Pruning
        for _ in range(pdf_cropper.MAX_DOC_UNDO + 3):
            win.insert_blank_page()
        assert sum(1 for e in win.undo_stack if e[0] == "doc") <= pdf_cropper.MAX_DOC_UNDO

        # save_pdf(same=True) Fehler-Recovery
        orig_replace, orig_open = os.replace, pymupdf.open
        os.replace = lambda *_a, **_kw: (_ for _ in ()).throw(OSError("disk full"))
        pymupdf.open = lambda *_a, **_kw: (_ for _ in ()).throw(RuntimeError("reopen failed"))
        try:
            assert not win.save_pdf(str(p_good), notify=False)
            assert win.doc is None and win.page_list.count() == 0 and not win.btn_save.isEnabled()
        finally:
            os.replace, pymupdf.open = orig_replace, orig_open

        win.close()
    finally:
        QMessageBox.critical = orig_crit
        QMessageBox.warning = orig_warn
        QMessageBox.information = orig_info
        QMessageBox.question = orig_quest
    return "Extrem-PDFs (negativ, 8pt, A0/CAD), kaputte Dateien, Spinbox-Overflow, Bounds, Undo-Branching & Recovery geprüft"


def stage_09_resources_encryption_and_invariants(tmp: Path, notes: list[str]) -> str:
    p_src = tmp / "s9_leak.pdf"
    d = pymupdf.open()
    for _ in range(4):
        d.new_page(width=400, height=600)
    d.save(str(p_src)); d.close()

    win = pdf_cropper.MainWindow()
    win.open_pdf(str(p_src))
    fds_before = len(os.listdir("/proc/self/fd"))
    for _ in range(25):
        win.dirty = False
        win.open_pdf(str(p_src))
        win.spins["top"].setValue(10.0)
        win.apply_crop(True)
        win.rotate_page(90)
        win.undo(); win.undo()
    fds_after = len(os.listdir("/proc/self/fd"))
    assert fds_after - fds_before <= 3, f"FD-Leak: {fds_before} -> {fds_after}"

    doc_ref = win.doc
    win.dirty = False
    win.close()
    assert win.doc is None and doc_ref.is_closed
    assert not list(tmp.glob(".pdfcut_*.tmp"))

    # AES-256 Passwort-PDF
    p_enc = tmp / "s9_enc.pdf"
    de = pymupdf.open(); de.new_page(width=300, height=400)
    de.save(str(p_enc), encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="pw99", owner_pw="own99")
    de.close()
    dc = pymupdf.open(str(p_enc))
    assert dc.is_encrypted and dc.needs_pass and not dc.authenticate("wrong") and dc.authenticate("pw99")
    dc.close()

    # Permutations-Invariante new_page_order()
    for n in (1, 2, 5, 7):
        for rows in ([0], [n - 1], [0, n - 1] if n > 1 else [0], [1, 3] if n >= 5 else [0]):
            for target in range(n + 1):
                order = pdf_cropper.new_page_order(n, rows, target)
                assert sorted(order) == list(range(n))

    return f"25 Open/Crop/Undo-Zyklen ohne FD-Leak ({fds_before}->{fds_after}), close(), AES-256 & Permutationen geprüft"


# ===========================================================================
# BLOCK C (10–12): RECHTLICHE PRÜFUNG FÜR UNENTGELTLICHE GITHUB-VERÖFFENTLICHUNG
# ===========================================================================

def stage_10_license_and_oss_compliance(notes: list[str]) -> str:
    # 10a) Vollständige AGPL-3.0 LICENSE-Datei im Projektstamm
    lic_path = ROOT / "LICENSE"
    assert lic_path.exists(), "LICENSE-Datei fehlt im Projektstamm"
    lic_txt = lic_path.read_text(encoding="utf-8")
    assert "GNU AFFERO GENERAL PUBLIC LICENSE" in lic_txt and "Version 3, 19 November 2007" in lic_txt
    assert len(lic_txt) > 30000, "LICENSE-Datei scheint gekürzt zu sein"

    # 10b) Konsistenz der Lizenzangaben in Metadaten & README
    pyproj = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    meta_files = list((ROOT / "flatpak").glob("*.metainfo.xml"))
    assert len(meta_files) == 1, f"Erwartet genau 1 metainfo.xml, gefunden: {meta_files}"
    meta = meta_files[0].read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert 'license = "AGPL-3.0-or-later"' in pyproj
    assert "<project_license>AGPL-3.0-or-later</project_license>" in meta
    assert "AGPL-3.0-or-later" in readme

    # 10c) Lizenzkompatibilität der Abhängigkeiten (PyMuPDF = AGPLv3, PySide6/Qt = LGPLv3 -> kompatibel mit AGPLv3)
    req_txt = (ROOT / "requirements.txt").read_text(encoding="utf-8")
    deps = [line.strip() for line in req_txt.splitlines() if line.strip() and not line.strip().startswith("#")]
    allowed_prefixes = ("PySide6-Essentials", "PyMuPDF")
    for dep in deps:
        if not dep.startswith(allowed_prefixes):
            notes.append(f"WARN: Ungeprüfte Abhängigkeit in requirements.txt: {dep}")

    # 10d) SPDX-License-Identifier & Copyright in allen eigenen Quell- und Skriptdateien
    code_files = [
        ROOT / "pdf_cropper.py", ROOT / "paket_lizenzen.py", ROOT / "paket_quellen.py",
        ROOT / "teststrecke.py", ROOT / "pyproject.toml",
        *sorted(ROOT.glob("*.sh")),
        *sorted((ROOT / "flatpak").glob("*.sh")),
        *sorted((ROOT / "flatpak").glob("*.yml")),
    ]
    missing_spdx = []
    missing_copy = []
    for cf in code_files:
        head = "\n".join(cf.read_text(encoding="utf-8").splitlines()[:10])
        if "SPDX-License-Identifier:" not in head:
            missing_spdx.append(cf.relative_to(ROOT).as_posix())
        if "Copyright" not in head:
            missing_copy.append(cf.relative_to(ROOT).as_posix())
    if missing_spdx:
        notes.append(f"FAIL: Fehlender SPDX-License-Identifier in: {', '.join(missing_spdx)}")
    if missing_copy:
        notes.append(f"WARN: Fehlender Copyright-Hinweis in: {', '.join(missing_copy)}")

    # 10e) Prüfen, ob Qt/PySide6- und PyMuPDF-Lizenzen im Über-Dialog und in lizenzen/ genannt sind
    src = (ROOT / "pdf_cropper.py").read_text(encoding="utf-8")
    assert "PySide6/Qt (LGPLv3)" in src and "PyMuPDF (AGPLv3)" in src
    for lf in ("lizenzen/LGPL-3.0.txt", "lizenzen/GPL-3.0.txt"):
        assert (ROOT / lf).exists(), f"Drittlizenz fehlt: {lf}"

    return f"AGPL-3.0-Volltext, Kompatibilität (LGPLv3+AGPLv3), Metadaten & {len(code_files)} Dateien auf SPDX/Copyright geprüft"


def stage_11_privacy_secrets_and_gitignore(notes: list[str]) -> str:
    # 11a) .gitignore prüfen: werden alle Build-, Cache-, Alt- und Dev-Ordner vor GitHub-Upload ausgeschlossen?
    gi_path = ROOT / ".gitignore"
    assert gi_path.exists(), ".gitignore fehlt"
    gi_lines = {ln.strip() for ln in gi_path.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.strip().startswith("#")}

    must_ignore = [
        ".build/", "paket/", "dist/", "__pycache__/", "alte-symbole/",
        "assets/altes-icon/", "cut.jpg", "symbol-vorschlaege/", ".venv/",
    ]
    missing_gi = [pat for pat in must_ignore if pat not in gi_lines and pat.rstrip("/") not in gi_lines]
    if missing_gi:
        notes.append(f"FAIL: In .gitignore fehlen Ausschlüsse für GitHub-Veröffentlichung: {', '.join(missing_gi)}")

    # 11b) Scan aller zu veröffentlichenden Textdateien auf Secrets, Tokens, lokale Home-Pfade & E-Mail-Adressen
    secret_patterns = [
        ("API-Key/Token", re.compile(r"(?:sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|AIza[0-9A-Za-z\-_]{20,}|BEGIN (?:RSA|OPENSSH|EC) PRIVATE KEY)")),
        ("Hardcodiertes Passwort", re.compile(r"""(?:password|passwd|api_key|secret)\s*=\s*["'][^"']{6,}["']""", re.I)),
    ]
    local_path_re = re.compile(r"/home/[A-Za-z0-9._-]+/|/var/home/[A-Za-z0-9._-]+/")
    email_re = re.compile(r"[A-Za-z0-9._%+-]+(?:@|%40)[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

    skip_dirs = {".git", ".build", "paket", "dist", "__pycache__", "alte-symbole", "altes-icon", "symbol-vorschlaege", ".venv", "ergaenzung"}
    scanned = 0
    found_emails: list[str] = []
    found_local_paths: list[str] = []
    for p in sorted(ROOT.rglob("*")):
        if not p.is_file():
            continue
        if any(part in skip_dirs for part in p.relative_to(ROOT).parts):
            continue
        if p.name in ("LICENSE", "GPL-2.0.txt", "GPL-3.0.txt", "LGPL-3.0.txt", "teststrecke.py"):
            continue
        if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".ico", ".svg", ".pyc", ".gz", ".flatpak"):
            continue
        txt = p.read_text(encoding="utf-8", errors="replace")
        scanned += 1
        rel = p.relative_to(ROOT).as_posix()
        for label, pat in secret_patterns:
            if pat.search(txt):
                notes.append(f"FAIL: Möglicher {label} in {rel} gefunden!")
        if local_path_re.search(txt):
            found_local_paths.append(rel)
        for m in email_re.findall(txt):
            found_emails.append(f"{rel}: {m}")

    if found_local_paths:
        notes.append(f"FAIL: Lokale Benutzerpfade im Quellcode gefunden: {', '.join(found_local_paths)}")
    if found_emails:
        notes.append(
            "WARN: Öffentliche E-Mail-Adresse im Quellcode (auf GitHub weltweit für Scraper sichtbar): "
            + ", ".join(sorted(set(found_emails)))
        )

    return f".gitignore + {scanned} Veröffentlichungs-Dateien auf Secrets, Benutzerpfade & personenbezogene Daten geprüft"


def stage_12_ip_trademark_donation_and_liability(notes: list[str]) -> str:
    src = (ROOT / "pdf_cropper.py").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    quellen = (ROOT / "lizenzen/QUELLEN.md").read_text(encoding="utf-8")

    # 12a) Gewährleistungsausschluss (AGPL § 15) sichtbar im Programm (DE + EN)
    assert "Ohne jede Gewährleistung" in src and "Provided without any warranty" in src, (
        "Gewährleistungsausschluss im Über-Dialog fehlt"
    )

    # 12b) Spenden-/Trinkgeld-Wortwahl prüfen (bei Privatperson sollte UI nicht „Spende“ versprechen)
    de_ui = " ".join(pdf_cropper.STRINGS["de"].values()).lower()
    if "spende" in de_ui:
        notes.append("WARN: UI-Text (DE) enthält das Wort 'Spende' – bei Privatpersonen rechtlich riskant (besser: Kaffee ausgeben / freiwillige Unterstützung).")

    # PayPal-Link-Prüfung (/donate/ vs paypal.me + Währung CHF vs EUR)
    if "/donate/" in pdf_cropper.PAYPAL_URL:
        notes.append(
            "WARN: PAYPAL_URL nutzt den Endpunkt '/donate/' (PayPal zeigt dort oft 'Spenden' an) und fixiert currency_code=EUR "
            "(obwohl der Text auch CHF nennt). Für Privatpersonen ist ein persönlicher 'https://paypal.me/DEINNAME'-Link rechtlich klarer und lässt die Währung frei."
        )

    # 12c) Fremd-Marken & Logos: keine geschützten fremden Bilddateien (z. B. Adobe/PayPal-Logos)
    bad_brand_files = [p.name for p in (ROOT / "assets").rglob("*") if p.is_file() and any(b in p.name.lower() for b in ("adobe", "paypal", "acrobat"))]
    if bad_brand_files:
        notes.append(f"FAIL: Mögliche geschützte Fremdmarken-Assets: {', '.join(bad_brand_files)}")

    # 12d) Veralteter Screenshot menü.png in README.md prüfen
    menu_png = ROOT / "menü.png"
    if menu_png.exists() and "men%C3%BC.png" in readme:
        notes.append(
            "WARN: README.md bindet 'menü.png' ein (vermutlich noch mit dem alten blauen Icon; Umlaut im Dateinamen "
            "und ggf. sichtbare Dateinamen/Daten im Screenshot vor GitHub-Upload prüfen)."
        )

    # 12e) KI-Icon-Dokumentation & Fremdquellen-Angabe in lizenzen/QUELLEN.md
    assert "KI-Unterstützung" in quellen and "Fremde Bilder oder Icon-Sets sind darin nicht verwendet" in quellen

    # 12f) Flatpak App-ID / Domain-Hinweis (org.pdfcut.PdfCut)
    meta_files = list((ROOT / "flatpak").glob("*.metainfo.xml"))
    meta = meta_files[0].read_text(encoding="utf-8")
    if "org.pdfcut.PdfCut" in meta:
        notes.append(
            "WARN: Flatpak App-ID 'org.pdfcut.PdfCut' nutzt die Domain 'pdfcut.org' – für Flathub/GitHub sollte die "
            "App-ID einer eigenen Domain oder deinem GitHub-Konto entsprechen (z. B. 'io.github.<BENUTZER>.PdfCut')."
        )

    return "AGPL-Haftungsausschluss, Spenden-/PayPal-Recht, Marken-/Bildrechte, README-Screenshot & Flatpak-App-ID geprüft"


def main() -> int:
    app = QApplication(sys.argv)
    tmp = Path(tempfile.mkdtemp(prefix="pdfcut_12test_"))
    runner = TestRunner()
    try:
        # Block A: Funktionen (1–5)
        runner.run_stage(1, "Funktion", "PDF-Öffnen, Anzeige, Seitenwechsel & Zoom", lambda n: stage_01_open_view_zoom(tmp, n))
        runner.run_stage(2, "Funktion", "Zuschnitt-Workflows (Einzel, Auf alle Seiten, Spinbox)", lambda n: stage_02_crop_workflows(tmp, n))
        runner.run_stage(3, "Funktion", "Dauerhafte Schwärzung (16 Rotations-×-Kanten-Fälle + MediaBox)", lambda n: stage_03_redaction_all_rotations(tmp, n))
        runner.run_stage(4, "Funktion", "Seitenverwaltung & Mehrfachauswahl (Drehen, Zuschnitt, Import)", lambda n: stage_04_pages_and_multiselection(tmp, n))
        runner.run_stage(5, "Funktion", "Speichern, Undo-Kette, Sprachen, Themes & Dialoge", lambda n: stage_05_save_undo_ui_dialogs(tmp, n))

        # Block B: Code-Fehler (6–9)
        runner.run_stage(6, "Code-Check", "Statische AST-Analyse, Sicherheit, Imports & Shell-Syntax", stage_06_static_code_audit)
        runner.run_stage(7, "Code-Check", "i18n-Parität, Platzhalter & Asset-/Icon-Integrität", stage_07_i18n_and_assets_integrity)
        runner.run_stage(8, "Code-Check", "Grenzfall-, Fuzzing- & Fehler-Recovery-Stresstest", lambda n: stage_08_fuzzing_and_recovery(tmp, n))
        runner.run_stage(9, "Code-Check", "File-Descriptor-Leaks, Tempfiles, AES-256 & Permutationen", lambda n: stage_09_resources_encryption_and_invariants(tmp, n))

        # Block C: Rechtliches für GitHub (10–12)
        runner.run_stage(10, "Recht/GitHub", "Open-Source-Lizenz-Compliance (AGPLv3/LGPLv3/SPDX)", stage_10_license_and_oss_compliance)
        runner.run_stage(11, "Recht/GitHub", "Datenschutz, Secrets, Benutzerpfade & .gitignore-Hygiene", stage_11_privacy_secrets_and_gitignore)
        runner.run_stage(12, "Recht/GitHub", "Urheber-, Marken-, Spenden- & Haftungsrecht", stage_12_ip_trademark_donation_and_liability)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        app.quit()

    n_pass = sum(1 for r in runner.results if r[3] == "PASS")
    n_warn = sum(1 for r in runner.results if r[3] == "WARN")
    n_fail = sum(1 for r in runner.results if r[3] == "FAIL")
    print(f"\n{'=' * 76}")
    print(f"GESAMTERGEBNIS: {n_pass} PASS | {n_warn} WARN | {n_fail} FAIL  (von 12 Teststrecken)")
    print(f"{'=' * 76}")
    for num, block, title, status, _detail, _notes in runner.results:
        print(f"  [{status:4s}] {num:02d}. ({block:12s}) {title}")
    return 0 if n_fail == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
