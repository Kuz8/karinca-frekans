"""
Ses Frekansı + 10×10 Asal Matris + Karınca Şifreleme için AES-256-GCM Mühürleme ve QR Kod Modülü.

Kriptografik Mimari (Çok Katmanlı Güvenlik):
    1. İç Katman (Biyomimetik / Matematiksel): Gizli mesaj (ör. 'MATEMATİK'),
       6×8 Karınca Kolonisi Matrisi ve seçilen/algılanan ses frekansı (veya çoklu
       nota frekansları) modülasyonuyla şifrelenir.
    2. Dış Katman (Modern Kriptografi): Oluşan şifreli metin, ses frekans(lar)ı
       (tam hassasiyetli Hz), nota adı, MIDI numarası, asallık durumu, 10×10 asal
       matris özeti ve karınca yolu parmak izi (SHA-256) bir JSON zarfına konur;
       PBKDF2-HMAC-SHA256 ile türetilen 256-bit anahtar ve AES-256-GCM ile kimlik
       doğrulamalı olarak mühürlenir.
    3. Görsel Aktarım Katmanı (QR Kod): Mühürlü zarf kompakt 'KF1.<base64url>'
       biçiminde taranabilir QR koda (PNG/SVG) dönüştürülür ve karşı tarafa
       gönderilir. Karşı taraf OpenCV QRCodeDetector ile görselden okuyup çözebilir.

Destek ve Kaynak Beyanı (TÜBİTAK Şeffaflık Bildirimi):
    Bu modül, yapay zeka asistanı (Google Antigravity / Gemini) desteğinden
    yararlanılarak geliştirilmiştir. Kullanılan açık kaynak kütüphaneler:
    cryptography (AESGCM, PBKDF2HMAC), qrcode, Pillow, OpenCV (headless).
"""

from __future__ import annotations

import base64
import io
import json
import os
from dataclasses import asdict, dataclass

import cv2
import numpy as np
import qrcode
import qrcode.image.svg
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from PIL import Image

from .ant_cipher import CipherResult, decrypt as ant_decrypt, encrypt as ant_encrypt, sanitize_text
from .freq_matrix import (
    A4_HZ,
    build_frequency_matrix,
    compute_matrix_prime_signature,
    describe_frequency,
)

ENVELOPE_PREFIX: str = "KF1."
PBKDF2_ITERATIONS: int = 120_000
SALT_BYTES: int = 16
NONCE_BYTES: int = 12


@dataclass(frozen=True)
class SealedQRPackage:
    """Mühürlenmiş QR paketi ve şifreleme özeti."""

    envelope: str
    cipher_text: str
    freq_hz: float
    freq_repr: str
    extra_freqs_hz: list[float]
    note_tr: str
    midi: int
    is_prime: bool
    matrix_mode: str
    matrix_prime_hash: str
    bind_midi_lock: bool
    path_hash: str
    qr_png_base64: str
    qr_svg: str
    cipher_detail: dict

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class OpenedQRPackage:
    """QR koddan çözülen doğrulanmış mesaj ve ses frekansı verisi."""

    original_message: str
    cipher_text: str
    freq_hz: float
    freq_repr: str
    extra_freqs_hz: list[float]
    note_tr: str
    midi: int
    is_prime: bool
    matrix_mode: str
    matrix_prime_hash: str
    bind_midi_lock: bool
    path_hash: str
    integrity_verified: bool
    decrypt_detail: dict

    def to_dict(self) -> dict:
        return asdict(self)


def _derive_key(keyword: str, salt: bytes, bound_midi: int | None = None) -> bytes:
    """Anahtar kelime (ve isteğe bağlı nota/MIDI kilidi) + tuzdan 256-bit AES anahtarı türetir."""
    normalized_key = sanitize_text(keyword)
    if not normalized_key:
        raise ValueError("Geçerli bir anahtar kelime girilmelidir.")
    secret_material = normalized_key.encode("utf-8")
    if bound_midi is not None:
        secret_material += f"|MIDI:{bound_midi}".encode("utf-8")

    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=PBKDF2_ITERATIONS,
    )
    return kdf.derive(secret_material)


def render_qr_png_bytes(data: str, box_size: int = 10, border: int = 4) -> bytes:
    """Verilen metni yüksek kontrastlı, telefon ve kamera ile kolay taranan QR PNG'ye çevirir."""
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=box_size,
        border=border,
    )
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#181818", back_color="#ffffff").convert("RGB")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def render_qr_svg(data: str) -> str:
    """Verilen metni vektörel SVG QR kod olarak üretir."""
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=4,
    )
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(image_factory=qrcode.image.svg.SvgPathImage)
    buf = io.BytesIO()
    img.save(buf)
    return buf.getvalue().decode("utf-8")


def _effective_cipher_hz(freq_hz: float, extra_freqs_hz: list[float]) -> float:
    """Çoklu frekans seçilmişse tamamını deterministik birleşik frekansa indirger."""
    if not extra_freqs_hz:
        return float(freq_hz)
    valid = [float(freq_hz)] + [float(f) for f in extra_freqs_hz if f > 0]
    return float(sum(valid) / len(valid))


def seal_to_qr(
    message: str,
    keyword: str,
    freq_hz: float,
    bind_midi_lock: bool = False,
    extra_freqs_hz: list[float] | None = None,
    matrix_mode: str = "midi100",
    a4_hz: float = A4_HZ,
) -> SealedQRPackage:
    """
    Mesajı (ör. 'MATEMATİK') + 10×10 matristen seçilen/algılanan ses frekans(lar)ını
    önce 6×8 Karınca Matrisi ile şifreler, ardından AES-256-GCM ile mühürleyip QR koda dönüştürür.
    """
    if freq_hz <= 0:
        raise ValueError("Ses frekansı pozitif olmalıdır.")

    extras = [float(f) for f in (extra_freqs_hz or []) if f > 0]
    effective_hz = _effective_cipher_hz(freq_hz, extras)

    freq_info = describe_frequency(freq_hz, a4_hz=a4_hz)
    norm_mode = "harmonics" if matrix_mode == "harmonics" else "midi100"
    _, matrix_hash = compute_matrix_prime_signature(build_frequency_matrix(mode=norm_mode, a4_hz=a4_hz))

    cipher_res: CipherResult = ant_encrypt(message, keyword, freq_hz=effective_hz)

    payload = {
        "v": 1,
        "c": cipher_res.output_text,
        "o": message,  # Büyük/küçük harf dahil kullanıcının yazdığı tam orijinal metin
        "f": freq_info["hz"],
        "fr": freq_info["hz_repr"],
        "ef": [round(f, 4) for f in extras[:10]],
        "n": freq_info["note_tr"],
        "m": freq_info["midi"],
        "p": freq_info["is_prime"],
        "mm": norm_mode,
        "mh": matrix_hash,
        "h": cipher_res.path_hash,
        "bl": bool(bind_midi_lock),
    }
    plaintext_bytes = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")

    salt = os.urandom(SALT_BYTES)
    nonce = os.urandom(NONCE_BYTES)
    bound_midi = freq_info["midi"] if bind_midi_lock else None
    key = _derive_key(keyword, salt, bound_midi=bound_midi)

    aad = b"KARINCA-FREKANS-V1-MIDI" if bind_midi_lock else b"KARINCA-FREKANS-V1"
    ciphertext = AESGCM(key).encrypt(nonce, plaintext_bytes, aad)

    flags = bytes([1 if bind_midi_lock else 0])
    blob = flags + salt + nonce + ciphertext
    envelope = ENVELOPE_PREFIX + base64.urlsafe_b64encode(blob).decode("ascii").rstrip("=")

    qr_png = render_qr_png_bytes(envelope)
    qr_svg = render_qr_svg(envelope)

    return SealedQRPackage(
        envelope=envelope,
        cipher_text=cipher_res.output_text,
        freq_hz=freq_info["hz"],
        freq_repr=freq_info["hz_repr"],
        extra_freqs_hz=extras[:10],
        note_tr=freq_info["note_tr"],
        midi=freq_info["midi"],
        is_prime=freq_info["is_prime"],
        matrix_mode=norm_mode,
        matrix_prime_hash=matrix_hash,
        bind_midi_lock=bind_midi_lock,
        path_hash=cipher_res.path_hash,
        qr_png_base64=base64.b64encode(qr_png).decode("ascii"),
        qr_svg=qr_svg,
        cipher_detail=cipher_res.to_dict(),
    )


def open_from_envelope(
    envelope: str,
    keyword: str,
    freq_hz_for_lock: float | None = None,
) -> OpenedQRPackage:
    """
    QR koddan okunan 'KF1....' zarfını AES-256-GCM ile doğrular, içindeki
    ses frekans(lar)ını çıkarır ve 6×8 Karınca Matrisi şifresini geri çözer.
    """
    cleaned = envelope.strip()
    if not cleaned.startswith(ENVELOPE_PREFIX):
        raise ValueError("Geçersiz QR zarf formatı ('KF1.' ön eki bulunamadı).")

    b64_part = cleaned[len(ENVELOPE_PREFIX):]
    padding = "=" * ((4 - len(b64_part) % 4) % 4)
    try:
        blob = base64.urlsafe_b64decode(b64_part + padding)
    except Exception as exc:
        raise ValueError("QR zarfı Base64 olarak çözülemedi.") from exc

    min_len = 1 + SALT_BYTES + NONCE_BYTES + 16
    if len(blob) < min_len:
        raise ValueError("QR zarfı eksik veya bozuk.")

    bind_midi_lock = bool(blob[0] & 1)
    salt = blob[1:1 + SALT_BYTES]
    nonce = blob[1 + SALT_BYTES:1 + SALT_BYTES + NONCE_BYTES]
    ciphertext = blob[1 + SALT_BYTES + NONCE_BYTES:]

    bound_midi: int | None = None
    if bind_midi_lock:
        if freq_hz_for_lock is None or freq_hz_for_lock <= 0:
            raise ValueError(
                "Bu QR kod akustik nota kilidiyle mühürlenmiş! Açmak için eşleşen "
                "ses frekansını (veya notayı) da sağlamalısınız."
            )
        bound_midi = describe_frequency(freq_hz_for_lock)["midi"]

    key = _derive_key(keyword, salt, bound_midi=bound_midi)
    aad = b"KARINCA-FREKANS-V1-MIDI" if bind_midi_lock else b"KARINCA-FREKANS-V1"

    try:
        plaintext_bytes = AESGCM(key).decrypt(nonce, ciphertext, aad)
    except InvalidTag as exc:
        if bind_midi_lock:
            raise ValueError(
                "Şifre doğrulanamadı: Anahtar kelime veya akustik nota/frekans kilidi uyuşmuyor!"
            ) from exc
        raise ValueError("Şifre doğrulanamadı: Anahtar kelime hatalı veya QR verisi değiştirilmiş!") from exc

    payload = json.loads(plaintext_bytes.decode("utf-8"))
    cipher_text = str(payload["c"])
    freq_hz = float(payload["f"])
    extras = [float(x) for x in payload.get("ef", [])]
    effective_hz = _effective_cipher_hz(freq_hz, extras)

    dec_res = ant_decrypt(cipher_text, keyword, freq_hz=effective_hz)
    integrity_ok = dec_res.path_hash == str(payload.get("h", ""))
    exact_original = str(payload["o"]) if "o" in payload else dec_res.output_text

    return OpenedQRPackage(
        original_message=exact_original,
        cipher_text=cipher_text,
        freq_hz=freq_hz,
        freq_repr=str(payload.get("fr", repr(freq_hz))),
        extra_freqs_hz=extras,
        note_tr=str(payload["n"]),
        midi=int(payload["m"]),
        is_prime=bool(payload["p"]),
        matrix_mode=str(payload.get("mm", "midi100")),
        matrix_prime_hash=str(payload.get("mh", "")),
        bind_midi_lock=bind_midi_lock,
        path_hash=dec_res.path_hash,
        integrity_verified=integrity_ok,
        decrypt_detail=dec_res.to_dict(),
    )


def decode_qr_image_bytes(image_bytes: bytes) -> str:
    """Yüklenen PNG/JPG QR görselinden metin verisini (OpenCV ile) okur."""
    try:
        pil_img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    except Exception as exc:
        raise ValueError("Görüntü dosyası açılamadı (geçerli PNG/JPG yükleyin).") from exc

    rgb = np.array(pil_img)
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    detector = cv2.QRCodeDetector()

    data, _, _ = detector.detectAndDecode(bgr)
    if data:
        return data

    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    bordered = cv2.copyMakeBorder(gray, 24, 24, 24, 24, cv2.BORDER_CONSTANT, value=255)
    data, _, _ = detector.detectAndDecode(bordered)
    if data:
        return data

    _, thresh = cv2.threshold(bordered, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    data, _, _ = detector.detectAndDecode(thresh)
    if data:
        return data

    # Yoğun / yüksek sürüm QR kodlar için yakınlaştırma ve eğrisel okuyucu dene
    for scale in (0.75, 1.5, 2.0):
        resized = cv2.resize(
            thresh,
            None,
            fx=scale,
            fy=scale,
            interpolation=cv2.INTER_NEAREST if scale > 1.0 else cv2.INTER_AREA,
        )
        data, _, _ = detector.detectAndDecode(resized)
        if data:
            return data

    data, _, _ = detector.detectAndDecodeCurved(thresh)
    if data:
        return data

    raise ValueError("Görselde okunabilir bir QR kod bulunamadı.")
