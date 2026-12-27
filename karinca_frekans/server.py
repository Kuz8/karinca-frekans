"""
Karınca-Frekans Yerel Python Web Sunucusu ve REST API Modülü (FastAPI).

Özellikler:
    - Saf Python (FastAPI + Uvicorn) sunucusu; Node.js derlemesi gerektirmez.
    - Ses algılama (WAV yükleme, tarayıcı mikrofonu, sistem mikrofonu, sentetik nota)
    - 10×10 Asal Frekans Matrisi (JSON, CSV, SVG)
    - 6×8 Karınca Kolonisi Şifreleme / Çözme + ACO Feromon Simülasyonu
    - AES-256-GCM Şifreli QR Kod Üretimi ve OpenCV ile QR Görsel Çözümleme
    - Matplotlib Karınca Yolu (Görsel 2), Gizli Desen (Görsel 4) ve Güvenlik Grafiği

Destek ve Kaynak Beyanı (TÜBİTAK Şeffaflık Bildirimi):
    Bu modül, yapay zeka asistanı (Google Antigravity / Gemini) desteğinden
    yararlanılarak geliştirilmiştir. Kullanılan açık kaynak kütüphaneler:
    FastAPI, Uvicorn, Pydantic.
"""

from __future__ import annotations

import base64
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .ant_cipher import ANT_MATRIX, decrypt as ant_decrypt, encrypt as ant_encrypt, simulate_aco_pheromone
from .attribution import AI_ATTRIBUTION_TR, PROJECT_METADATA
from .audio_pitch import (
    DEFAULT_SAMPLE_RATE,
    analyze_audio,
    generate_tone,
    read_wav_bytes,
    record_microphone,
    write_wav_bytes,
)
from .freq_matrix import (
    A4_HZ,
    export_matrix_csv,
    export_matrix_svg,
    matrix_summary,
    midi_to_hz,
    render_freq_matrix_png,
)
from .qr_crypto import decode_qr_image_bytes, open_from_envelope, seal_to_qr
from .security import compare_security
from .visualize import (
    render_ant_trail_png,
    render_secret_path_png,
    render_security_comparison_png,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(
    title="Karınca-Frekans TÜBİTAK Kriptoloji Sistemi",
    version="1.0.0",
    description=AI_ATTRIBUTION_TR,
)

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


# --- İstek Şemaları ---

class SynthRequest(BaseModel):
    hz: float | None = Field(default=None, gt=20.0, lt=5000.0)
    midi: int | None = Field(default=None, ge=12, le=111)
    seconds: float = Field(default=1.0, ge=0.25, le=3.0)
    harmonics: bool = True


class RecordRequest(BaseModel):
    seconds: float = Field(default=2.0, ge=0.5, le=5.0)


class CipherRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=240)
    keyword: str = Field(..., min_length=1, max_length=80)
    freq_hz: float | None = Field(default=None, gt=0.0)


class SealRequest(BaseModel):
    message: str = Field(default="MATEMATİK", min_length=1, max_length=240)
    keyword: str = Field(..., min_length=1, max_length=80)
    freq_hz: float = Field(..., gt=10.0, lt=10000.0)
    extra_freqs_hz: list[float] = Field(default_factory=list)
    matrix_mode: str = Field(default="midi100")
    a4_hz: float = Field(default=A4_HZ, gt=380.0, lt=500.0)
    bind_midi_lock: bool = False


class OpenEnvelopeRequest(BaseModel):
    envelope: str = Field(..., min_length=8)
    keyword: str = Field(..., min_length=1, max_length=80)
    freq_hz: float | None = Field(default=None, gt=0.0)


class SecurityCompareRequest(BaseModel):
    message: str = Field(..., min_length=2, max_length=240)
    keyword: str = Field(..., min_length=1, max_length=80)
    freq_hz: float = Field(default=440.0, gt=20.0, lt=5000.0)
    caesar_shift: int = Field(default=3, ge=1, le=47)


# --- Sayfa ve Sağlık Uç Noktaları ---

@app.get("/", response_class=HTMLResponse)
def index_page() -> HTMLResponse:
    index_file = STATIC_DIR / "index.html"
    if not index_file.exists():
        return HTMLResponse("<h1>Arayüz dosyası bulunamadı.</h1>", status_code=404)
    return HTMLResponse(index_file.read_text(encoding="utf-8"))


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "project": PROJECT_METADATA,
    }


# --- Matris Uç Noktaları ---

@app.get("/api/matrix/freq")
def get_freq_matrix(mode: str = "midi100", a4_hz: float = A4_HZ) -> dict:
    return matrix_summary(mode=mode, a4_hz=a4_hz)


@app.get("/api/matrix/freq/csv")
def download_freq_matrix_csv(mode: str = "midi100", a4_hz: float = A4_HZ) -> Response:
    return Response(
        content=export_matrix_csv(mode=mode, a4_hz=a4_hz),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="asal_frekans_matrisi_10x10_{mode}.csv"'},
    )


@app.get("/api/matrix/freq/svg")
def download_freq_matrix_svg(mode: str = "midi100", a4_hz: float = A4_HZ) -> Response:
    return Response(
        content=export_matrix_svg(mode=mode, a4_hz=a4_hz),
        media_type="image/svg+xml; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="asal_frekans_matrisi_10x10_{mode}.svg"'},
    )


@app.get("/api/matrix/freq/png")
def download_freq_matrix_png(mode: str = "midi100", a4_hz: float = A4_HZ) -> Response:
    return Response(
        content=render_freq_matrix_png(mode=mode, a4_hz=a4_hz),
        media_type="image/png",
        headers={"Content-Disposition": f'attachment; filename="asal_frekans_matrisi_10x10_{mode}.png"'},
    )


@app.get("/api/matrix/ant")
def get_ant_matrix() -> dict:
    return {
        "rows": len(ANT_MATRIX),
        "cols": len(ANT_MATRIX[0]),
        "total_unique_chars": len(ANT_MATRIX) * len(ANT_MATRIX[0]),
        "matrix": [list(row) for row in ANT_MATRIX],
    }


# --- Ses Algılama Uç Noktaları ---

@app.post("/api/audio/synth")
def audio_synth(req: SynthRequest) -> dict:
    target_hz = req.hz
    if target_hz is None:
        midi_val = req.midi if req.midi is not None else 69
        target_hz = midi_to_hz(midi_val)

    samples = generate_tone(
        hz=target_hz,
        seconds=req.seconds,
        sample_rate=DEFAULT_SAMPLE_RATE,
        harmonics=req.harmonics,
    )
    analysis = analyze_audio(samples, DEFAULT_SAMPLE_RATE)
    wav_b64 = base64.b64encode(write_wav_bytes(samples, DEFAULT_SAMPLE_RATE)).decode("ascii")
    return {
        "target_hz": target_hz,
        "analysis": analysis.to_dict(),
        "wav_base64": wav_b64,
    }


@app.post("/api/audio/analyze")
async def audio_analyze(file: UploadFile = File(...)) -> dict:
    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=400, detail="Boş ses dosyası yüklendi.")
    try:
        samples, sr = read_wav_bytes(raw)
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Ses dosyası okunamadı (WAV/FLAC/OGG biçimi gönderin): {exc}",
        ) from exc

    analysis = analyze_audio(samples, sr)
    return {"analysis": analysis.to_dict()}


@app.post("/api/audio/record")
def audio_record(req: RecordRequest) -> dict:
    try:
        samples, sr = record_microphone(seconds=req.seconds, sample_rate=DEFAULT_SAMPLE_RATE)
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    analysis = analyze_audio(samples, sr)
    wav_b64 = base64.b64encode(write_wav_bytes(samples, sr)).decode("ascii")
    return {
        "analysis": analysis.to_dict(),
        "wav_base64": wav_b64,
    }


# --- Karınca Şifreleme & ACO Uç Noktaları ---

@app.post("/api/cipher/encrypt")
def cipher_encrypt(req: CipherRequest) -> dict:
    try:
        res = ant_encrypt(req.message, req.keyword, freq_hz=req.freq_hz)
        aco = simulate_aco_pheromone(res.path_coords, req.keyword, freq_hz=req.freq_hz)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "result": res.to_dict(),
        "aco": aco,
    }


@app.post("/api/cipher/decrypt")
def cipher_decrypt(req: CipherRequest) -> dict:
    try:
        res = ant_decrypt(req.message, req.keyword, freq_hz=req.freq_hz)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"result": res.to_dict()}


# --- QR Mühürleme & Çözme Uç Noktaları ---

@app.post("/api/qr/seal")
def qr_seal(req: SealRequest) -> dict:
    try:
        sealed = seal_to_qr(
            message=req.message,
            keyword=req.keyword,
            freq_hz=req.freq_hz,
            bind_midi_lock=req.bind_midi_lock,
            extra_freqs_hz=req.extra_freqs_hz,
            matrix_mode=req.matrix_mode,
            a4_hz=req.a4_hz,
        )
        eff_hz = (
            sum([req.freq_hz] + [f for f in req.extra_freqs_hz if f > 0])
            / (1 + len([f for f in req.extra_freqs_hz if f > 0]))
            if req.extra_freqs_hz
            else req.freq_hz
        )
        res = ant_encrypt(req.message, req.keyword, freq_hz=eff_hz)
        aco = simulate_aco_pheromone(res.path_coords, req.keyword, freq_hz=eff_hz)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "package": sealed.to_dict(),
        "aco": aco,
    }


@app.post("/api/qr/open")
def qr_open(req: OpenEnvelopeRequest) -> dict:
    try:
        opened = open_from_envelope(
            envelope=req.envelope,
            keyword=req.keyword,
            freq_hz_for_lock=req.freq_hz,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"opened": opened.to_dict()}


@app.post("/api/qr/decode-image")
async def qr_decode_image(
    file: UploadFile = File(...),
    keyword: str = Form(...),
    freq_hz: float | None = Form(default=None),
) -> dict:
    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=400, detail="Boş QR görseli yüklendi.")
    try:
        envelope = decode_qr_image_bytes(raw)
        opened = open_from_envelope(envelope=envelope, keyword=keyword, freq_hz_for_lock=freq_hz)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "envelope": envelope,
        "opened": opened.to_dict(),
    }


# --- Matplotlib Görselleştirme & Güvenlik Uç Noktaları ---

@app.post("/api/visualize/ant-trail")
def visualize_ant_trail(req: CipherRequest) -> Response:
    try:
        res = ant_encrypt(req.message, req.keyword, freq_hz=req.freq_hz)
        aco = simulate_aco_pheromone(res.path_coords, req.keyword, freq_hz=req.freq_hz)
        png = render_ant_trail_png(res, pheromone_grid=aco["pheromone_grid"])
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return Response(
        content=png,
        media_type="image/png",
        headers={"Content-Disposition": 'inline; filename="karinca_yolu_6x8.png"'},
    )


@app.post("/api/visualize/secret-path")
def visualize_secret_path(req: CipherRequest) -> Response:
    try:
        res = ant_encrypt(req.message, req.keyword, freq_hz=req.freq_hz)
        png = render_secret_path_png(res)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return Response(
        content=png,
        media_type="image/png",
        headers={"Content-Disposition": 'inline; filename="gizli_karinca_deseni.png"'},
    )


@app.post("/api/security/compare")
def security_compare(req: SecurityCompareRequest) -> dict:
    try:
        report = compare_security(
            message=req.message,
            keyword=req.keyword,
            freq_hz=req.freq_hz,
            caesar_shift=req.caesar_shift,
        )
        chart_png = render_security_comparison_png(report)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "report": report,
        "chart_png_base64": base64.b64encode(chart_png).decode("ascii"),
    }


def run_server(host: str = "127.0.0.1", port: int = 8000) -> None:
    import uvicorn

    uvicorn.run(app, host=host, port=port, log_level="info")


if __name__ == "__main__":
    run_server()
