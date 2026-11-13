"""Tahap extract: ambil data mentah PIHPS dan simpan apa adanya (raw layer).

Satu file per provinsi per bulan:
    data/raw/pihps/prov=13/2026-11.json

Idempotent: bulan yang sudah lengkap dilewati, kecuali --force.
Bulan berjalan selalu diambil ulang karena datanya masih bertambah.

Contoh:
    python -m radar.extract --start 2026-01 --end 2026-11
    python -m radar.extract --start 2026-10 --end 2026-11 --provinces 13 12
"""

from __future__ import annotations

import argparse
import calendar
import json
import logging
from datetime import date, datetime, timezone
from pathlib import Path

from radar.pihps import PihpsClient

RAW_DIR = Path("data/raw/pihps")
log = logging.getLogger("radar.extract")


def iter_months(start: str, end: str):
    """'2026-01', '2026-03' -> (2026,1), (2026,2), (2026,3)"""
    y, m = map(int, start.split("-"))
    ey, em = map(int, end.split("-"))
    while (y, m) <= (ey, em):
        yield y, m
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def month_bounds(y: int, m: int, today: date) -> tuple[str, str]:
    last = date(y, m, calendar.monthrange(y, m)[1])
    end = min(last, today)
    return date(y, m, 1).isoformat(), end.isoformat()


def write_atomic(path: Path, text: str) -> None:
    """Tulis ke file sementara lalu rename. Kalau proses mati di tengah jalan,
    tidak ada file setengah jadi yang nanti dikira lengkap dan dilewati."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, "utf-8")
    tmp.replace(path)


def run(start: str, end: str, provinces: list[int] | None, force: bool, today: date | None = None) -> int:
    today = today or date.today()
    client = PihpsClient()

    ref_dir = RAW_DIR / "_ref"
    all_prov = client.provinces()
    write_atomic(ref_dir / "provinces.json", json.dumps(all_prov, ensure_ascii=False, indent=1))
    write_atomic(ref_dir / "commodities.json", json.dumps(client.commodities(), ensure_ascii=False, indent=1))

    targets = [p for p in all_prov if provinces is None or p["id"] in provinces]
    written = 0
    for y, m in iter_months(start, end):
        if date(y, m, 1) > today:
            break
        is_current = (y, m) == (today.year, today.month)
        for prov in targets:
            out = RAW_DIR / f"prov={prov['id']}" / f"{y:04d}-{m:02d}.json"
            if out.exists() and not force and not is_current:
                continue
            s, e = month_bounds(y, m, today)
            rows = client.daily_prices(prov["id"], s, e)
            payload = {
                "source": "PIHPS Nasional - Bank Indonesia (pasar tradisional, harian)",
                "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "province_id": prov["id"],
                "province_name": prov["name"],
                "start_date": s,
                "end_date": e,
                "data": rows,
            }
            write_atomic(out, json.dumps(payload, ensure_ascii=False))
            written += 1
            log.info("%s %s-%02d: %d baris", prov["name"], y, m, len(rows))
    return written


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--start", required=True, help="bulan awal, YYYY-MM")
    ap.add_argument("--end", required=True, help="bulan akhir, YYYY-MM")
    ap.add_argument("--provinces", type=int, nargs="*", help="id provinsi (default: semua)")
    ap.add_argument("--force", action="store_true", help="ambil ulang walau file sudah ada")
    a = ap.parse_args()
    n = run(a.start, a.end, a.provinces, a.force)
    log.info("selesai, %d file ditulis", n)


if __name__ == "__main__":
    main()
