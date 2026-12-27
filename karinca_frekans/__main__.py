"""
Karınca-Frekans paketini `python -m karinca_frekans` komutuyla çalıştırma giriş noktası.

Destek ve Kaynak Beyanı (TÜBİTAK Şeffaflık Bildirimi):
    Bu modül, yapay zeka asistanı (Google Antigravity / Gemini) desteğiyle geliştirilmiştir.
"""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
