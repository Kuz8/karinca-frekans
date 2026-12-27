"""
FastAPI REST API ve Görselleştirme Uç Noktaları Entegrasyon Testleri.

Destek ve Kaynak Beyanı (TÜBİTAK Şeffaflık Bildirimi):
    Bu test modülü, yapay zeka asistanı (Google Antigravity / Gemini) desteğiyle
    geliştirilmiştir.
"""

import base64
from fastapi.testclient import TestClient

from karinca_frekans.server import app

client = TestClient(app)


def test_health_and_matrices():
    r_home = client.get("/")
    assert r_home.status_code == 200
    assert "Karınca-Frekans" in r_home.text

    assert client.get("/static/styles.css").status_code == 200
    assert client.get("/static/app.js").status_code == 200

    r = client.get("/api/health")
    assert r.status_code == 200
    assert "yapay zeka" in r.json()["project"]["ai_support_notice"].lower()

    r_freq = client.get("/api/matrix/freq")
    assert r_freq.status_code == 200
    assert len(r_freq.json()["grid"]) == 10

    r_ant = client.get("/api/matrix/ant")
    assert r_ant.status_code == 200
    assert r_ant.json()["total_unique_chars"] == 48


def test_synth_seal_and_decode_image_api():
    r_synth = client.post("/api/audio/synth", json={"hz": 659.2551, "seconds": 0.6})
    assert r_synth.status_code == 200
    detected_hz = r_synth.json()["analysis"]["hz"]
    assert detected_hz is not None

    r_seal = client.post(
        "/api/qr/seal",
        json={"message": "TÜBİTAK 2026!", "keyword": "KARINCA", "freq_hz": detected_hz},
    )
    assert r_seal.status_code == 200
    qr_png = base64.b64decode(r_seal.json()["package"]["qr_png_base64"])

    r_dec = client.post(
        "/api/qr/decode-image",
        files={"file": ("qr.png", qr_png, "image/png")},
        data={"keyword": "KARINCA"},
    )
    assert r_dec.status_code == 200
    assert r_dec.json()["opened"]["original_message"] == "TÜBİTAK 2026!"


def test_visualizations_and_security_compare():
    payload = {"message": "KRİPTOLOJİ2025", "keyword": "KRİPTOKARINCA", "freq_hz": 440.0}
    r_trail = client.post("/api/visualize/ant-trail", json=payload)
    assert r_trail.status_code == 200
    assert r_trail.content[:8] == b"\x89PNG\r\n\x1a\n"

    r_secret = client.post("/api/visualize/secret-path", json=payload)
    assert r_secret.status_code == 200
    assert r_secret.content[:8] == b"\x89PNG\r\n\x1a\n"

    r_sec = client.post("/api/security/compare", json=payload)
    assert r_sec.status_code == 200
    assert r_sec.json()["report"]["models"]["ant_freq"]["entropy"] > 0
