"""
AES-256-GCM Mühürleme, QR Kod Üretimi ve OpenCV QR Çözme Testleri.

Destek ve Kaynak Beyanı (TÜBİTAK Şeffaflık Bildirimi):
    Bu test modülü, yapay zeka asistanı (Google Antigravity / Gemini) desteğiyle
    geliştirilmiştir.
"""

import base64
import pytest

from karinca_frekans.qr_crypto import (
    decode_qr_image_bytes,
    open_from_envelope,
    seal_to_qr,
)


def test_qr_seal_decode_image_and_open_roundtrip():
    pkg = seal_to_qr("KRİPTOLOJİ2025", "KRİPTOKARINCA", freq_hz=523.2511, bind_midi_lock=False)
    assert pkg.envelope.startswith("KF1.")
    assert pkg.is_prime is True

    # QR PNG görselini bayta çevir ve OpenCV ile geri oku
    png_bytes = base64.b64decode(pkg.qr_png_base64)
    decoded_envelope = decode_qr_image_bytes(png_bytes)
    assert decoded_envelope == pkg.envelope

    opened = open_from_envelope(decoded_envelope, "KRİPTOKARINCA")
    assert opened.original_message == "KRİPTOLOJİ2025"
    assert opened.integrity_verified is True
    assert abs(opened.freq_hz - 523.2511) < 1e-6


def test_wrong_keyword_rejected():
    pkg = seal_to_qr("GİZLİ MESAJ!", "DOGRUANAHTAR", freq_hz=440.0)
    with pytest.raises(ValueError):
        open_from_envelope(pkg.envelope, "YANLISANAHTAR")


def test_acoustic_midi_lock_requires_matching_note():
    pkg = seal_to_qr("AKUSTİK KİLİT", "PAROLA", freq_hz=440.0, bind_midi_lock=True)

    # Frekans verilmezse açılmamalı
    with pytest.raises(ValueError):
        open_from_envelope(pkg.envelope, "PAROLA", freq_hz_for_lock=None)

    # Farklı nota (523 Hz = Do5) ile açılmamalı
    with pytest.raises(ValueError):
        open_from_envelope(pkg.envelope, "PAROLA", freq_hz_for_lock=523.25)

    # Aynı nota (La4, ufak ±3 Hz sapma olsa bile aynı MIDI 69!) ile açılmalı
    opened = open_from_envelope(pkg.envelope, "PAROLA", freq_hz_for_lock=441.2)
    assert opened.original_message == "AKUSTİK KİLİT"
    assert opened.integrity_verified is True


def test_matematik_with_multiple_frequencies_qr_roundtrip():
    pkg = seal_to_qr(
        "MATEMATİK",
        "KRİPTOKARINCA",
        freq_hz=523.2511,
        extra_freqs_hz=[659.2551, 783.9909],
        matrix_mode="harmonics",
    )
    png_bytes = base64.b64decode(pkg.qr_png_base64)
    decoded_env = decode_qr_image_bytes(png_bytes)
    opened = open_from_envelope(decoded_env, "KRİPTOKARINCA")
    assert opened.original_message == "MATEMATİK"
    assert opened.matrix_mode == "harmonics"
    assert len(opened.extra_freqs_hz) == 2
    assert opened.integrity_verified is True


@pytest.mark.parametrize(
    "any_text",
    [
        "matematik",
        "Merhaba Dünya! 2026",
        "Fizik & Kimya: (E=mc^2) @okul",
        "Türkçe karakterler: ğüşıöçĞÜŞİÖÇ 0123456789",
        "Sadece tek bir kelime",
    ],
)
def test_arbitrary_words_and_symbols_roundtrip_exact(any_text: str):
    pkg = seal_to_qr(any_text, "HERHANGIBIRANAHTAR", freq_hz=440.0)
    png_bytes = base64.b64decode(pkg.qr_png_base64)
    decoded_env = decode_qr_image_bytes(png_bytes)
    opened = open_from_envelope(decoded_env, "HERHANGIBIRANAHTAR")
    assert opened.original_message == any_text
    assert opened.integrity_verified is True
