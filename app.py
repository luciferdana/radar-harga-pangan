"""Titik masuk FastAPI untuk Vercel dan uvicorn (`uvicorn app:app --reload`).

Kode aplikasinya ada di src/radar/api/app.py; file ini hanya menambahkan src/ ke path impor.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from radar.api.app import app  # noqa: E402,F401
