"""
Kriptanaliz ve Güvenlik Karşılaştırma Modülü (Sezar vs. Karınca-Frekans).

Ölçülen Bilimsel Metrikler:
    1. Shannon Entropisi (H = -Σ p_i log2(p_i)): Şifreli metnin bilgi düzensizliği.
    2. Karakter Dağılım Tekdüzeliği (Benzersiz karakter oranı ve en sık karakter payı).
    3. Çığ Etkisi (Avalanche Effect):
       - Anahtar kelimede 1 harf değiştirildiğinde şifreli metnin % kaçının değiştiği.
       - Ses frekansı 1 yarım ton (1 nota) değiştirildiğinde şifreli metnin % kaçının değiştiği.
    4. Anahtar Uzayı Karşılaştırması: Sezar (48) vs. Karınca-Frekans + AES-256-GCM.

Destek ve Kaynak Beyanı (TÜBİTAK Şeffaflık Bildirimi):
    Bu modül, yapay zeka asistanı (Google Antigravity / Gemini) desteğinden
    yararlanılarak geliştirilmiştir.
"""

from __future__ import annotations

import math
from collections import Counter

from .ant_cipher import ANT_MATRIX, display_char, encrypt as ant_encrypt, sanitize_text
from .freq_matrix import midi_to_hz, hz_to_midi

ALPHABET_FLAT: tuple[str, ...] = tuple(ch for row in ANT_MATRIX for ch in row)
ALPHABET_SIZE: int = len(ALPHABET_FLAT)
_ALPHA_IDX: dict[str, int] = {ch: idx for idx, ch in enumerate(ALPHABET_FLAT)}


def caesar_encrypt(message: str, shift: int = 3) -> str:
    """Karşılaştırma amacıyla 48 karakterlik alfabe üzerinde klasik Sezar şifrelemesi."""
    clean = sanitize_text(message)
    return "".join(ALPHABET_FLAT[(_ALPHA_IDX[ch] + shift) % ALPHABET_SIZE] for ch in clean)


def shannon_entropy(text: str) -> float:
    """Metnin karakter bazlı Shannon entropisini (bit/karakter) hesaplar."""
    if not text:
        return 0.0
    counts = Counter(text)
    total = len(text)
    entropy = 0.0
    for count in counts.values():
        p = count / total
        entropy -= p * math.log2(p)
    return round(entropy, 4)


def character_frequencies(text: str) -> list[dict]:
    """En sık geçen karakterleri sıralı liste halinde döndürür."""
    counts = Counter(text)
    total = max(1, len(text))
    return [
        {
            "char": display_char(ch),
            "count": cnt,
            "ratio": round(cnt / total, 4),
        }
        for ch, cnt in counts.most_common(12)
    ]


def hamming_change_percent(text_a: str, text_b: str) -> float:
    """Aynı uzunluktaki iki şifreli metin arasındaki karakter değişim yüzdesini verir."""
    n = min(len(text_a), len(text_b))
    if n == 0:
        return 0.0
    diffs = sum(1 for a, b in zip(text_a[:n], text_b[:n]) if a != b)
    return round(100.0 * diffs / n, 2)


def _mutate_single_char(text: str) -> str:
    """Anahtar kelimenin ilk karakterini alfabedeki bir sonraki karakterle değiştirir."""
    clean = sanitize_text(text)
    if not clean:
        return "B"
    idx = (_ALPHA_IDX[clean[0]] + 1) % ALPHABET_SIZE
    return ALPHABET_FLAT[idx] + clean[1:]


def compare_security(
    message: str,
    keyword: str,
    freq_hz: float = 440.0,
    caesar_shift: int = 3,
) -> dict:
    """Sezar, Klasik Karınca ve Ses Frekanslı Karınca algoritmalarını sayısal olarak karşılaştırır."""
    clean_msg = sanitize_text(message)
    clean_key = sanitize_text(keyword)
    if not clean_msg or not clean_key:
        raise ValueError("Karşılaştırma için geçerli mesaj ve anahtar kelime gereklidir.")

    caesar_ct = caesar_encrypt(clean_msg, shift=caesar_shift)
    ant_classic = ant_encrypt(clean_msg, clean_key, freq_hz=None).output_text
    ant_freq = ant_encrypt(clean_msg, clean_key, freq_hz=freq_hz).output_text

    # Çığ etkisi testleri
    mutated_key = _mutate_single_char(clean_key)
    ant_freq_key_mut = ant_encrypt(clean_msg, mutated_key, freq_hz=freq_hz).output_text
    key_avalanche = hamming_change_percent(ant_freq, ant_freq_key_mut)

    # 1 yarım ton (+1 MIDI) değişiminin çığ etkisi
    next_midi = min(111, int(round(hz_to_midi(freq_hz))) + 1)
    shifted_hz = midi_to_hz(next_midi)
    ant_freq_hz_mut = ant_encrypt(clean_msg, clean_key, freq_hz=shifted_hz).output_text
    freq_avalanche = hamming_change_percent(ant_freq, ant_freq_hz_mut)

    max_theoretical_entropy = round(math.log2(min(len(clean_msg), ALPHABET_SIZE)), 4) if len(clean_msg) > 1 else 0.0

    def _stats(label: str, ct: str) -> dict:
        counts = Counter(ct)
        max_share = round(100.0 * max(counts.values()) / len(ct), 2) if ct else 0.0
        return {
            "label": label,
            "ciphertext": ct,
            "entropy": shannon_entropy(ct),
            "unique_chars": len(counts),
            "unique_ratio": round(100.0 * len(counts) / len(ct), 2),
            "max_char_share_pct": max_share,
            "frequencies": character_frequencies(ct),
        }

    return {
        "input_message": clean_msg,
        "input_entropy": shannon_entropy(clean_msg),
        "max_theoretical_entropy": max_theoretical_entropy,
        "keyword": clean_key,
        "freq_hz": round(freq_hz, 3),
        "models": {
            "caesar": _stats(f"Sezar (+{caesar_shift})", caesar_ct),
            "ant_classic": _stats("Karınca 6×8 (Klasik)", ant_classic),
            "ant_freq": _stats("Karınca 6×8 + Ses Frekansı", ant_freq),
        },
        "avalanche": {
            "one_char_key_change_pct": key_avalanche,
            "one_semitone_freq_change_pct": freq_avalanche,
            "tested_mutated_key": mutated_key,
            "tested_shifted_hz": round(shifted_hz, 2),
        },
        "keyspace": {
            "caesar": f"{ALPHABET_SIZE} olası anahtar (anında kırılır)",
            "ant_matrix": f"48^{len(clean_key)} × 100 nota frekansı",
            "qr_aes_gcm": "2^256 (AES-256-GCM + PBKDF2-SHA256 dış zarf)",
        },
    }
