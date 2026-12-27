"""
Karınca-Frekans TÜBİTAK Projesi — Tek Tıkla Başlatıcı.

Kullanım:
    .venv\\Scripts\\python.exe run.py

Yerel Python (FastAPI) sunucusunu başlatır ve etkileşimli arayüzü varsayılan
tarayıcıda otomatik olarak açar.

Destek ve Kaynak Beyanı (TÜBİTAK Şeffaflık Bildirimi):
    Bu başlatıcı betik, yapay zeka asistanı (Google Antigravity / Gemini)
    desteğiyle geliştirilmiştir.
"""

from __future__ import annotations

import sys
import threading
import time
import webbrowser

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from karinca_frekans.attribution import AI_ATTRIBUTION_TR
from karinca_frekans.server import run_server

HOST = "127.0.0.1"
PORT = 8000


def _open_browser_soon() -> None:
    time.sleep(1.2)
    webbrowser.open(f"http://{HOST}:{PORT}/")


if __name__ == "__main__":
    print("=" * 72)
    print("KARINCA-FREKANS | TÜBİTAK Kriptoloji & Ses Frekansı QR Sistemi")
    print("=" * 72)
    print(AI_ATTRIBUTION_TR)
    print(f"\nArayüz adresi: http://{HOST}:{PORT}/")
    print("Durdurmak için CTRL+C tuşlarına basınız.\n")
    threading.Thread(target=_open_browser_soon, daemon=True).start()
    run_server(host=HOST, port=PORT)
