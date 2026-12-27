"""
TÜBİTAK 2204-A Deneysel Doğrulama ve Karşılaştırma Scripti.

Bu script 3 tekrarlanabilir deney çalıştırır ve sonuçları CSV, PNG ve
rapora doğrudan aktarılabilir Markdown tablosu (DENEY_RAPORU.md) olarak üretir:
  1. Gürültü (SNR) Altında Perde Algılama: YIN vs. HPS-FFT vs. Hibrit
  2. Dürüst Kriptografik Karşılaştırma: Sezar vs. Karınca vs. Karınca+Ses vs. AES-256-GCM
  3. Akustik Nota Kilidi Benzetimi (Doğru Kabul / Hatalı Ret ve Entropi Sınırı)

Çalıştırma:
    .\\.venv\\Scripts\\python.exe deneyler/calistir.py
"""

from __future__ import annotations

import csv
import math
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

# Proje kökünü Python yoluna ekle
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from karinca_frekans.ant_cipher import encrypt as ant_encrypt, sanitize_text
from karinca_frekans.audio_pitch import (
    DEFAULT_SAMPLE_RATE,
    estimate_hps_fft,
    estimate_yin,
    fuse_estimates,
    generate_tone,
)
from karinca_frekans.freq_matrix import cents_between, midi_to_hz
from karinca_frekans.qr_crypto import seal_to_qr
from karinca_frekans.security import (
    ALPHABET_FLAT,
    ALPHABET_SIZE,
    caesar_encrypt,
    hamming_change_percent,
    shannon_entropy,
)

OUT_DIR = ROOT / "deneyler" / "cikti"

# ---------------------------------------------------------------------------
# Yardımcı Fonksiyonlar
# ---------------------------------------------------------------------------


def add_white_noise(signal: np.ndarray, snr_db: float | None, rng: np.random.Generator) -> np.ndarray:
    """Sinyale istenen SNR (dB) seviyesinde beyaz Gauss gürültüsü ekler."""
    if snr_db is None:
        return signal.astype(np.float32, copy=True)
    sig = signal.astype(np.float64)
    sig_power = float(np.mean(sig ** 2))
    if sig_power <= 1e-12:
        return signal.astype(np.float32, copy=True)
    noise_power = sig_power / (10.0 ** (snr_db / 10.0))
    noise = rng.normal(0.0, math.sqrt(noise_power), size=len(sig))
    return (sig + noise).astype(np.float32)


def is_octave_error(err_cents: float) -> bool:
    a = abs(err_cents)
    return abs(a - 1200.0) <= 130.0 or abs(a - 2400.0) <= 150.0


def byte_entropy(data: bytes) -> float:
    """Bayt dizisinin Shannon entropisini (bit/bayt, maks 8.0) hesaplar."""
    if not data:
        return 0.0
    counts = np.bincount(np.frombuffer(data, dtype=np.uint8), minlength=256)
    probs = counts[counts > 0] / len(data)
    return round(float(-np.sum(probs * np.log2(probs))), 4)


def bit_diff_percent(a: bytes, b: bytes) -> float:
    """İki bayt dizisi arasındaki bit değişim yüzdesini (çığ etkisi) hesaplar."""
    n = min(len(a), len(b))
    if n == 0:
        return 0.0
    diff_bits = sum((x ^ y).bit_count() for x, y in zip(a[:n], b[:n]))
    return round(100.0 * diff_bits / (n * 8), 2)


# ---------------------------------------------------------------------------
# Deney 1: Gürültü (SNR) Altında Perde Algılama Karşılaştırması
# ---------------------------------------------------------------------------


def run_experiment_1_snr() -> list[dict]:
    rng = np.random.default_rng(42)
    test_midis = [48, 57, 60, 64, 69, 72, 79]  # C3, A3, C4, E4, A4, C5, G5
    snr_levels: list[float | None] = [None, 20.0, 10.0, 5.0, 0.0]
    trials_per_note = 5  # 7 nota × 5 deneme = 35 ölçüm / SNR seviyesi

    rows: list[dict] = []

    for snr in snr_levels:
        snr_label = "Temiz" if snr is None else f"{int(snr)} dB"
        stats = {
            name: {"detected": 0, "accurate": 0, "octave_err": 0, "errors": []}
            for name in ("YIN", "HPS-FFT", "Hibrit")
        }
        total = len(test_midis) * trials_per_note

        for midi in test_midis:
            target_hz = midi_to_hz(midi)
            clean = generate_tone(target_hz, seconds=0.6, sample_rate=DEFAULT_SAMPLE_RATE, harmonics=True)
            for _ in range(trials_per_note):
                noisy = add_white_noise(clean, snr, rng)
                yin = estimate_yin(noisy, DEFAULT_SAMPLE_RATE)
                hps = estimate_hps_fft(noisy, DEFAULT_SAMPLE_RATE)
                fused_hz, _, _, _ = fuse_estimates(yin, hps)

                for name, est_hz in (("YIN", yin.hz), ("HPS-FFT", hps.hz), ("Hibrit", fused_hz)):
                    bucket = stats[name]
                    if est_hz is None:
                        continue
                    bucket["detected"] += 1
                    err = cents_between(est_hz, target_hz)
                    bucket["errors"].append(abs(err))
                    if abs(err) <= 50.0:
                        bucket["accurate"] += 1
                    elif is_octave_error(err):
                        bucket["octave_err"] += 1

        for name in ("YIN", "HPS-FFT", "Hibrit"):
            b = stats[name]
            med_err = round(float(np.median(b["errors"])), 2) if b["errors"] else None
            rows.append(
                {
                    "snr_db": snr_label,
                    "yontem": name,
                    "toplam_deneme": total,
                    "algilama_orani_pct": round(100.0 * b["detected"] / total, 1),
                    "dogru_nota_pct": round(100.0 * b["accurate"] / total, 1),
                    "oktav_hatasi_pct": round(100.0 * b["octave_err"] / total, 1),
                    "medyan_hata_sent": med_err if med_err is not None else "",
                }
            )

    # CSV kaydet
    csv_path = OUT_DIR / "deney1_gurultu_snr.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    # Grafik çiz
    labels = ["Temiz", "20 dB", "10 dB", "5 dB", "0 dB"]
    x = np.arange(len(labels))
    width = 0.25

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4))
    colors = {"YIN": "#2563eb", "HPS-FFT": "#d97706", "Hibrit": "#059669"}

    for idx, name in enumerate(("YIN", "HPS-FFT", "Hibrit")):
        acc_vals = [r["dogru_nota_pct"] for r in rows if r["yontem"] == name]
        oct_vals = [r["oktav_hatasi_pct"] for r in rows if r["yontem"] == name]
        axes[0].bar(x + (idx - 1) * width, acc_vals, width, label=name, color=colors[name])
        axes[1].bar(x + (idx - 1) * width, oct_vals, width, label=name, color=colors[name])

    axes[0].set_title("Doğru Nota Algılama Oranı (|hata| ≤ 50 sent)")
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(labels)
    axes[0].set_ylabel("Başarı (%)")
    axes[0].set_ylim(0, 108)
    axes[0].grid(axis="y", alpha=0.3)
    axes[0].legend()

    axes[1].set_title("Oktav Hatası Oranı")
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(labels)
    axes[1].set_ylabel("Hata (%)")
    axes[1].set_ylim(0, max(15.0, max(r["oktav_hatasi_pct"] for r in rows) + 10.0))
    axes[1].grid(axis="y", alpha=0.3)
    axes[1].legend()

    fig.suptitle("Deney 1: Gürültü (SNR) Altında Perde Algılama Karşılaştırması", fontsize=12, fontweight="bold")
    fig.tight_layout()
    fig.savefig(OUT_DIR / "deney1_gurultu_snr.png", dpi=160)
    plt.close(fig)

    return rows


# ---------------------------------------------------------------------------
# Deney 2: Dürüst Kriptografik Karşılaştırma (Sezar / Karınca / AES-256-GCM)
# ---------------------------------------------------------------------------


def run_experiment_2_crypto() -> list[dict]:
    message = (
        "TUBİTAK LİSE ARAŞTIRMA PROJESİ KAPSAMINDA SES FREKANSI VE KLASİK "
        "ŞİFRELEME YÖNTEMLERİNİN DENEYSEL KARŞILAŞTIRMASI 2026"
    )
    clean_msg = sanitize_text(message)
    clean_key = sanitize_text("KRİPTOKARINCA")
    freq_hz = 440.0

    # 1) Sezar
    ct_caesar = caesar_encrypt(clean_msg, shift=3)
    ct_caesar_keymut = caesar_encrypt(clean_msg, shift=4)
    ct_caesar_msgmut = caesar_encrypt("B" + clean_msg[1:], shift=3)

    # 2) Karınca 6x8 (Klasik)
    ct_ant = ant_encrypt(clean_msg, clean_key, freq_hz=None).output_text
    mut_key = ALPHABET_FLAT[(ALPHABET_FLAT.index(clean_key[0]) + 1) % ALPHABET_SIZE] + clean_key[1:]
    ct_ant_keymut = ant_encrypt(clean_msg, mut_key, freq_hz=None).output_text
    ct_ant_msgmut = ant_encrypt("B" + clean_msg[1:], clean_key, freq_hz=None).output_text

    # 3) Karınca 6x8 + Ses Frekansı
    ct_ant_f = ant_encrypt(clean_msg, clean_key, freq_hz=freq_hz).output_text
    ct_ant_f_keymut = ant_encrypt(clean_msg, mut_key, freq_hz=freq_hz).output_text
    ct_ant_f_msgmut = ant_encrypt("B" + clean_msg[1:], clean_key, freq_hz=freq_hz).output_text

    # 4) AES-256-GCM (gerçek dış zarf)
    import base64
    import hashlib
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    key_a = hashlib.sha256(clean_key.encode("utf-8")).digest()
    key_b = hashlib.sha256(mut_key.encode("utf-8")).digest()
    nonce = b"\x00" * 12  # Yalnızca kontrollü çığ etkisi ölçümü için sabit nonce
    aes_ct_a = AESGCM(key_a).encrypt(nonce, clean_msg.encode("utf-8"), None)
    aes_ct_keymut = AESGCM(key_b).encrypt(nonce, clean_msg.encode("utf-8"), None)
    aes_ct_msgmut = AESGCM(key_a).encrypt(nonce, ("B" + clean_msg[1:]).encode("utf-8"), None)
    # Gerçek seal_to_qr ile rastgele tuzlu/nonce'lı tekil zarf örneği
    sealed = seal_to_qr(
        message=clean_msg,
        keyword=clean_key,
        freq_hz=freq_hz,
        bind_midi_lock=True,
    )
    sealed_len = len(sealed.envelope)

    # Not: Metin tabanlı modellerde maks entropi log2(48) ≈ 5.585 bit/karakter,
    # bayt tabanlı AES-256-GCM'de maks entropi 8.0 bit/bayt'tır. Oransal karşılaştırma için
    # "norm_entropi_pct" (gözlenen / teorik maks) da raporlanır.
    max_text_h = math.log2(ALPHABET_SIZE)
    max_byte_h = 8.0

    rows = [
        {
            "yontem": "Sezar (+3)",
            "birim": "karakter",
            "entropi": shannon_entropy(ct_caesar),
            "maks_entropi": round(max_text_h, 3),
            "entropi_orani_pct": round(100.0 * shannon_entropy(ct_caesar) / max_text_h, 1),
            "anahtar_cig_etkisi_pct": hamming_change_percent(ct_caesar, ct_caesar_keymut),
            "mesaj_cig_etkisi_pct": hamming_change_percent(ct_caesar, ct_caesar_msgmut),
            "guvenlik_rolu": "Eğitsel / Anında kırılır (48 anahtar)",
        },
        {
            "yontem": "Karınca 6×8 (Klasik)",
            "birim": "karakter",
            "entropi": shannon_entropy(ct_ant),
            "maks_entropi": round(max_text_h, 3),
            "entropi_orani_pct": round(100.0 * shannon_entropy(ct_ant) / max_text_h, 1),
            "anahtar_cig_etkisi_pct": hamming_change_percent(ct_ant, ct_ant_keymut),
            "mesaj_cig_etkisi_pct": hamming_change_percent(ct_ant, ct_ant_msgmut),
            "guvenlik_rolu": "Eğitsel / Klasik ikame (modern standart değil)",
        },
        {
            "yontem": "Karınca 6×8 + Ses Frekansı",
            "birim": "karakter",
            "entropi": shannon_entropy(ct_ant_f),
            "maks_entropi": round(max_text_h, 3),
            "entropi_orani_pct": round(100.0 * shannon_entropy(ct_ant_f) / max_text_h, 1),
            "anahtar_cig_etkisi_pct": hamming_change_percent(ct_ant_f, ct_ant_f_keymut),
            "mesaj_cig_etkisi_pct": hamming_change_percent(ct_ant_f, ct_ant_f_msgmut),
            "guvenlik_rolu": "Eğitsel / Ek katman (~100 nota kolay denenir)",
        },
        {
            "yontem": "AES-256-GCM (Dış Zarf)",
            "birim": "bayt/bit",
            "entropi": byte_entropy(aes_ct_a),
            "maks_entropi": round(max_byte_h, 3),
            "entropi_orani_pct": round(100.0 * byte_entropy(aes_ct_a) / max_byte_h, 1),
            "anahtar_cig_etkisi_pct": bit_diff_percent(aes_ct_a, aes_ct_keymut),
            "mesaj_cig_etkisi_pct": bit_diff_percent(aes_ct_a, aes_ct_msgmut),
            "guvenlik_rolu": f"Gerçek kriptografik güvenlik (2^256, QR={sealed_len}B)",
        },
    ]

    csv_path = OUT_DIR / "deney2_kripto_karsilastirma.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    # Grafik çiz
    labels = ["Sezar", "Karınca\n(Klasik)", "Karınca\n+ Ses", "AES-256\nGCM"]
    x = np.arange(len(labels))
    w = 0.26

    fig, ax = plt.subplots(figsize=(9.5, 4.6))
    ax.bar(x - w, [r["entropi_orani_pct"] for r in rows], w, label="Entropi Oranı (% maks)", color="#2563eb")
    ax.bar(x, [r["anahtar_cig_etkisi_pct"] for r in rows], w, label="Anahtar Çığ Etkisi (%)", color="#059669")
    ax.bar(x + w, [r["mesaj_cig_etkisi_pct"] for r in rows], w, label="Mesaj Çığ Etkisi (%)", color="#dc2626")

    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel("Yüzde (%)")
    ax.set_ylim(0, 112)
    ax.set_title("Deney 2: Klasik/Biyo-Esinlenmeli Yöntemler vs. AES-256-GCM", fontsize=12, fontweight="bold")
    ax.grid(axis="y", alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUT_DIR / "deney2_kripto_karsilastirma.png", dpi=160)
    plt.close(fig)

    return rows


# ---------------------------------------------------------------------------
# Deney 3: Akustik Nota Kilidi Benzetimi (Akort Sapması & Gürültü)
# ---------------------------------------------------------------------------


def run_experiment_3_acoustic_lock() -> list[dict]:
    rng = np.random.default_rng(123)
    target_midi = 69  # La4 (440 Hz)
    target_hz = midi_to_hz(target_midi)
    detune_cents_list = [0, 10, 25, 40, 60]  # 50 sent = yarım ton sınırı
    trials = 25
    snr_db = 10.0  # Gerçekçi hafif gürültülü sınıf ortamı benzetimi

    rows: list[dict] = []
    for detune in detune_cents_list:
        test_hz = target_hz * (2.0 ** (detune / 1200.0))
        clean = generate_tone(test_hz, seconds=0.5, sample_rate=DEFAULT_SAMPLE_RATE, harmonics=True)
        accepted = 0
        for _ in range(trials):
            noisy = add_white_noise(clean, snr_db, rng)
            yin = estimate_yin(noisy, DEFAULT_SAMPLE_RATE)
            hps = estimate_hps_fft(noisy, DEFAULT_SAMPLE_RATE)
            fused_hz, _, _, _ = fuse_estimates(yin, hps)
            if fused_hz is None:
                continue
            detected_midi = int(round(69.0 + 12.0 * math.log2(fused_hz / 440.0)))
            if detected_midi == target_midi:
                accepted += 1

        accept_rate = round(100.0 * accepted / trials, 1)
        expected = "Doğru kabul (aynı nota)" if detune < 50 else "Doğru ret (komşu nota)"
        rows.append(
            {
                "sapma_sent": detune,
                "snr_db": int(snr_db),
                "deneme": trials,
                "kilit_acma_orani_pct": accept_rate,
                "beklenen_davranis": expected,
            }
        )

    csv_path = OUT_DIR / "deney3_akustik_kilit.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    return rows


# ---------------------------------------------------------------------------
# Markdown Rapor Oluşturucu
# ---------------------------------------------------------------------------


def write_report(r1: list[dict], r2: list[dict], r3: list[dict]) -> None:
    lines = [
        "# TÜBİTAK 2204-A Deneysel Bulgular Raporu",
        "",
        "## Araştırma Odağı ve Hipotez",
        "",
        "> **Hipotez:** YIN (zaman uzayı) ve HPS-FFT (frekans uzayı) algoritmalarının sent uzayında birleştirilmesi, gürültülü ortamlarda tekil yöntemlere göre perde algılama kararlılığını artırır. Ancak düşük entropili akustik nota bilgisi (~100 MIDI notası, ≈6,64 bit) ve klasik ikame yöntemleri **tek başına kriptografik güvenlik sağlamaz**; gerçek güvenlik yalnızca AES-256-GCM gibi modern standartlardan gelir.",
        "",
        "---",
        "",
        "## Deney 1: Gürültü (SNR) Altında Perde Algılama",
        "",
        "- **Test Seti:** 7 nota (`C3, A3, C4, E4, A4, C5, G5`) × 5 tekrar = **35 ölçüm / SNR seviyesi** (harmonikli sentetik sinyal, beyaz Gauss gürültüsü, sabit tohum `seed=42`).",
        "- **Doğru Nota Kriteri:** `|hata| ≤ 50 sent` (yarım ton içi).",
        "",
        "| SNR | Yöntem | Algılama (%) | Doğru Nota (%) | Oktav Hatası (%) | Medyan Hata (sent) |",
        "| --- | --- | ---: | ---: | ---: | ---: |",
    ]
    for r in r1:
        lines.append(
            f"| {r['snr_db']} | {r['yontem']} | {r['algilama_orani_pct']} | {r['dogru_nota_pct']} | {r['oktav_hatasi_pct']} | {r['medyan_hata_sent']} |"
        )

    lines.extend(
        [
            "",
            "![Deney 1 Grafiği](deney1_gurultu_snr.png)",
            "",
            "---",
            "",
            "## Deney 2: Dürüst Kriptografik Karşılaştırma",
            "",
            "> [!IMPORTANT]",
            "> Metin tabanlı yöntemler 48 karakterlik alfabe üzerinden (maks. entropi `5,585` bit/karakter), AES-256-GCM ise ham baytlar üzerinden (maks. entropi `8,0` bit/bayt) ölçülür. AES'in mesaj çığ etkisi gerçekte sabit nonce ile test edildiğinde de tüm blokta bit bazlı değişim üretir; **asıl belirleyici fark anahtar uzayıdır**.",
            "",
            "| Yöntem | Entropi | Maks | Oran (%) | Anahtar Çığ Etkisi (%) | Mesaj Çığ Etkisi (%) | Gerçekçi Güvenlik Rolü |",
            "| --- | ---: | ---: | ---: | ---: | ---: | --- |",
        ]
    )
    for r in r2:
        lines.append(
            f"| {r['yontem']} | {r['entropi']} | {r['maks_entropi']} | {r['entropi_orani_pct']} | {r['anahtar_cig_etkisi_pct']} | {r['mesaj_cig_etkisi_pct']} | {r['guvenlik_rolu']} |"
        )

    lines.extend(
        [
            "",
            "![Deney 2 Grafiği](deney2_kripto_karsilastirma.png)",
            "",
            "---",
            "",
            "## Deney 3: Akustik Nota Kilidi Benzetimi (10 dB Gürültü, La4 = 440 Hz)",
            "",
            "Sınıf ortamı benzeri 10 dB gürültü altında, akort sapmasının kilit açma oranına etkisi (25 deneme / seviye):",
            "",
            "| Akort Sapması (sent) | SNR (dB) | Kilit Açma Oranı (%) | Beklenen Davranış |",
            "| ---: | ---: | ---: | --- |",
        ]
    )
    for r in r3:
        lines.append(
            f"| ±{r['sapma_sent']} | {r['snr_db']} | {r['kilit_acma_orani_pct']} | {r['beklenen_davranis']} |"
        )

    lines.extend(
        [
            "",
            "### Sınırlılıklar ve Dürüst Değerlendirme",
            "",
            "1. **Akustik Entropi Sınırı:** MIDI 12–111 aralığı yalnızca **100 olası nota (≈6,64 bit)** içerir; tek başına kaba kuvvet (brute-force) saldırısına açık olduğundan yalnızca **ikincil doğrulama faktörü** olarak anlamlıdır.",
            "2. **Klasik Katman Sınırı:** 6×8 Karınca matrisi ve 10×10 asal frekans matrisi modern kriptografik güvenlik sağlamaz; eğitim ve karşılaştırma (kontrol grubu) amacıyla kullanılmıştır.",
            "3. **Sonraki Adım (Gerçek Dünya):** Sentetik beyaz gürültü yerine gerçek telefon/bilgisayar mikrofonundan sessiz oda ve sınıf ortamında 30–50 kayıt alınarak sonuçlar doğrulanmalıdır.",
            "",
        ]
    )

    (OUT_DIR / "DENEY_RAPORU.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print("Deney 1 (SNR gürültü testi) çalışıyor...")
    r1 = run_experiment_1_snr()
    print("Deney 2 (Kriptografik karşılaştırma) çalışıyor...")
    r2 = run_experiment_2_crypto()
    print("Deney 3 (Akustik kilit benzetimi) çalışıyor...")
    r3 = run_experiment_3_acoustic_lock()
    write_report(r1, r2, r3)
    print(f"Tamamlandı! Çıktılar: {OUT_DIR}")


if __name__ == "__main__":
    main()
