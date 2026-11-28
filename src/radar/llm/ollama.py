"""Klien kecil untuk Ollama (model bahasa yang berjalan lokal).

Hanya memakai satu endpoint: POST /api/chat. Suhu 0 supaya jawaban sama untuk pertanyaan yang sama,
yang penting untuk evaluasi: kalau jawaban berubah-ubah, skor evaluasi tidak bisa dibandingkan.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass

import requests

HOST = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
MODEL_SQL = os.environ.get("RADAR_MODEL_SQL", "qwen2.5-coder:3b")
MODEL_TEKS = os.environ.get("RADAR_MODEL_TEKS", "qwen2.5:3b")
# Jumlah lapisan model yang ditaruh di GPU. Kosong = biarkan Ollama memutuskan. Isi angka kecil
# (mis. 20) jika VRAM sempit dan Ollama gagal dengan "CUDA out of memory"; sisanya jalan di CPU.
NUM_GPU = os.environ.get("RADAR_NUM_GPU")


class OllamaError(RuntimeError):
    pass


@dataclass
class Jawaban:
    teks: str
    detik: float
    token_masuk: int | None
    token_keluar: int | None


def chat(messages: list[dict], model: str, timeout: float = 300) -> Jawaban:
    """Kirim percakapan ke Ollama dan kembalikan teks jawaban beserta waktu dan jumlah token."""
    mulai = time.perf_counter()
    options: dict = {"temperature": 0}
    if NUM_GPU:
        options["num_gpu"] = int(NUM_GPU)
    try:
        r = requests.post(
            f"{HOST}/api/chat",
            json={"model": model, "messages": messages, "stream": False, "options": options},
            timeout=timeout,
        )
    except requests.ConnectionError as e:
        raise OllamaError(f"Ollama tidak berjalan di {HOST}. Jalankan aplikasi Ollama dulu.") from e
    if r.status_code == 404:
        raise OllamaError(f"Model '{model}' belum diunduh. Jalankan: ollama pull {model}")
    r.raise_for_status()
    data = r.json()
    return Jawaban(
        teks=data["message"]["content"],
        detik=round(time.perf_counter() - mulai, 1),
        token_masuk=data.get("prompt_eval_count"),
        token_keluar=data.get("eval_count"),
    )
