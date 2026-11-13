"""Tahap transform: ubah file mentah (format lebar) jadi tabel panjang yang rapi.

Masalah di data mentah yang ditangani di sini:
  - satu kolom per tanggal ("03/11/2026") -> satu baris per (tanggal, provinsi, komoditas)
  - harga berupa teks bertanda koma ribuan ("16,500") -> integer rupiah
  - sel kosong / "-" -> NULL (bukan 0)
  - baris kategori (level 1, rata-rata) bercampur dengan komoditas (level 2)
  - nama komoditas kadang berakhiran spasi ("Cabai Merah Keriting ")

Hasil: data/staging/harga_harian.parquet

    python -m radar.transform
"""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime
from pathlib import Path

import pandas as pd

RAW_DIR = Path("data/raw/pihps")
OUT = Path("data/staging/harga_harian.parquet")
DATE_KEY = re.compile(r"^\d{2}/\d{2}/\d{4}$")
log = logging.getLogger("radar.transform")

COLUMNS = ["tanggal", "province_id", "provinsi", "kategori", "komoditas", "is_kategori", "harga"]


def parse_price(value) -> int | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return int(value)
    digits = str(value).replace(",", "").replace(".", "").strip()
    return int(digits) if digits.isdigit() else None


def rows_from_payload(payload: dict) -> list[dict]:
    out: list[dict] = []
    kategori = None
    for row in payload["data"]:
        name = " ".join(str(row["name"]).split())  # buang spasi ganda/akhir
        is_cat = row.get("level") == 1
        if is_cat:
            kategori = name
        for key, val in row.items():
            if not DATE_KEY.match(key):
                continue
            out.append(
                {
                    "tanggal": datetime.strptime(key, "%d/%m/%Y").date(),
                    "province_id": payload["province_id"],
                    "provinsi": payload["province_name"],
                    "kategori": kategori,
                    "komoditas": name,
                    "is_kategori": is_cat,
                    "harga": parse_price(val),
                }
            )
    return out


def build(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    records: list[dict] = []
    files = sorted(raw_dir.glob("prov=*/*.json"))
    for f in files:
        records.extend(rows_from_payload(json.loads(f.read_text("utf-8"))))
    df = pd.DataFrame.from_records(records, columns=COLUMNS)
    df["harga"] = df["harga"].astype("Int64")
    df["tanggal"] = pd.to_datetime(df["tanggal"])
    # Bulan berjalan bisa diambil ulang; pastikan satu baris per kunci.
    df = df.drop_duplicates(["tanggal", "province_id", "komoditas"], keep="last")
    log.info("%d file -> %d baris", len(files), len(df))
    return df.sort_values(["tanggal", "province_id", "kategori", "komoditas"]).reset_index(drop=True)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    df = build()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(OUT, index=False)
    log.info("ditulis ke %s", OUT)


if __name__ == "__main__":
    main()
