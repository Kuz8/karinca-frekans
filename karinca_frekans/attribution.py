"""
TÜBİTAK Projesi: Karınca Kolonileri Mühendisliği ve Ses Frekansı Tabanlı
Kriptografik QR Kod Sistemi — Destek ve Kaynak Beyanı Modülü.

Destek ve Kaynak Beyanı (TÜBİTAK Şeffaflık Bildirimi):
    Bu yazılım projesi ve bu modül, yapay zeka asistanı (Google Antigravity / Gemini)
    desteğiyle geliştirilmiştir. Proje mimarisi, matematiksel modelin doğrulanması,
    testlerin çalıştırılması ve akademik değerlendirme proje ekibi tarafından
    yürütülmüştür.
"""

from __future__ import annotations

AI_ATTRIBUTION_TR = (
    "Bu yazılım, yapay zeka asistanı (Google Antigravity / Gemini) desteğinden "
    "yararlanılarak geliştirilmiştir. Kullanılan açık kaynak Python kütüphaneleri: "
    "NumPy, SciPy, SoundFile, SoundDevice, Cryptography (AES-256-GCM / PBKDF2), "
    "qrcode, Pillow, Matplotlib, OpenCV, FastAPI ve Uvicorn."
)

PROJECT_METADATA = {
    "title": "Karınca Kolonileri Mühendisliği ve Ses Frekansı Tabanlı Kriptografik QR Sistemi",
    "field": "MATEMATİK — Algoritma Tasarımı ve Uygulamaları",
    "version": "1.0.0",
    "ai_support_notice": AI_ATTRIBUTION_TR,
    "libraries": [
        {"name": "NumPy", "purpose": "Matris ve sayısal sinyal işleme hesaplamaları"},
        {"name": "SciPy", "purpose": "FFT ve sinyal analizi"},
        {"name": "SoundDevice & SoundFile", "purpose": "Mikrofon ses kaydı ve WAV dosya okuma/yazma"},
        {"name": "Cryptography", "purpose": "AES-256-GCM ve PBKDF2-HMAC-SHA256 kriptografik mühürleme"},
        {"name": "qrcode & Pillow", "purpose": "QR kod üretimi (PNG/SVG)"},
        {"name": "OpenCV (headless)", "purpose": "Görsel dosyalardan QR kod okuma/çözme"},
        {"name": "Matplotlib", "purpose": "6x8 karınca yolu ve güvenlik analizi grafikleri"},
        {"name": "FastAPI & Uvicorn", "purpose": "Yerel Python web arayüzü ve REST API sunucusu"},
    ],
}
