"""
10×10 Eşit Aralıklı ve Çoklu Harmonik Ses Frekansı Asal Sayı Matrisi Modülü.

Matematiksel Temel:
    - Mod 1 ('midi100'): Eşit aralıklı (12-TET) sistemde A4 = 440 Hz referansıyla
      MIDI 12 (Do0) ile MIDI 111 (Re#8) arasındaki 100 nota frekansı:
          f(m) = A4 * 2^((m - 69) / 12)
      Her nota birden fazla oktav frekansıyla 10×10 matrise dizilir.
    - Mod 2 ('harmonics'): 10 temel notanın her biri için 10 harmonik frekans
      (f, 2f, 3f, ..., 10f) hesaplanarak 10×10 çoklu frekans matrisi oluşturulur.
    - Renklendirme Kuralı: Her hücredeki frekansın tam sayı kısmı (int(f))
      asal sayı ise BEYAZ, asal değil ise SİYAH olarak kodlanır.

Destek ve Kaynak Beyanı (TÜBİTAK Şeffaflık Bildirimi):
    Bu modül, yapay zeka asistanı (Google Antigravity / Gemini) desteğinden
    yararlanılarak geliştirilmiştir. 10×10 asal frekans matrisi yaklaşımı proje
    ekibinin ön çalışmasındaki tasarımdan uyarlanmıştır.
"""

from __future__ import annotations

import csv
import hashlib
import io
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable

import matplotlib

matplotlib.use("Agg")
import matplotlib.patches as patches
import matplotlib.pyplot as plt

A4_HZ: float = 440.0
MIDI_START: int = 12
MIDI_COUNT: int = 100
GRID_ROWS: int = 10
GRID_COLS: int = 10

# Harmonik modda kullanılan 10 temel nota (MIDI 36..45: Do2..La2)
HARMONIC_BASE_MIDIS: tuple[int, ...] = (36, 38, 40, 41, 43, 45, 47, 48, 50, 52)

NOTE_NAMES_TR: tuple[str, ...] = (
    "Do", "Do#", "Re", "Re#", "Mi", "Fa",
    "Fa#", "Sol", "Sol#", "La", "La#", "Si",
)
NOTE_NAMES_INTL: tuple[str, ...] = (
    "C", "C#", "D", "D#", "E", "F",
    "F#", "G", "G#", "A", "A#", "B",
)


def is_prime(n: int) -> bool:
    """Pozitif tam sayı n'nin asal olup olmadığını deterministik olarak belirler."""
    if n < 2:
        return False
    if n in (2, 3):
        return True
    if n % 2 == 0 or n % 3 == 0:
        return False
    limit = math.isqrt(n)
    k = 5
    while k <= limit:
        if n % k == 0 or n % (k + 2) == 0:
            return False
        k += 6
    return True


def midi_to_hz(midi: float, a4_hz: float = A4_HZ) -> float:
    """MIDI nota numarasını eşit aralıklı sistemde Hz cinsinden frekansa çevirir."""
    return float(a4_hz * (2.0 ** ((midi - 69.0) / 12.0)))


def hz_to_midi(hz: float, a4_hz: float = A4_HZ) -> float:
    """Frekansı (Hz) sürekli MIDI nota değerine çevirir."""
    if hz <= 0:
        raise ValueError("Frekans pozitif olmalıdır.")
    return float(69.0 + 12.0 * math.log2(hz / a4_hz))


def cents_between(hz_a: float, hz_b: float) -> float:
    """İki frekans arasındaki farkı sent (1 yarım ton = 100 sent) cinsinden döndürür."""
    if hz_a <= 0 or hz_b <= 0:
        raise ValueError("Sent hesabı için her iki frekans da pozitif olmalıdır.")
    return float(1200.0 * math.log2(hz_a / hz_b))


def midi_to_note_names(midi: int) -> tuple[str, str]:
    """Tam sayı MIDI değerini (Türkçe ad, Uluslararası ad) ikilisine çevirir."""
    pitch_class = midi % 12
    octave = (midi // 12) - 1
    return (
        f"{NOTE_NAMES_TR[pitch_class]}{octave}",
        f"{NOTE_NAMES_INTL[pitch_class]}{octave}",
    )


def describe_frequency(hz: float, a4_hz: float = A4_HZ) -> dict:
    """Herhangi bir frekansın (Hz) nota, MIDI, sent sapması ve asallık bilgisini hesaplar."""
    midi_exact = hz_to_midi(hz, a4_hz=a4_hz)
    midi_nearest = int(round(midi_exact))
    ref_hz = midi_to_hz(midi_nearest, a4_hz=a4_hz)
    cents_offset = cents_between(hz, ref_hz)
    note_tr, note_intl = midi_to_note_names(midi_nearest)
    freq_int = int(hz)
    prime_flag = is_prime(freq_int)

    matrix_row: int | None = None
    matrix_col: int | None = None
    if MIDI_START <= midi_nearest < MIDI_START + MIDI_COUNT:
        idx = midi_nearest - MIDI_START
        matrix_row = (idx // GRID_COLS) + 1
        matrix_col = (idx % GRID_COLS) + 1

    return {
        "hz": float(hz),
        "hz_repr": repr(float(hz)),
        "midi_exact": round(midi_exact, 4),
        "midi": midi_nearest,
        "note_tr": note_tr,
        "note_intl": note_intl,
        "ref_hz": ref_hz,
        "cents_offset": round(cents_offset, 2),
        "freq_int": freq_int,
        "is_prime": prime_flag,
        "color": "white" if prime_flag else "black",
        "matrix_coord": [matrix_row, matrix_col] if matrix_row is not None else None,
    }


@dataclass(frozen=True)
class FrequencyCell:
    """10×10 Asal Frekans Matrisindeki tek bir nota/frekans hücresi."""

    row: int
    col: int
    midi: int
    note_tr: str
    note_intl: str
    hz: float
    hz_repr: str
    freq_int: int
    is_prime: bool
    color: str  # "white" (asal) veya "black" (asal değil)
    harmonic: int = 1
    label: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def build_frequency_matrix(
    mode: str = "midi100",
    a4_hz: float = A4_HZ,
) -> list[list[FrequencyCell]]:
    """
    10×10 asal frekans matrisini üretir.

    mode:
        - 'midi100': MIDI 12–111 arası 100 eşit aralıklı nota frekansı.
        - 'harmonics': 10 temel notanın 1..10. harmonik çoklu frekansları.
    """
    grid: list[list[FrequencyCell]] = []
    if mode == "harmonics":
        for r, base_midi in enumerate(HARMONIC_BASE_MIDIS):
            base_hz = midi_to_hz(base_midi, a4_hz=a4_hz)
            base_tr, base_intl = midi_to_note_names(base_midi)
            row_cells: list[FrequencyCell] = []
            for c in range(GRID_COLS):
                k = c + 1
                hz = float(base_hz * k)
                midi_est = int(round(hz_to_midi(hz, a4_hz=a4_hz)))
                freq_int = int(hz)
                prime_flag = is_prime(freq_int)
                row_cells.append(
                    FrequencyCell(
                        row=r + 1,
                        col=c + 1,
                        midi=midi_est,
                        note_tr=f"{base_tr}×{k}",
                        note_intl=f"{base_intl}x{k}",
                        hz=hz,
                        hz_repr=repr(hz),
                        freq_int=freq_int,
                        is_prime=prime_flag,
                        color="white" if prime_flag else "black",
                        harmonic=k,
                        label=f"{base_tr} ({k}. harmonik)",
                    )
                )
            grid.append(row_cells)
        return grid

    # Varsayılan: 'midi100' (MIDI 12..111)
    for r in range(GRID_ROWS):
        row_cells = []
        for c in range(GRID_COLS):
            midi = MIDI_START + r * GRID_COLS + c
            hz = midi_to_hz(midi, a4_hz=a4_hz)
            note_tr, note_intl = midi_to_note_names(midi)
            freq_int = int(hz)
            prime_flag = is_prime(freq_int)
            row_cells.append(
                FrequencyCell(
                    row=r + 1,
                    col=c + 1,
                    midi=midi,
                    note_tr=note_tr,
                    note_intl=note_intl,
                    hz=hz,
                    hz_repr=repr(hz),
                    freq_int=freq_int,
                    is_prime=prime_flag,
                    color="white" if prime_flag else "black",
                    harmonic=1,
                    label=f"{note_tr} (MIDI {midi})",
                )
            )
        grid.append(row_cells)
    return grid


def get_cell_by_midi(midi: int, a4_hz: float = A4_HZ) -> FrequencyCell:
    """Verilen MIDI numarasına (12..111) karşılık gelen matris hücresini döndürür."""
    if not (MIDI_START <= midi < MIDI_START + MIDI_COUNT):
        raise ValueError(f"MIDI değeri {MIDI_START}..{MIDI_START + MIDI_COUNT - 1} aralığında olmalıdır.")
    idx = midi - MIDI_START
    grid = build_frequency_matrix(mode="midi100", a4_hz=a4_hz)
    return grid[idx // GRID_COLS][idx % GRID_COLS]


def compute_matrix_prime_signature(grid: list[list[FrequencyCell]]) -> tuple[str, str]:
    """10×10 matrisin 100 bitlik asal desenini (1=Beyaz/Asal, 0=Siyah) ve SHA-256 özetini döner."""
    bits = "".join("1" if cell.is_prime else "0" for row in grid for cell in row)
    digest = hashlib.sha256(bits.encode("ascii")).hexdigest()[:16]
    return bits, digest


def matrix_summary(mode: str = "midi100", a4_hz: float = A4_HZ) -> dict:
    """API ve arayüz için 10×10 matris verisini, 100 bitlik asal desenini ve istatistikleri döndürür."""
    norm_mode = "harmonics" if mode == "harmonics" else "midi100"
    grid = build_frequency_matrix(mode=norm_mode, a4_hz=a4_hz)
    flat = [cell for row in grid for cell in row]
    prime_count = sum(1 for cell in flat if cell.is_prime)
    bits, digest = compute_matrix_prime_signature(grid)
    return {
        "mode": norm_mode,
        "rows": GRID_ROWS,
        "cols": GRID_COLS,
        "midi_start": MIDI_START,
        "midi_end": MIDI_START + MIDI_COUNT - 1,
        "a4_hz": float(a4_hz),
        "prime_count": prime_count,
        "composite_count": len(flat) - prime_count,
        "prime_bitmask": bits,
        "prime_matrix_hash": digest,
        "rule": "Frekansın tam sayı kısmı (int(Hz)) asal ise BEYAZ, asal değil ise SİYAH.",
        "grid": [[cell.to_dict() for cell in row] for row in grid],
    }


def export_matrix_csv(
    cells: Iterable[FrequencyCell] | None = None,
    mode: str = "midi100",
    a4_hz: float = A4_HZ,
) -> str:
    """10×10 asal frekans matrisini CSV metni olarak dışa aktarır."""
    if cells is None:
        cells = [cell for row in build_frequency_matrix(mode=mode, a4_hz=a4_hz) for cell in row]
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        ["satir", "sutun", "midi", "nota_tr", "nota_intl", "harmonik", "frekans_hz_repr", "tam_kisim", "asal_mi", "renk"]
    )
    for cell in cells:
        writer.writerow(
            [
                cell.row,
                cell.col,
                cell.midi,
                cell.note_tr,
                cell.note_intl,
                cell.harmonic,
                cell.hz_repr,
                cell.freq_int,
                "evet" if cell.is_prime else "hayir",
                "beyaz" if cell.is_prime else "siyah",
            ]
        )
    return buf.getvalue()


def export_matrix_svg(
    cell_size: int = 66,
    pad: int = 24,
    mode: str = "midi100",
    a4_hz: float = A4_HZ,
) -> str:
    """10×10 siyah-beyaz asal frekans matrisini baskıya hazır vektörel SVG olarak üretir."""
    grid = build_frequency_matrix(mode=mode, a4_hz=a4_hz)
    bits, digest = compute_matrix_prime_signature(grid)
    prime_cnt = bits.count("1")
    title = (
        f"10x10 Çoklu Harmonik Asal Frekans Matrisi (Asal: Beyaz [{prime_cnt}], Asal Değil: Siyah [{100 - prime_cnt}])"
        if mode == "harmonics"
        else f"10x10 Nota Frekansları Asal Matrisi (MIDI 12–111 | Asal: Beyaz [{prime_cnt}], Asal Değil: Siyah [{100 - prime_cnt}])"
    )
    width = pad * 2 + GRID_COLS * cell_size
    height = pad * 2 + GRID_ROWS * cell_size + 56
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '  <rect width="100%" height="100%" fill="#10141b"/>',
        f'  <text x="{pad}" y="28" fill="#ffffff" font-family="Segoe UI, sans-serif" font-size="14.5" font-weight="700">{title}</text>',
        f'  <text x="{pad}" y="46" fill="#c5ccd6" font-family="Consolas, monospace" font-size="11">A4={a4_hz:.1f} Hz | Desen İzi: {digest}</text>',
    ]
    top_offset = 54
    for r, row in enumerate(grid):
        for c, cell in enumerate(row):
            x = pad + c * cell_size
            y = top_offset + pad // 2 + r * cell_size
            # Asal -> saf beyaz, asal değil -> saf siyah
            fill = "#ffffff" if cell.is_prime else "#08090c"
            stroke = "#c4893a" if cell.is_prime else "#3a4252"
            text_main = "#08090c" if cell.is_prime else "#f2f4f8"
            text_sub = "#3b3b3b" if cell.is_prime else "#a0aab8"
            lines.append(
                f'  <rect x="{x}" y="{y}" width="{cell_size - 4}" height="{cell_size - 4}" '
                f'rx="5" fill="{fill}" stroke="{stroke}" stroke-width="1.3"/>'
            )
            lines.append(
                f'  <text x="{x + (cell_size - 4) / 2:.1f}" y="{y + 23}" text-anchor="middle" '
                f'fill="{text_main}" font-family="Segoe UI, sans-serif" font-size="11.5" font-weight="700">{cell.note_tr}</text>'
            )
            lines.append(
                f'  <text x="{x + (cell_size - 4) / 2:.1f}" y="{y + 40}" text-anchor="middle" '
                f'fill="{text_sub}" font-family="Consolas, monospace" font-size="10">{cell.freq_int} Hz</text>'
            )
            lines.append(
                f'  <text x="{x + (cell_size - 4) / 2:.1f}" y="{y + 54}" text-anchor="middle" '
                f'fill="{text_sub}" font-family="Consolas, monospace" font-size="8.5">'
                f'{"ASAL" if cell.is_prime else f"M{cell.midi}"}</text>'
            )
    lines.append("</svg>")
    return "\n".join(lines)


def render_freq_matrix_png(
    mode: str = "midi100",
    a4_hz: float = A4_HZ,
    highlight_coords: list[tuple[int, int]] | None = None,
) -> bytes:
    """10×10 Siyah-Beyaz Asal Frekans Matrisini sade ve yüksek çözünürlüklü PNG olarak çizer."""
    grid = build_frequency_matrix(mode=mode, a4_hz=a4_hz)
    bits, _ = compute_matrix_prime_signature(grid)
    prime_cnt = bits.count("1")
    hl_set = set(highlight_coords or [])

    fig, ax = plt.subplots(figsize=(10.0, 10.4), dpi=170)
    fig.patch.set_facecolor("#ffffff")
    ax.set_facecolor("#ffffff")

    for r in range(GRID_ROWS):
        for c in range(GRID_COLS):
            cell = grid[r][c]
            y_pos = GRID_ROWS - 1 - r
            is_hl = (r + 1, c + 1) in hl_set
            facecolor = "#ffffff" if cell.is_prime else "#181818"
            edgecolor = "#e85a2a" if is_hl else "#dcdcdc"
            lw = 2.4 if is_hl else 0.9

            rect = patches.Rectangle(
                (c + 0.03, y_pos + 0.03),
                0.94,
                0.94,
                facecolor=facecolor,
                edgecolor=edgecolor,
                linewidth=lw,
            )
            ax.add_patch(rect)

            main_color = "#181818" if cell.is_prime else "#f5f5f5"
            sub_color = "#666666" if cell.is_prime else "#9e9e9e"
            ax.text(
                c + 0.50,
                y_pos + 0.64,
                cell.note_tr,
                ha="center",
                va="center",
                fontsize=9.5,
                fontweight="bold",
                color=main_color,
            )
            ax.text(
                c + 0.50,
                y_pos + 0.36,
                f"{cell.freq_int} Hz",
                ha="center",
                va="center",
                fontsize=8.0,
                color=sub_color,
            )
            if cell.is_prime:
                ax.scatter([c + 0.84], [y_pos + 0.84], s=14, color="#e85a2a", zorder=4)

    ax.set_xlim(0, GRID_COLS)
    ax.set_ylim(0, GRID_ROWS)
    ax.set_aspect("equal")
    ax.axis("off")

    subtitle = "10×10 HARMONİK FREKANSLAR" if mode == "harmonics" else "100 NOTA FREKANSI"
    ax.set_title(
        f"10×10 ASAL FREKANS MATRİSİ  ·  {subtitle}\n"
        f"Asal: Beyaz ({prime_cnt})   |   Diğer: Siyah ({100 - prime_cnt})",
        color="#181818",
        fontsize=11.5,
        fontweight="bold",
        pad=14,
    )

    buf = io.BytesIO()
    plt.tight_layout()
    fig.savefig(buf, format="png", facecolor=fig.get_facecolor())
    plt.close(fig)
    return buf.getvalue()


def save_matrix_artifacts(
    out_dir: Path,
    mode: str = "midi100",
    a4_hz: float = A4_HZ,
) -> tuple[Path, Path, Path]:
    """CSV, SVG ve PNG 10×10 asal frekans matrisi dosyalarını verilen klasöre kaydeder."""
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path = out_dir / "asal_frekans_matrisi_10x10.csv"
    svg_path = out_dir / "asal_frekans_matrisi_10x10.svg"
    png_path = out_dir / "asal_frekans_matrisi_10x10.png"
    csv_path.write_text(export_matrix_csv(mode=mode, a4_hz=a4_hz), encoding="utf-8")
    svg_path.write_text(export_matrix_svg(mode=mode, a4_hz=a4_hz), encoding="utf-8")
    png_path.write_bytes(render_freq_matrix_png(mode=mode, a4_hz=a4_hz))
    return csv_path, svg_path, png_path
