"""Backend dashboard Radar Harga Pangan (FastAPI).

Membaca gudang data DuckDB secara read-only dan mengembalikan JSON untuk frontend Svelte.

    uvicorn app:app --reload        # dari akar proyek; dokumentasi API di http://localhost:8000/docs

Di Vercel aplikasi ini berjalan sebagai satu Vercel Function (lihat app.py di akar proyek) dan frontend
disajikan dari CDN. Data hanya berubah saat deploy ulang, jadi respons boleh di-cache CDN.
"""

from __future__ import annotations

import os
import threading
from functools import cache
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from radar import kueri

app = FastAPI(
    title="Radar Harga Pangan API",
    description="Harga pangan harian pasar tradisional 34 provinsi (PIHPS Bank Indonesia), dari gudang data DuckDB.",
    version="1.0.0",
)
app.add_middleware(GZipMiddleware, minimum_size=1024)

_kunci = threading.Lock()


@cache
def _con():
    return kueri.koneksi()


def con():
    # Satu koneksi read-only per proses; tiap permintaan memakai cursor sendiri supaya aman antar-thread.
    with _kunci:
        return _con().cursor()


def _cache(response: Response) -> None:
    response.headers["Cache-Control"] = "public, max-age=300, s-maxage=3600"


# ---------- model respons ----------
class Meta(BaseModel):
    tanggal_awal: str
    tanggal_akhir: str
    jumlah_provinsi: int
    jumlah_komoditas: int
    jumlah_baris: int


class Komoditas(BaseModel):
    komoditas: str
    kategori: str
    satuan: str
    tanggal: str
    harga: int
    n_lapor: int
    harga_termurah: int
    provinsi_termurah: str
    harga_termahal: int
    provinsi_termahal: str
    rasio: float
    ubah_7: float | None
    ubah_30: float | None
    ubah_365: float | None
    spark: list[int]


class TitikTren(BaseModel):
    minggu: str
    rata2: float
    termurah: float
    termahal: float


class HargaProvinsi(BaseModel):
    provinsi: str
    wilayah: str
    tanggal: str
    harga: int
    ubah_30: float | None


class Lonjakan(BaseModel):
    tanggal: str
    provinsi: str
    wilayah: str
    komoditas: str
    harga: int
    median_28h: int
    naik_pct: float


class IdulFitri(BaseModel):
    tahun: int
    kategori: str
    naik_pct: float


def _komoditas_sah(nama: str) -> str:
    if nama not in _daftar():
        raise HTTPException(status_code=404, detail=f"Komoditas '{nama}' tidak ada di data.")
    return nama


@cache
def _daftar() -> frozenset[str]:
    return frozenset(kueri.daftar_komoditas(con()))


# ---------- endpoint ----------
@app.get("/api/meta", response_model=Meta)
def get_meta(response: Response):
    _cache(response)
    return kueri.meta(con())


@app.get("/api/komoditas", response_model=list[Komoditas], summary="Harga terakhir semua komoditas dan perubahannya")
def get_komoditas(response: Response):
    _cache(response)
    return kueri.papan(con())


@app.get("/api/komoditas/{nama}/tren", response_model=list[TitikTren], summary="Seri mingguan harga nasional")
def get_tren(nama: str, response: Response, tahun: Annotated[int, Query(ge=0, le=10, description="0 = semua data")] = 0):
    _cache(response)
    return kueri.tren(con(), _komoditas_sah(nama), tahun)


@app.get("/api/komoditas/{nama}/provinsi", response_model=list[HargaProvinsi], summary="Harga terakhir per provinsi")
def get_provinsi(nama: str, response: Response):
    _cache(response)
    return kueri.provinsi(con(), _komoditas_sah(nama))


@app.get("/api/lonjakan", response_model=list[Lonjakan], summary="Lonjakan harga (>= 25% di atas median 28 hari)")
def get_lonjakan(
    response: Response,
    hari: Annotated[int, Query(ge=1, le=365)] = 30,
    komoditas: str | None = None,
):
    _cache(response)
    return kueri.lonjakan(con(), hari, _komoditas_sah(komoditas) if komoditas else None)


@app.get("/api/idul-fitri", response_model=list[IdulFitri], summary="Perubahan harga menjelang Idul Fitri per kategori per tahun")
def get_idul_fitri(response: Response):
    _cache(response)
    return kueri.idul_fitri(con())


@app.get("/api/sehat", include_in_schema=False)
def sehat():
    return {"ok": True, "db": kueri.DB_PATH.name}


# Saat dijalankan lokal, FastAPI juga menyajikan hasil build frontend. Di Vercel folder public/ disajikan CDN.
_PUBLIC = Path(__file__).resolve().parents[3] / "public"
if _PUBLIC.is_dir() and not os.environ.get("VERCEL"):
    app.mount("/", StaticFiles(directory=_PUBLIC, html=True), name="frontend")
