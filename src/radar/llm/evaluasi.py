"""Evaluasi tanya-data: seberapa sering model menghasilkan jawaban yang benar?

Penilaian berdasarkan HASIL query (execution accuracy), bukan kemiripan teks SQL: dua query yang
ditulis berbeda dianggap benar jika hasilnya sama. Aturan cocok:
  - jumlah baris sama;
  - setiap baris acuan punya pasangan di hasil model yang memuat semua nilainya
    (kolom tambahan di hasil model boleh, misalnya model ikut menampilkan nama komoditas);
  - angka dianggap sama jika selisihnya <= 0,5% (pembulatan berbeda tidak dihukum);
  - untuk pertanyaan "top N" (urut: true), urutan baris juga harus sama.

Kegagalan dipisah dua: "error" (query ditolak atau gagal jalan, pengguna melihat ada masalah) dan
"salah diam" (query jalan tapi hasilnya salah). Salah diam lebih berbahaya karena terlihat meyakinkan.

    python -m radar.llm.evaluasi                                  # set pengembangan, model default
    python -m radar.llm.evaluasi --set eval/tanya_data_uji.yml    # set uji (held-out)
    python -m radar.llm.evaluasi --model qwen2.5:3b --label v2    # model lain, nama file hasil diberi label
"""

from __future__ import annotations

import argparse
import json
import math
from datetime import date, datetime
from pathlib import Path

import pandas as pd
import yaml

from radar.llm import ollama
from radar.llm.db import deskripsi_skema, jalankan, koneksi, nilai_entitas
from radar.llm.tanya import tanya

SET_EVAL = Path("eval/tanya_data.yml")
HASIL_DIR = Path("eval/hasil")


def _sama(a, b) -> bool:
    if isinstance(a, (date, datetime, pd.Timestamp)) or isinstance(b, (date, datetime, pd.Timestamp)):
        return str(a)[:10] == str(b)[:10]
    try:
        x, y = float(a), float(b)
    except (TypeError, ValueError):
        return str(a).strip().lower() == str(b).strip().lower()
    if math.isnan(x) or math.isnan(y):
        return math.isnan(x) and math.isnan(y)
    return abs(x - y) <= max(0.005 * abs(y), 0.01)


def _baris_cocok(acuan: tuple, hasil: tuple) -> bool:
    sisa = list(hasil)
    for nilai in acuan:
        idx = next((i for i, v in enumerate(sisa) if _sama(v, nilai)), None)
        if idx is None:
            return False
        sisa.pop(idx)
    return True


def cocok(hasil: pd.DataFrame | None, acuan: pd.DataFrame, urut: bool = False) -> bool:
    if hasil is None or len(hasil) != len(acuan):
        return False
    a = list(acuan.itertuples(index=False, name=None))
    h = list(hasil.itertuples(index=False, name=None))
    if urut:
        return all(_baris_cocok(x, y) for x, y in zip(a, h))
    sisa = h.copy()
    for baris in a:
        idx = next((i for i, y in enumerate(sisa) if _baris_cocok(baris, y)), None)
        if idx is None:
            return False
        sisa.pop(idx)
    return True


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=ollama.MODEL_SQL)
    ap.add_argument("--set", type=Path, default=SET_EVAL, help="file YAML berisi pertanyaan + SQL acuan")
    ap.add_argument("--label", default="", help="penanda versi prompt di nama file hasil, mis. v2")
    args = ap.parse_args()

    kasus = yaml.safe_load(args.set.read_text(encoding="utf-8"))
    hasil_semua = []
    with koneksi() as con:
        skema = deskripsi_skema(con)
        entitas = nilai_entitas(con)
        for k in kasus:
            acuan = jalankan(con, k["sql"])
            h = tanya(k["pertanyaan"], con, llm=lambda m: ollama.chat(m, model=args.model), skema=skema, entitas=entitas)
            benar = h.error is None and cocok(h.data, acuan, k.get("urut", False))
            status = "benar" if benar else ("error" if h.error else "salah diam")
            hasil_semua.append(
                {"id": k["id"], "status": status, "benar": benar, "percobaan": h.percobaan, "detik": h.detik,
                 "sql": h.sql, "error": h.error, "error_sebelumnya": h.errors, "riwayat_sql": h.riwayat}
            )
            print(f"{status.upper():<11} {k['id']:<34} {h.percobaan} percobaan  {h.detik:>5} dtk")

    n = len(kasus)
    hitung = lambda st: sum(r["status"] == st for r in hasil_semua)
    n_benar = hitung("benar")
    n_perbaikan = sum(r["benar"] and r["percobaan"] > 1 for r in hasil_semua)
    total_detik = sum(r["detik"] for r in hasil_semua)
    print(
        f"\nAkurasi {args.model} di {args.set.name}: {n_benar}/{n} ({100 * n_benar / n:.0f}%)"
        f" | error: {hitung('error')} | salah diam: {hitung('salah diam')}"
        f" | benar setelah perbaikan: {n_perbaikan} | rata-rata {total_detik / n:.1f} detik/pertanyaan"
    )

    HASIL_DIR.mkdir(parents=True, exist_ok=True)
    nama = f"{args.set.stem}__{args.model.replace(':', '_').replace('/', '_')}" + (f"__{args.label}" if args.label else "")
    out = HASIL_DIR / f"{nama}.json"
    out.write_text(
        json.dumps(
            {"model": args.model, "set": args.set.name, "label": args.label, "tanggal": date.today().isoformat(),
             "benar": n_benar, "total": n, "kasus": hasil_semua},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Detail: {out}")


if __name__ == "__main__":
    main()
