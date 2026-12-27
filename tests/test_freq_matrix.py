"""
10×10 Asal Frekans Matrisi (MIDI 12–111) Birim Testleri.

Destek ve Kaynak Beyanı (TÜBİTAK Şeffaflık Bildirimi):
    Bu test modülü, yapay zeka asistanı (Google Antigravity / Gemini) desteğiyle
    geliştirilmiştir.
"""

from karinca_frekans.freq_matrix import (
    build_frequency_matrix,
    export_matrix_csv,
    export_matrix_svg,
    get_cell_by_midi,
    is_prime,
    render_freq_matrix_png,
)


def test_matrix_dimensions_and_midi_range():
    grid = build_frequency_matrix()
    assert len(grid) == 10
    assert all(len(row) == 10 for row in grid)
    assert grid[0][0].midi == 12
    assert grid[-1][-1].midi == 111


def test_a4_and_primality_coloring():
    a4 = get_cell_by_midi(69)
    assert a4.note_tr == "La4"
    assert a4.hz == 440.0
    assert a4.is_prime is False
    assert a4.color == "black"

    c5 = get_cell_by_midi(72)  # ~523.2511 Hz -> int = 523 (asal)
    assert c5.freq_int == 523
    assert is_prime(523) is True
    assert c5.is_prime is True
    assert c5.color == "white"


def test_csv_and_svg_exports():
    csv_text = export_matrix_csv()
    lines = [line for line in csv_text.strip().splitlines() if line]
    assert len(lines) == 101  # 1 başlık + 100 hücre

    svg_text = export_matrix_svg()
    assert svg_text.startswith("<svg")
    assert "La4" in svg_text

    png_bytes = render_freq_matrix_png(mode="midi100")
    assert png_bytes[:8] == b"\x89PNG\r\n\x1a\n"


def test_harmonics_mode_10x10_multiple_frequencies():
    grid = build_frequency_matrix(mode="harmonics")
    assert len(grid) == 10
    assert all(len(row) == 10 for row in grid)
    # Her satırda 1..10. harmonik artan sırada olmalı
    for row in grid:
        freqs = [cell.hz for cell in row]
        assert freqs == sorted(freqs)
        assert abs(row[1].hz - 2.0 * row[0].hz) < 1e-9
    png_bytes = render_freq_matrix_png(mode="harmonics")
    assert png_bytes[:8] == b"\x89PNG\r\n\x1a\n"
