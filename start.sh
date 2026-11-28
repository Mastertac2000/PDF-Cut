#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 R. Bruns
# PDF-Zuschneider starten
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

if [ -x ".venv/bin/python3" ]; then
    exec .venv/bin/python3 pdf_cropper.py "$@"
elif [ -x ".build/venv/bin/python3" ]; then
    exec .build/venv/bin/python3 pdf_cropper.py "$@"
else
    exec python3 pdf_cropper.py "$@"
fi
