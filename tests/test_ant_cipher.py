"""
6×8 Karınca Kolonisi Matris Şifreleme ve ACO Feromon Simülasyonu Birim Testleri.

Destek ve Kaynak Beyanı (TÜBİTAK Şeffaflık Bildirimi):
    Bu test modülü, yapay zeka asistanı (Google Antigravity / Gemini) desteğiyle
    geliştirilmiştir.
"""

from karinca_frekans.ant_cipher import (
    ANT_MATRIX,
    decrypt,
    encrypt,
    get_coordinates,
    sanitize_text,
    simulate_aco_pheromone,
)


def test_matrix_has_48_unique_characters():
    flat = [ch for row in ANT_MATRIX for ch in row]
    assert len(flat) == 48
    assert len(set(flat)) == 48, "Matris tam olarak 48 benzersiz karakter içermelidir."


def test_pdf_example_roundtrip_exact():
    # TÜBİTAK raporundaki örnek mesaj ve anahtar
    msg = "KRİPTOLOJİ2025"
    key = "KRİPTOKARINCA"
    enc = encrypt(msg, key, freq_hz=None)
    dec = decrypt(enc.output_text, key, freq_hz=None)
    assert dec.output_text == msg
    assert len(enc.steps) == len(msg)
    # İlk harf K(2,6) + K(8 kaydırma) -> (4,6) = X (PDF Sayfa 7)
    assert enc.steps[0].target_coord == (4, 6)
    assert enc.steps[0].target_char == "X"


def test_all_48_characters_bijective_with_frequency():
    all_chars = "".join(ch for row in ANT_MATRIX for ch in row)
    key = "TÜBİTAK2026"
    for hz in (None, 220.0, 440.0, 523.2511, 659.2551):
        enc = encrypt(all_chars, key, freq_hz=hz)
        dec = decrypt(enc.output_text, key, freq_hz=hz)
        assert dec.output_text == all_chars


def test_turkish_lowercase_normalization():
    assert sanitize_text("kriptoloji ıığüşöç") == "KRİPTOLOJİ IIGÜŞÖÇ".replace("G", "Ğ")
    assert get_coordinates("İ") == (2, 4)
    assert get_coordinates("I") == (2, 3)


def test_frequency_changes_ciphertext():
    msg = "MATEMATİK VE KARINCA!"
    key = "ANAHTAR"
    c1 = encrypt(msg, key, freq_hz=440.0).output_text
    c2 = encrypt(msg, key, freq_hz=523.2511).output_text
    assert c1 != c2


def test_aco_pheromone_simulation_valid():
    enc = encrypt("KRİPTOLOJİ2025", "KRİPTOKARINCA", freq_hz=440.0)
    aco = simulate_aco_pheromone(enc.path_coords, "KRİPTOKARINCA", freq_hz=440.0)
    grid = aco["pheromone_grid"]
    assert len(grid) == 6
    assert all(len(row) == 8 for row in grid)
    assert aco["best_length"] > 0
    assert len(aco["convergence"]) == aco["iterations"]
