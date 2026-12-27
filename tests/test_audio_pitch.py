"""
Çift Yöntemli Ses Frekansı (YIN + HPS-FFT) Algılama ve Sent Birleştirme Testleri.

Destek ve Kaynak Beyanı (TÜBİTAK Şeffaflık Bildirimi):
    Bu test modülü, yapay zeka asistanı (Google Antigravity / Gemini) desteğiyle
    geliştirilmiştir.
"""

import numpy as np
import pytest

from karinca_frekans.audio_pitch import (
    DEFAULT_SAMPLE_RATE,
    MethodEstimate,
    analyze_audio,
    fuse_estimates,
    generate_tone,
    read_wav_bytes,
    write_wav_bytes,
)
from karinca_frekans.freq_matrix import cents_between


@pytest.mark.parametrize("target_hz", [110.0, 220.0, 261.6256, 440.0, 523.2511, 659.2551, 880.0])
def test_synthetic_pitch_accuracy_under_10_cents(target_hz: float):
    samples = generate_tone(target_hz, seconds=1.0, sample_rate=DEFAULT_SAMPLE_RATE, harmonics=True)
    res = analyze_audio(samples, DEFAULT_SAMPLE_RATE)
    assert res.detected is True
    assert res.hz is not None
    error_cents = abs(cents_between(res.hz, target_hz))
    assert error_cents < 10.0, f"{target_hz} Hz için hata çok yüksek: {error_cents:.2f} sent"
    assert res.fusion_status == "uyumlu"


def test_wav_bytes_roundtrip_analysis():
    samples = generate_tone(440.0, seconds=0.8, sample_rate=DEFAULT_SAMPLE_RATE)
    wav_bytes = write_wav_bytes(samples, DEFAULT_SAMPLE_RATE)
    decoded, sr = read_wav_bytes(wav_bytes)
    assert sr == DEFAULT_SAMPLE_RATE
    res = analyze_audio(decoded, sr)
    assert res.detected is True
    assert res.note_tr == "La4"
    assert res.midi == 69


def test_octave_disagreement_never_averages():
    # 220 Hz ile 440 Hz ortalanırsa 330 Hz (Mi4) gibi yanlış bir nota çıkar — yasak!
    yin = MethodEstimate("YIN", 220.0, 0.92, [220.0])
    hps = MethodEstimate("HPS-FFT", 440.0, 0.85, [440.0])
    fused, diff, status, guard = fuse_estimates(yin, hps)
    assert guard is True
    assert status == "oktav_koruma"
    assert fused in (220.0, 440.0)
    assert abs(diff) > 1150.0


def test_silence_returns_not_detected():
    silent = np.zeros(DEFAULT_SAMPLE_RATE, dtype=np.float32)
    res = analyze_audio(silent, DEFAULT_SAMPLE_RATE)
    assert res.detected is False
    assert res.fusion_status == "sessiz"


def test_noisy_yin_subharmonic_prefers_hps():
    # SNR <= 5 dB altında YIN güveni < 0.85 düşüp alt harmonik (f/2 veya f/3) seçebilir.
    yin = MethodEstimate("YIN", 146.7, 0.78, [146.7])
    hps = MethodEstimate("HPS-FFT", 440.0, 0.69, [440.0])
    fused, _, status, guard = fuse_estimates(yin, hps)
    assert fused == 440.0
    assert status == "tek_model"
    assert guard is False

    # 1 oktav alt harmonik durumu (f/2)
    yin_oct = MethodEstimate("YIN", 220.0, 0.78, [220.0])
    fused_oct, _, status_oct, guard_oct = fuse_estimates(yin_oct, hps)
    assert fused_oct == 440.0
    assert status_oct == "oktav_koruma"
    assert guard_oct is True
