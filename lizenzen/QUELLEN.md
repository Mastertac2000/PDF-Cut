# Quellen der mitgelieferten Bibliotheken

PDF-CUT selbst liegt vollständig in diesem Ordner. Das Paket wird mit `./paket_bauen.sh` gebaut.

Der Ordner `Quellarchive` im Paket enthält die Quellen von PyMuPDF 1.28.2, MuPDF 1.28.2, PySide6 und Qt 6.12.0 sowie
ICU 73.2 und aller Systembibliotheken mit GPL oder LGPL in der Lizenzangabe. `Quellarchive/QUELLEN.txt` nennt die genaue
Adresse jedes Archivs, auch der nicht beigelegten, `SHA256SUMS` ihre Prüfsummen.

Die Systembibliotheken stammen aus Fedora 45 (Bazzite). Ihre Pakete und Lizenzangaben stehen in
`Drittlizenzen/UEBERSICHT.txt`. Die dynamischen LGPL-Bibliotheken (insbesondere Qt, PySide6 und
Shiboken) liegen als eigenständige `.so`-Dateien im Unterordner `_internal/` des Pakets und können
gemäß LGPLv3 § 4(d) durch eigene kompatible Versionen ersetzt werden. Ungenutzte Qt-Plugins
(`libqgtk3.so` sowie `qtimageformats`-Plugins) werden beim Paketbau ausgeschlossen.

## Programm-Icon

Das Programmsymbol (`assets/icon*.png`, `assets/icon.ico`, `assets/cut-logo.png` sowie die
SVG-Wrapper `assets/icon.svg` und `assets/icon-klein.svg`) wurde neu mit KI-Unterstützung für
PDF-CUT erstellt und freigestellt. Fremde Bilder oder Icon-Sets sind darin nicht verwendet.
Die AGPL und der Copyright-Vermerk beziehen sich auf den Programmcode.

Die früheren Symbole liegen im Entwicklerordner unter `assets/altes-icon/` und werden nicht
mit dem Paket ausgeliefert.
