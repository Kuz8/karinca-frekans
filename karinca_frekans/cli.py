"""
Karınca-Frekans Komut Satırı Arayüzü (Saf Python CLI).

Örnek Kullanımlar:
    python -m karinca_frekans serve
    python -m karinca_frekans seal --message "KRİPTOLOJİ2025" --keyword "KRİPTOKARINCA" --hz 440 --out cikti/
    python -m karinca_frekans decode-qr --image cikti/sifreli_qr.png --keyword "KRİPTOKARINCA"
    python -m karinca_frekans analyze-wav --file ornek.wav
    python -m karinca_frekans export-matrix --out cikti/

Destek ve Kaynak Beyanı (TÜBİTAK Şeffaflık Bildirimi):
    Bu modül, yapay zeka asistanı (Google Antigravity / Gemini) desteğinden
    yararlanılarak geliştirilmiştir.
"""

from __future__ import annotations

import argparse
import base64
import json
import sys
from pathlib import Path

from .ant_cipher import decrypt, encrypt, simulate_aco_pheromone
from .attribution import AI_ATTRIBUTION_TR
from .audio_pitch import DEFAULT_SAMPLE_RATE, analyze_audio, generate_tone, read_wav
from .freq_matrix import save_matrix_artifacts
from .qr_crypto import decode_qr_image_bytes, open_from_envelope, seal_to_qr
from .security import compare_security
from .server import run_server
from .visualize import render_ant_trail_png, render_secret_path_png, render_security_comparison_png


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(
        prog="karinca-frekans",
        description="TÜBİTAK Karınca Kolonisi + Ses Frekansı + Şifreli QR Kod Aracı",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_serve = sub.add_parser("serve", help="Yerel web arayüzünü başlatır")
    p_serve.add_argument("--host", default="127.0.0.1")
    p_serve.add_argument("--port", type=int, default=8000)

    p_seal = sub.add_parser("seal", help="Mesaj + ses frekansını şifreleyip QR ve karınca görselleri üretir")
    p_seal.add_argument("--message", default="MATEMATİK", help="Şifrelenecek gizli mesaj (varsayılan: MATEMATİK)")
    p_seal.add_argument("--keyword", required=True, help="Anahtar kelime")
    p_seal.add_argument("--hz", type=float, default=523.2511, help="Ses frekansı (Hz)")
    p_seal.add_argument("--bind-midi", action="store_true", help="Akustik nota kilidini etkinleştir")
    p_seal.add_argument("--out", default="cikti", help="Çıktı klasörü")

    p_dec = sub.add_parser("decode-qr", help="QR kod görselini okuyup şifreyi çözer")
    p_dec.add_argument("--image", required=True, help="QR PNG/JPG dosya yolu")
    p_dec.add_argument("--keyword", required=True, help="Anahtar kelime")
    p_dec.add_argument("--hz", type=float, default=None, help="Nota kilidi varsa eşleşen frekans (Hz)")

    p_wav = sub.add_parser("analyze-wav", help="WAV dosyasından ses frekansı ve nota algılar")
    p_wav.add_argument("--file", required=True, help="WAV dosya yolu")

    p_synth = sub.add_parser("synth-test", help="Sentetik sinüs notalarıyla algılama doğruluğunu sınar")
    p_synth.add_argument("--hz", type=float, nargs="+", default=[220.0, 440.0, 659.25])

    p_mat = sub.add_parser("export-matrix", help="10×10 Asal Frekans Matrisini CSV, SVG ve PNG olarak dışa aktarır")
    p_mat.add_argument("--mode", choices=["midi100", "harmonics"], default="midi100")
    p_mat.add_argument("--out", default="cikti")

    p_sec = sub.add_parser("compare", help="Sezar ve Karınca-Frekans güvenlik karşılaştırması yapar")
    p_sec.add_argument("--message", default="KRİPTOLOJİ2025")
    p_sec.add_argument("--keyword", default="KRİPTOKARINCA")
    p_sec.add_argument("--hz", type=float, default=440.0)
    p_sec.add_argument("--out", default="cikti")

    args = parser.parse_args(argv)

    if args.command == "serve":
        print(AI_ATTRIBUTION_TR)
        run_server(host=args.host, port=args.port)
        return 0

    if args.command == "seal":
        out_dir = Path(args.out)
        out_dir.mkdir(parents=True, exist_ok=True)
        pkg = seal_to_qr(args.message, args.keyword, args.hz, bind_midi_lock=args.bind_midi)
        res = encrypt(args.message, args.keyword, freq_hz=args.hz)
        aco = simulate_aco_pheromone(res.path_coords, args.keyword, freq_hz=args.hz)

        qr_path = out_dir / "sifreli_qr.png"
        qr_path.write_bytes(base64.b64decode(pkg.qr_png_base64))
        trail_path = out_dir / "karinca_yolu_6x8.png"
        trail_path.write_bytes(render_ant_trail_png(res, aco["pheromone_grid"]))
        secret_path = out_dir / "gizli_karinca_deseni.png"
        secret_path.write_bytes(render_secret_path_png(res))

        print(f"Şifreli Karınca Metni : {pkg.cipher_text}")
        print(f"Ses Frekansı          : {pkg.freq_hz:.4f} Hz ({pkg.note_tr}, MIDI {pkg.midi}, Asal={pkg.is_prime})")
        print(f"QR Zarfı              : {pkg.envelope}")
        print(f"Kaydedilen Dosyalar   : {qr_path}, {trail_path}, {secret_path}")
        return 0

    if args.command == "decode-qr":
        raw = Path(args.image).read_bytes()
        env = decode_qr_image_bytes(raw)
        opened = open_from_envelope(env, args.keyword, freq_hz_for_lock=args.hz)
        print(f"Çözülen Mesaj         : {opened.original_message}")
        print(f"Ses Frekansı          : {opened.freq_hz:.4f} Hz ({opened.note_tr}, MIDI {opened.midi}, Asal={opened.is_prime})")
        print(f"Bütünlük Doğrulaması  : {'GEÇTİ' if opened.integrity_verified else 'BAŞARISIZ'}")
        return 0

    if args.command == "analyze-wav":
        samples, sr = read_wav(args.file)
        res = analyze_audio(samples, sr)
        print(json.dumps(res.to_dict(), ensure_ascii=False, indent=2))
        return 0

    if args.command == "synth-test":
        for target in args.hz:
            tone = generate_tone(target, seconds=1.0, sample_rate=DEFAULT_SAMPLE_RATE, harmonics=True)
            res = analyze_audio(tone, DEFAULT_SAMPLE_RATE)
            print(
                f"Hedef={target:7.2f} Hz -> Ölçülen={res.hz or 0:8.3f} Hz | "
                f"Nota={res.note_tr} | Asal={res.is_prime} | Durum={res.fusion_status} | "
                f"YIN={res.yin_hz} | HPS={res.hps_hz}"
            )
        return 0

    if args.command == "export-matrix":
        csv_p, svg_p, png_p = save_matrix_artifacts(Path(args.out), mode=args.mode)
        print(f"Kaydedildi: {csv_p}, {svg_p} ve {png_p}")
        return 0

    if args.command == "compare":
        out_dir = Path(args.out)
        out_dir.mkdir(parents=True, exist_ok=True)
        rep = compare_security(args.message, args.keyword, args.hz)
        chart_path = out_dir / "guvenlik_karsilastirma.png"
        chart_path.write_bytes(render_security_comparison_png(rep))
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        print(f"Grafik kaydedildi: {chart_path}")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
