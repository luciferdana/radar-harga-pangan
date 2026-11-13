"""Klien kecil untuk data PIHPS Nasional (Bank Indonesia).

Endpoint di bawah ini adalah endpoint yang dipakai halaman
https://www.bi.go.id/hargapangan sendiri, bukan API resmi yang didokumentasikan.
Karena itu klien ini sengaja "sopan": ada jeda antar-permintaan, retry dengan
backoff, dan User-Agent yang jelas.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

import requests

BASE_URL = "https://www.bi.go.id/hargapangan/WebSite/TabelHarga/"
USER_AGENT = "radar-harga-pangan/0.1 (proyek portofolio data engineering)"

# price_type_id=1 -> pasar tradisional; tipe_laporan=1 -> laporan harian
PASAR_TRADISIONAL = 1
LAPORAN_HARIAN = 1


@dataclass
class PihpsClient:
    delay_s: float = 2.0  # jeda minimum antar-permintaan
    timeout_s: float = 120.0
    max_retries: int = 4

    def __post_init__(self) -> None:
        self._session = requests.Session()
        self._session.headers["User-Agent"] = USER_AGENT
        self._last_call = 0.0

    def _get(self, path: str, params: dict | None = None) -> list[dict]:
        for attempt in range(self.max_retries):
            wait = self.delay_s - (time.monotonic() - self._last_call)
            if wait > 0:
                time.sleep(wait)
            self._last_call = time.monotonic()
            try:
                resp = self._session.get(BASE_URL + path, params=params, timeout=self.timeout_s)
                resp.raise_for_status()
                return resp.json()["data"]
            except (requests.RequestException, ValueError, KeyError):
                if attempt == self.max_retries - 1:
                    raise
                time.sleep(2 ** attempt * 5)  # 5, 10, 20 detik
        raise RuntimeError("tidak terjangkau")

    def provinces(self) -> list[dict]:
        """[{"id": 13, "name": "DKI Jakarta"}, ...]"""
        return self._get("GetRefProvince")

    def commodities(self) -> list[dict]:
        """Kategori (id "cat_n") dan komoditas (id "com_n", cat_id menunjuk kategorinya)."""
        return self._get("GetRefCommodityAndCategory")

    def daily_prices(self, province_id: int, start: str, end: str) -> list[dict]:
        """Tabel harga harian satu provinsi, format lebar (satu kolom per tanggal dd/mm/yyyy).

        start/end berformat YYYY-MM-DD. Satu bulan satu provinsi sekitar 2 detik.
        """
        params = {
            "price_type_id": PASAR_TRADISIONAL,
            "comcat_id": "",
            "province_id": province_id,
            "regency_id": "",
            "market_id": "",
            "tipe_laporan": LAPORAN_HARIAN,
            "start_date": start,
            "end_date": end,
        }
        return self._get("GetGridDataDaerah", params)
