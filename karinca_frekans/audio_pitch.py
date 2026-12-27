"""
Çift Yöntemli Ses Frekansı (Perde / Pitch) Algılama ve Sent Tabanlı Birleştirme Modülü.

Algoritmik Yaklaşım:
    Tek bir algılayıcıya güvenmek yerine, birbirinden bağımsız iki matematiksel
    yöntem aynı ses sinyalini analiz eder:
      1. YIN (Zaman Uzayı): Kümülatif Ortalama Normalleştirilmiş Fark Fonksiyonu
         (CMNDF) + parabolik ara değerleme ile temel periyodu belirler.
      2. Harmonik Çarpım Spektrumu / Parabolik FFT (Frekans Uzayı): Hann pencereli
         spektrum üzerinde harmonik yapıyı güçlendirerek temel frekansı bulur.
    İki tahmin sent (cent) uzayında karşılaştırılır:
      - |Δc| <= 35 sent ise modeller uyumludur -> geometrik ortalama ile birleştirilir.
      - |Δc| ≈ 1200 sent (oktav uyuşmazlığı) ise ASLA ortalama alınmaz (çünkü
        220 Hz ile 440 Hz'in ortalaması yanlış bir nota olan 330 Hz'i verir!);
        oktav koruma kapısı devreye girerek güvenilir temel frekansı seçer.

Destek ve Kaynak Beyanı (TÜBİTAK Şeffaflık Bildirimi):
    Bu modül, yapay zeka asistanı (Google Antigravity / Gemini) desteğinden
    yararlanılarak geliştirilmiştir. Çift yöntemli sent birleştirme ve oktav
    uyuşmazlığı koruması mimarisi proje ön dokümanlarından (AGENTS.md) esinlenilerek
    tamamen hafif, çevrimdışı çalışabilen saf Python/NumPy/SciPy ile uygulanmıştır.
"""

from __future__ import annotations

import io
import math
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import soundfile as sf

from .freq_matrix import cents_between, describe_frequency

DEFAULT_SAMPLE_RATE: int = 16000
MIN_PITCH_HZ: float = 55.0   # La1 (~55 Hz)
MAX_PITCH_HZ: float = 2200.0  # Do#7 (~2217 Hz)


@dataclass(frozen=True)
class MethodEstimate:
    """Tek bir perde algılama yönteminin çerçeve-özet sonucu."""

    method: str
    hz: float | None
    confidence: float
    frame_hz: list[float]


@dataclass(frozen=True)
class PitchAnalysis:
    """Birleştirilmiş ses frekansı analizi sonucu."""

    detected: bool
    hz: float | None
    hz_repr: str | None
    note_tr: str | None
    note_intl: str | None
    midi: int | None
    midi_exact: float | None
    cents_offset: float | None
    freq_int: int | None
    is_prime: bool | None
    color: str | None
    matrix_coord: list[int] | None
    yin_hz: float | None
    yin_confidence: float
    hps_hz: float | None
    hps_confidence: float
    agreement_cents: float | None
    fusion_status: str  # "uyumlu", "oktav_koruma", "tek_model", "sessiz"
    octave_guard_triggered: bool
    rms_db: float
    duration_sec: float
    sample_rate: int
    waveform_preview: list[float]
    spectrum_preview: list[dict]

    def to_dict(self) -> dict:
        return asdict(self)


def generate_tone(
    hz: float,
    seconds: float = 1.0,
    sample_rate: int = DEFAULT_SAMPLE_RATE,
    harmonics: bool = True,
    amplitude: float = 0.65,
) -> np.ndarray:
    """Belirtilen frekansta sentetik test/demo notası üretir (enstrüman tınısı destekli)."""
    n_samples = max(1, int(round(seconds * sample_rate)))
    t = np.arange(n_samples, dtype=np.float64) / sample_rate
    signal = np.sin(2.0 * np.pi * hz * t)
    if harmonics:
        # Doğal enstrüman benzeri yumuşak 2. ve 3. harmonik katkısı
        signal += 0.30 * np.sin(2.0 * np.pi * (2.0 * hz) * t)
        signal += 0.12 * np.sin(2.0 * np.pi * (3.0 * hz) * t)
    # Yumuşak açılış/kapanış zarfı (tıklama önleme)
    fade = min(int(0.02 * sample_rate), n_samples // 4)
    if fade > 1:
        ramp = np.linspace(0.0, 1.0, fade)
        signal[:fade] *= ramp
        signal[-fade:] *= ramp[::-1]
    peak = float(np.max(np.abs(signal))) or 1.0
    return (amplitude * signal / peak).astype(np.float32)


def write_wav(path: Path | str, samples: np.ndarray, sample_rate: int = DEFAULT_SAMPLE_RATE) -> None:
    """NumPy ses dizisini WAV dosyası olarak diske yazar."""
    sf.write(str(path), np.asarray(samples, dtype=np.float32), sample_rate, subtype="PCM_16")


def write_wav_bytes(samples: np.ndarray, sample_rate: int = DEFAULT_SAMPLE_RATE) -> bytes:
    """NumPy ses dizisini bellek içi WAV baytlarına dönüştürür."""
    buf = io.BytesIO()
    sf.write(buf, np.asarray(samples, dtype=np.float32), sample_rate, format="WAV", subtype="PCM_16")
    return buf.getvalue()


def _to_mono_float32(samples: np.ndarray) -> np.ndarray:
    arr = np.asarray(samples, dtype=np.float32)
    if arr.ndim == 2:
        arr = arr.mean(axis=1)
    return arr.astype(np.float32, copy=False)


def read_wav(path: Path | str) -> tuple[np.ndarray, int]:
    """WAV dosyasını mono float32 dizi ve örnekleme hızıyla okur."""
    data, sr = sf.read(str(path), dtype="float32", always_2d=False)
    return _to_mono_float32(data), int(sr)


def read_wav_bytes(raw_bytes: bytes) -> tuple[np.ndarray, int]:
    """Bellek içi WAV/FLAC/OGG baytlarını mono float32 dizi olarak okur."""
    with io.BytesIO(raw_bytes) as buf:
        data, sr = sf.read(buf, dtype="float32", always_2d=False)
    return _to_mono_float32(data), int(sr)


def record_microphone(
    seconds: float = 2.0,
    sample_rate: int = DEFAULT_SAMPLE_RATE,
) -> tuple[np.ndarray, int]:
    """Varsayılan sistem mikrofonundan canlı ses kaydı alır (sounddevice)."""
    try:
        import sounddevice as sd
    except ImportError as exc:
        raise RuntimeError("Mikrofon kaydı için 'sounddevice' paketi kurulu olmalıdır.") from exc

    n_samples = max(1, int(round(seconds * sample_rate)))
    try:
        recording = sd.rec(n_samples, samplerate=sample_rate, channels=1, dtype="float32")
        sd.wait()
    except Exception as exc:
        raise RuntimeError(f"Mikrofon kaydı başlatılamadı: {exc}") from exc
    return _to_mono_float32(recording), sample_rate


def _parabolic_interpolation(values: np.ndarray, index: int) -> float:
    """Tepe veya dip noktasının alt-örnek (sub-sample) konumunu parabolle rafine eder."""
    if index <= 0 or index >= len(values) - 1:
        return float(index)
    y0, y1, y2 = float(values[index - 1]), float(values[index]), float(values[index + 1])
    denom = y0 - 2.0 * y1 + y2
    if abs(denom) < 1e-12:
        return float(index)
    delta = 0.5 * (y0 - y2) / denom
    delta = max(-0.5, min(0.5, delta))
    return float(index) + delta


def _yin_frame(
    frame: np.ndarray,
    sample_rate: int,
    fmin: float = MIN_PITCH_HZ,
    fmax: float = MAX_PITCH_HZ,
    threshold: float = 0.15,
) -> tuple[float | None, float]:
    """Tek bir ses çerçevesinde YIN algoritmasıyla temel frekans ve güven hesaplar."""
    n = len(frame)
    frame = frame.astype(np.float64) - float(np.mean(frame))
    energy = float(np.sum(frame * frame))
    if energy < 1e-7:
        return None, 0.0

    tau_min = max(2, int(sample_rate / fmax))
    tau_max = min(n // 2, int(sample_rate / fmin))
    if tau_max <= tau_min + 2:
        return None, 0.0

    # FFT tabanlı hızlı fark fonksiyonu: d(tau) = E(0) + E(tau) - 2 * r(tau)
    fft_size = 1 << (2 * n - 1).bit_length()
    spec = np.fft.rfft(frame, n=fft_size)
    ac = np.fft.irfft(spec * np.conj(spec), n=fft_size)[:tau_max + 1]

    sq = frame * frame
    cum_sq = np.concatenate(([0.0], np.cumsum(sq)))
    taus = np.arange(0, tau_max + 1)
    # Kayan pencere enerjileri (sabit uzunluklu W = n - tau_max penceresi)
    w_len = n - tau_max
    if w_len < 16:
        return None, 0.0

    # W uzunluklu pencerede tam YIN fark fonksiyonu
    x0 = frame[:w_len]
    e0 = float(np.sum(x0 * x0))
    # Çapraz korelasyon: sum_{j=0}^{W-1} frame[j] * frame[j+tau]
    fft_w = 1 << (n + w_len - 1).bit_length()
    corr = np.fft.irfft(
        np.fft.rfft(frame, n=fft_w) * np.conj(np.fft.rfft(x0, n=fft_w)),
        n=fft_w,
    )[:tau_max + 1]
    e_tau = cum_sq[taus + w_len] - cum_sq[taus]
    diff = np.maximum(0.0, e0 + e_tau - 2.0 * corr)
    diff[0] = 0.0

    # Kümülatif Ortalama Normalleştirilmiş Fark (CMNDF)
    cmndf = np.ones_like(diff)
    running_sum = np.cumsum(diff[1:])
    nonzero = running_sum > 1e-12
    idx_nz = np.arange(1, len(diff))[nonzero]
    cmndf[idx_nz] = diff[idx_nz] * idx_nz / running_sum[nonzero]

    # Eşik altındaki ilk yerel minimumu bul
    tau_candidate: int | None = None
    for tau in range(tau_min, tau_max):
        if cmndf[tau] < threshold:
            while tau + 1 < tau_max and cmndf[tau + 1] < cmndf[tau]:
                tau += 1
            tau_candidate = tau
            break

    if tau_candidate is None:
        tau_candidate = int(tau_min + np.argmin(cmndf[tau_min:tau_max]))

    min_val = float(cmndf[tau_candidate])
    confidence = max(0.0, min(1.0, 1.0 - min_val))
    if confidence < 0.55:
        return None, confidence

    refined_tau = _parabolic_interpolation(cmndf, tau_candidate)
    if refined_tau <= 0:
        return None, 0.0
    hz = float(sample_rate / refined_tau)
    if not (fmin <= hz <= fmax):
        return None, 0.0
    return hz, confidence


def _hps_fft_frame(
    frame: np.ndarray,
    sample_rate: int,
    fmin: float = MIN_PITCH_HZ,
    fmax: float = MAX_PITCH_HZ,
    harmonics: int = 4,
) -> tuple[float | None, float]:
    """Tek bir çerçevede Harmonik Çarpım Spektrumu + parabolik FFT ile temel frekans bulur."""
    n = len(frame)
    frame = frame.astype(np.float64) - float(np.mean(frame))
    if float(np.sum(frame * frame)) < 1e-7:
        return None, 0.0

    window = np.hanning(n)
    fft_size = max(8192, 1 << (n * 4 - 1).bit_length())
    mag = np.abs(np.fft.rfft(frame * window, n=fft_size))
    freqs = np.fft.rfftfreq(fft_size, d=1.0 / sample_rate)

    max_bin = int(np.searchsorted(freqs, fmax))
    min_bin = max(1, int(np.searchsorted(freqs, fmin)))
    if max_bin <= min_bin + 2:
        return None, 0.0

    # Saf sinüs ve harmonikli tonları birlikte doğru yakalamak için
    # normalleştirilmiş spektrum + harmonik çarpım birleşimi
    mag_norm = mag / (float(np.max(mag)) + 1e-12)
    hps = mag_norm[:max_bin].copy()
    for h in range(2, harmonics + 1):
        decimated = mag_norm[::h]
        limit = min(len(hps), len(decimated))
        # Zayıf harmonikli (saf sinüs) sinyallerde sıfırlanmayı önlemek için yumuşak taban
        hps[:limit] *= (0.15 + decimated[:limit])

    region = hps[min_bin:max_bin]
    if len(region) == 0:
        return None, 0.0
    peak_local = int(np.argmax(region))
    peak_bin = min_bin + peak_local

    # Parabolik frekans rafinesi orijinal log-genlik spektrumu üzerinde yapılır
    log_mag = np.log(mag + 1e-12)
    # Tepeye yakın gerçek spektral tepeyi bul (±2 bin içinde)
    lo = max(1, peak_bin - 2)
    hi = min(len(mag) - 1, peak_bin + 3)
    true_peak_bin = int(lo + np.argmax(mag[lo:hi]))
    refined_bin = _parabolic_interpolation(log_mag, true_peak_bin)
    hz = float(refined_bin * sample_rate / fft_size)
    if not (fmin <= hz <= fmax):
        return None, 0.0

    median_floor = float(np.median(mag[min_bin:max_bin])) + 1e-12
    snr = float(mag[true_peak_bin] / median_floor)
    confidence = float(min(1.0, max(0.0, math.log10(max(1.0, snr)) / 2.5)))
    if confidence < 0.35:
        return None, confidence
    return hz, confidence


def estimate_yin(samples: np.ndarray, sample_rate: int = DEFAULT_SAMPLE_RATE) -> MethodEstimate:
    """Tüm ses sinyali boyunca YIN yöntemiyle perde izler ve medyan temel frekansı verir."""
    frame_len = min(len(samples), max(1024, int(sample_rate * 0.08)))
    hop = max(256, frame_len // 2)
    freqs: list[float] = []
    confs: list[float] = []

    if len(samples) < frame_len:
        hz, conf = _yin_frame(samples, sample_rate)
        if hz is not None:
            freqs.append(hz)
            confs.append(conf)
    else:
        for start in range(0, len(samples) - frame_len + 1, hop):
            hz, conf = _yin_frame(samples[start:start + frame_len], sample_rate)
            if hz is not None:
                freqs.append(hz)
                confs.append(conf)

    if not freqs:
        return MethodEstimate("YIN", None, 0.0, [])
    return MethodEstimate(
        method="YIN",
        hz=float(np.median(freqs)),
        confidence=round(float(np.median(confs)), 4),
        frame_hz=[round(f, 3) for f in freqs[:120]],
    )


def estimate_hps_fft(samples: np.ndarray, sample_rate: int = DEFAULT_SAMPLE_RATE) -> MethodEstimate:
    """Tüm ses sinyali boyunca HPS + Parabolik FFT ile perde izler."""
    frame_len = min(len(samples), max(2048, int(sample_rate * 0.10)))
    hop = max(512, frame_len // 2)
    freqs: list[float] = []
    confs: list[float] = []

    if len(samples) < frame_len:
        hz, conf = _hps_fft_frame(samples, sample_rate)
        if hz is not None:
            freqs.append(hz)
            confs.append(conf)
    else:
        for start in range(0, len(samples) - frame_len + 1, hop):
            hz, conf = _hps_fft_frame(samples[start:start + frame_len], sample_rate)
            if hz is not None:
                freqs.append(hz)
                confs.append(conf)

    if not freqs:
        return MethodEstimate("HPS-FFT", None, 0.0, [])
    return MethodEstimate(
        method="HPS-FFT",
        hz=float(np.median(freqs)),
        confidence=round(float(np.median(confs)), 4),
        frame_hz=[round(f, 3) for f in freqs[:120]],
    )


def fuse_estimates(
    yin: MethodEstimate,
    hps: MethodEstimate,
    agreement_threshold_cents: float = 35.0,
) -> tuple[float | None, float | None, str, bool]:
    """
    YIN ve HPS-FFT tahminlerini sent uzayında birleştirir.

    Oktav uyuşmazlığı kuralı:
        Eğer iki model arasındaki fark 1 oktav (±1200 ± 120 sent) veya 2 oktav
        civarındaysa ASLA ortalama alınmaz; güvenilir temel frekans seçilir ve
        oktav koruma bayrağı True döndürülür.
    """
    if yin.hz is None and hps.hz is None:
        return None, None, "sessiz", False
    if yin.hz is not None and hps.hz is None:
        return yin.hz, None, "tek_model", False
    if hps.hz is not None and yin.hz is None:
        return hps.hz, None, "tek_model", False

    assert yin.hz is not None and hps.hz is not None
    diff_cents = cents_between(yin.hz, hps.hz)
    abs_diff = abs(diff_cents)

    if abs_diff <= agreement_threshold_cents:
        # Güven ağırlıklı geometrik ortalama (log-frekans uzayında)
        w1 = max(0.1, yin.confidence)
        w2 = max(0.1, hps.confidence)
        fused = math.exp((w1 * math.log(yin.hz) + w2 * math.log(hps.hz)) / (w1 + w2))
        return float(fused), round(diff_cents, 2), "uyumlu", False

    # Oktav uyuşmazlığı denetimi (1 veya 2 oktav farkı)
    is_octave_mismatch = (
        abs(abs_diff - 1200.0) <= 130.0 or abs(abs_diff - 2400.0) <= 150.0
    )
    if is_octave_mismatch:
        # Oktav hatasında ortalama alınmaz!
        # Deney 1 bulgusu: Yüksek gürültüde (SNR ≤ 5 dB) YIN'in güven skoru
        # 0.85'in altına düşer ve CMNDF minimumu alt harmoniklere (f/2, f/3) kayar.
        # Bu durumda frekans uzayındaki HPS-FFT daha kararlıdır.
        if yin.confidence < 0.85 and hps.confidence >= 0.50:
            chosen = hps.hz
        else:
            chosen = yin.hz if yin.confidence >= hps.confidence - 0.15 else hps.hz
        return float(chosen), round(diff_cents, 2), "oktav_koruma", True

    # Genel uyuşmazlık: ortalama alınmaz.
    # YIN gürültü nedeniyle düşük güvenli (< 0.85) olduğunda alt harmonik
    # (ör. f/3) hatası yapabildiğinden HPS-FFT tercih edilir.
    if yin.confidence < 0.85 and hps.confidence >= 0.50:
        chosen = hps.hz
    else:
        chosen = yin.hz if yin.confidence >= hps.confidence else hps.hz
    return float(chosen), round(diff_cents, 2), "tek_model", False


def _compute_previews(samples: np.ndarray, sample_rate: int) -> tuple[list[float], list[dict]]:
    """Arayüzdeki dalga formu ve frekans spektrumu çizimi için özet noktalar üretir."""
    if len(samples) == 0:
        return [], []
    # Dalga formu: 120 nokta
    step = max(1, len(samples) // 120)
    wave = [round(float(v), 4) for v in samples[::step][:120]]

    # Spektrum: 50 Hz - 1800 Hz arası 80 kutu
    seg = samples[: min(len(samples), 8192)].astype(np.float64)
    win = np.hanning(len(seg))
    fft_n = max(4096, 1 << (len(seg) - 1).bit_length())
    mag = np.abs(np.fft.rfft(seg * win, n=fft_n))
    freqs = np.fft.rfftfreq(fft_n, d=1.0 / sample_rate)
    mask = (freqs >= 50.0) & (freqs <= 1800.0)
    f_sub = freqs[mask]
    m_sub = mag[mask]
    peak = float(np.max(m_sub)) if len(m_sub) else 1.0
    peak = peak or 1.0
    bins = np.array_split(np.arange(len(f_sub)), min(64, max(1, len(f_sub))))
    spectrum = []
    for idxs in bins:
        if len(idxs) == 0:
            continue
        spectrum.append(
            {
                "hz": round(float(np.mean(f_sub[idxs])), 1),
                "mag": round(float(np.max(m_sub[idxs]) / peak), 4),
            }
        )
    return wave, spectrum


def analyze_audio(samples: np.ndarray, sample_rate: int = DEFAULT_SAMPLE_RATE) -> PitchAnalysis:
    """Ses sinyalini çift yöntemle analiz edip nota, frekans ve asallık bilgisini döndürür."""
    mono = _to_mono_float32(samples)
    duration = float(len(mono) / sample_rate) if sample_rate > 0 else 0.0
    rms = float(np.sqrt(np.mean(mono.astype(np.float64) ** 2))) if len(mono) else 0.0
    rms_db = round(20.0 * math.log10(max(rms, 1e-9)), 2)

    wave, spectrum = _compute_previews(mono, sample_rate)
    if rms < 1e-4 or len(mono) < 256:
        return PitchAnalysis(
            detected=False,
            hz=None,
            hz_repr=None,
            note_tr=None,
            note_intl=None,
            midi=None,
            midi_exact=None,
            cents_offset=None,
            freq_int=None,
            is_prime=None,
            color=None,
            matrix_coord=None,
            yin_hz=None,
            yin_confidence=0.0,
            hps_hz=None,
            hps_confidence=0.0,
            agreement_cents=None,
            fusion_status="sessiz",
            octave_guard_triggered=False,
            rms_db=rms_db,
            duration_sec=round(duration, 3),
            sample_rate=sample_rate,
            waveform_preview=wave,
            spectrum_preview=spectrum,
        )

    yin = estimate_yin(mono, sample_rate)
    hps = estimate_hps_fft(mono, sample_rate)
    fused_hz, agreement_cents, status, octave_guard = fuse_estimates(yin, hps)

    if fused_hz is None:
        return PitchAnalysis(
            detected=False,
            hz=None,
            hz_repr=None,
            note_tr=None,
            note_intl=None,
            midi=None,
            midi_exact=None,
            cents_offset=None,
            freq_int=None,
            is_prime=None,
            color=None,
            matrix_coord=None,
            yin_hz=round(yin.hz, 4) if yin.hz else None,
            yin_confidence=yin.confidence,
            hps_hz=round(hps.hz, 4) if hps.hz else None,
            hps_confidence=hps.confidence,
            agreement_cents=agreement_cents,
            fusion_status=status,
            octave_guard_triggered=octave_guard,
            rms_db=rms_db,
            duration_sec=round(duration, 3),
            sample_rate=sample_rate,
            waveform_preview=wave,
            spectrum_preview=spectrum,
        )

    desc = describe_frequency(fused_hz)
    return PitchAnalysis(
        detected=True,
        hz=desc["hz"],
        hz_repr=desc["hz_repr"],
        note_tr=desc["note_tr"],
        note_intl=desc["note_intl"],
        midi=desc["midi"],
        midi_exact=desc["midi_exact"],
        cents_offset=desc["cents_offset"],
        freq_int=desc["freq_int"],
        is_prime=desc["is_prime"],
        color=desc["color"],
        matrix_coord=desc["matrix_coord"],
        yin_hz=round(yin.hz, 4) if yin.hz else None,
        yin_confidence=yin.confidence,
        hps_hz=round(hps.hz, 4) if hps.hz else None,
        hps_confidence=hps.confidence,
        agreement_cents=agreement_cents,
        fusion_status=status,
        octave_guard_triggered=octave_guard,
        rms_db=rms_db,
        duration_sec=round(duration, 3),
        sample_rate=sample_rate,
        waveform_preview=wave,
        spectrum_preview=spectrum,
    )
