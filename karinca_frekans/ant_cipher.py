"""
6×8 Karınca Kolonisi Matris Şifreleme ve ACO Feromon Simülasyonu Modülü.

Matematiksel Model:
    - Türk alfabesindeki 29 harf + X, Q, W + 0..9 rakamları (42 karakter) ve
      matrisin 1'e-1 tersinir (bijektif) olması için son 6 hücreye yerleştirilen
      benzersiz semboller (' ', '.', ',', '!', '?', '-') ile tam 48 benzersiz
      karakterlik 6×8 matris oluşturulur.
    - Her karakter c_i (satır r_i, sütun s_i), anahtar kelimenin karşılık gelen
      harfinin koordinat toplamı (Δ_k = r_k + s_k) ve varsa algılanan ses
      frekansından türetilen akustik feromon kayması (Δ_f) kadar modüler
      aritmetikle kaydırılır:
          r'_i = ((r_i + Δ_k + Δ_f_satir - 1) mod 6) + 1
          s'_i = ((s_i + Δ_k + Δ_f_sutun - 1) mod 8) + 1
    - Çözümleme bu işlemin birebir tersidir ve 48 hücrenin tamamı benzersiz
      olduğu için %100 veri kayıpsız geri dönüş garanti edilir.
    - Ayrıca gerçek Karınca Koloni Optimizasyonu (ACO) kurallarıyla (feromon
      bırakma + buharlaşma ρ + olasılıksal geçiş α, β) 6×8 matris üzerinde
      feromon yoğunluk haritası hesaplanır.

Destek ve Kaynak Beyanı (TÜBİTAK Şeffaflık Bildirimi):
    Bu modül, yapay zeka asistanı (Google Antigravity / Gemini) desteğinden
    yararlanılarak geliştirilmiştir. 6×8 matris şifreleme fikri TÜBİTAK proje
    taslağından alınmış; veri kaybını önleyen 48 karakterlik bijektif matris
    düzeltmesi, akustik frekans modülasyonu ve ACO feromon simülasyonu eklenmiştir.
"""

from __future__ import annotations

import hashlib
import math
import random
from dataclasses import asdict, dataclass

from .freq_matrix import is_prime

ROWS: int = 6
COLS: int = 8

# 48 benzersiz karakterlik 6x8 matris:
# İlk 42 hücre rapordaki Tablo 1 ile birebir aynıdır; son 6 hücre veri kaybını
# tamamen ortadan kaldırmak için benzersiz boşluk ve noktalama karakterleridir.
ANT_MATRIX: tuple[tuple[str, ...], ...] = (
    ("A", "B", "C", "Ç", "D", "E", "F", "G"),
    ("Ğ", "H", "I", "İ", "J", "K", "L", "M"),
    ("N", "O", "Ö", "P", "R", "S", "Ş", "T"),
    ("U", "Ü", "V", "Y", "Z", "X", "W", "Q"),
    ("0", "1", "2", "3", "4", "5", "6", "7"),
    ("8", "9", " ", ".", ",", "!", "?", "-"),
)

_CHAR_TO_COORD: dict[str, tuple[int, int]] = {
    ch: (r + 1, c + 1)
    for r, row in enumerate(ANT_MATRIX)
    for c, ch in enumerate(row)
}

_TR_UPPER_MAP = str.maketrans(
    {
        "i": "İ",
        "ı": "I",
        "ğ": "Ğ",
        "ü": "Ü",
        "ş": "Ş",
        "ö": "Ö",
        "ç": "Ç",
    }
)


def turkish_upper(text: str) -> str:
    """Türkçe büyük harf kurallarına (i->İ, ı->I) uygun büyük harfe çevirir."""
    return text.translate(_TR_UPPER_MAP).upper()


def sanitize_text(text: str) -> str:
    """Metni Türkçe büyük harfe çevirir ve matriste olmayan karakterleri ayıklar."""
    upper = turkish_upper(text)
    return "".join(ch for ch in upper if ch in _CHAR_TO_COORD)


def get_coordinates(char: str) -> tuple[int, int] | None:
    """Bir karakterin 6×8 matristeki 1-tabanlı (satır, sütun) koordinatını döndürür."""
    return _CHAR_TO_COORD.get(char)


def get_char(row: int, col: int) -> str:
    """1-tabanlı (satır, sütun) koordinatındaki karakteri döndürür."""
    return ANT_MATRIX[row - 1][col - 1]


def display_char(char: str) -> str:
    """Boşluk karakterini tabloda görünür yapmak için okunaklı etiket döndürür."""
    return "␣" if char == " " else char


def compute_frequency_shift(freq_hz: float | None, step_index: int) -> tuple[int, int]:
    """
    Algılanan ses frekansından (Hz) deterministik akustik karınca kayması üretir.

    Frekansın tam sayı kısmı (f_int) ve asal olup olmaması (asallık katsayısı)
    her adımda satır ve sütun kaymasını farklılaştırarak frekans analizi
    saldırılarına karşı direnci artırır.
    """
    if freq_hz is None or freq_hz <= 0:
        return 0, 0
    freq_int = int(round(freq_hz))
    prime_bonus = 3 if is_prime(int(freq_hz)) else 1
    row_mod = (freq_int + step_index * prime_bonus) % ROWS
    col_mod = (freq_int * prime_bonus + step_index * 2) % COLS
    return row_mod, col_mod


@dataclass(frozen=True)
class CipherStep:
    """Tek bir karakterin şifreleme/çözme adımının matematiksel dökümü."""

    index: int
    source_char: str
    source_display: str
    source_coord: tuple[int, int]
    key_char: str
    key_coord: tuple[int, int]
    key_shift: int
    freq_row_shift: int
    freq_col_shift: int
    total_row_shift: int
    total_col_shift: int
    target_coord: tuple[int, int]
    target_char: str
    target_display: str
    row_formula: str
    col_formula: str

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class CipherResult:
    """Şifreleme veya çözümleme işleminin tam çıktısı ve adım tablosu."""

    operation: str  # "encrypt" veya "decrypt"
    input_text: str
    output_text: str
    keyword: str
    freq_hz: float | None
    steps: list[CipherStep]
    path_coords: list[tuple[int, int]]
    path_hash: str

    def to_dict(self) -> dict:
        return {
            "operation": self.operation,
            "input_text": self.input_text,
            "output_text": self.output_text,
            "keyword": self.keyword,
            "freq_hz": self.freq_hz,
            "steps": [s.to_dict() for s in self.steps],
            "path_coords": [list(c) for c in self.path_coords],
            "path_hash": self.path_hash,
        }


def _compute_path_hash(coords: list[tuple[int, int]]) -> str:
    joined = "|".join(f"{r},{c}" for r, c in coords)
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()[:16]


def encrypt(message: str, keyword: str, freq_hz: float | None = None) -> CipherResult:
    """
    Mesajı 6×8 Karınca Kolonisi Matrisi ve (isteğe bağlı) ses frekansı
    modülasyonu ile %100 tersinir şekilde şifreler.

    Matris dışındaki nadir özel semboller (ör. '@', ':', '(') veri kaybı
    olmaması için konumları korunarak aktarılır.
    """
    upper_msg = turkish_upper(message)
    clean_key = sanitize_text(keyword)
    if not upper_msg.strip():
        raise ValueError("Şifrelenecek mesaj boş olamaz.")
    if not clean_key:
        raise ValueError("Anahtar kelime en az bir harf veya rakam içermelidir.")

    steps: list[CipherStep] = []
    encrypted_chars: list[str] = []
    path_coords: list[tuple[int, int]] = []
    key_len = len(clean_key)
    key_pos = 0

    for ch in upper_msg:
        if ch not in _CHAR_TO_COORD:
            encrypted_chars.append(ch)
            continue

        src_r, src_c = _CHAR_TO_COORD[ch]
        k_ch = clean_key[key_pos % key_len]
        k_r, k_c = _CHAR_TO_COORD[k_ch]
        base_shift = k_r + k_c
        f_r, f_c = compute_frequency_shift(freq_hz, key_pos)

        tot_r = base_shift + f_r
        tot_c = base_shift + f_c

        new_r = ((src_r + tot_r - 1) % ROWS) + 1
        new_c = ((src_c + tot_c - 1) % COLS) + 1
        enc_ch = get_char(new_r, new_c)

        encrypted_chars.append(enc_ch)
        path_coords.append((new_r, new_c))

        row_expr = f"(({src_r} + {base_shift}" + (f" + {f_r}" if f_r else "") + f" - 1) mod {ROWS}) + 1 = {new_r}"
        col_expr = f"(({src_c} + {base_shift}" + (f" + {f_c}" if f_c else "") + f" - 1) mod {COLS}) + 1 = {new_c}"

        key_pos += 1
        steps.append(
            CipherStep(
                index=key_pos,
                source_char=ch,
                source_display=display_char(ch),
                source_coord=(src_r, src_c),
                key_char=k_ch,
                key_coord=(k_r, k_c),
                key_shift=base_shift,
                freq_row_shift=f_r,
                freq_col_shift=f_c,
                total_row_shift=tot_r,
                total_col_shift=tot_c,
                target_coord=(new_r, new_c),
                target_char=enc_ch,
                target_display=display_char(enc_ch),
                row_formula=row_expr,
                col_formula=col_expr,
            )
        )

    return CipherResult(
        operation="encrypt",
        input_text=upper_msg,
        output_text="".join(encrypted_chars),
        keyword=clean_key,
        freq_hz=freq_hz,
        steps=steps,
        path_coords=path_coords,
        path_hash=_compute_path_hash(path_coords),
    )


def decrypt(ciphertext: str, keyword: str, freq_hz: float | None = None) -> CipherResult:
    """
    6×8 Karınca Kolonisi Matrisi ile şifrelenmiş metni aynı anahtar kelime ve
    ses frekansı kullanarak birebir geri çözer.
    """
    upper_cipher = turkish_upper(ciphertext)
    clean_key = sanitize_text(keyword)
    if not upper_cipher.strip():
        raise ValueError("Çözülecek şifreli metin boş olamaz.")
    if not clean_key:
        raise ValueError("Anahtar kelime en az bir harf veya rakam içermelidir.")

    steps: list[CipherStep] = []
    decrypted_chars: list[str] = []
    path_coords: list[tuple[int, int]] = []
    key_len = len(clean_key)
    key_pos = 0

    for ch in upper_cipher:
        if ch not in _CHAR_TO_COORD:
            decrypted_chars.append(ch)
            continue

        src_r, src_c = _CHAR_TO_COORD[ch]
        k_ch = clean_key[key_pos % key_len]
        k_r, k_c = _CHAR_TO_COORD[k_ch]
        base_shift = k_r + k_c
        f_r, f_c = compute_frequency_shift(freq_hz, key_pos)

        tot_r = base_shift + f_r
        tot_c = base_shift + f_c

        orig_r = ((src_r - tot_r - 1) % ROWS) + 1
        orig_c = ((src_c - tot_c - 1) % COLS) + 1
        orig_ch = get_char(orig_r, orig_c)

        decrypted_chars.append(orig_ch)
        path_coords.append((src_r, src_c))

        row_expr = f"(({src_r} - {base_shift}" + (f" - {f_r}" if f_r else "") + f" - 1) mod {ROWS}) + 1 = {orig_r}"
        col_expr = f"(({src_c} - {base_shift}" + (f" - {f_c}" if f_c else "") + f" - 1) mod {COLS}) + 1 = {orig_c}"

        key_pos += 1
        steps.append(
            CipherStep(
                index=key_pos,
                source_char=ch,
                source_display=display_char(ch),
                source_coord=(src_r, src_c),
                key_char=k_ch,
                key_coord=(k_r, k_c),
                key_shift=base_shift,
                freq_row_shift=f_r,
                freq_col_shift=f_c,
                total_row_shift=tot_r,
                total_col_shift=tot_c,
                target_coord=(orig_r, orig_c),
                target_char=orig_ch,
                target_display=display_char(orig_ch),
                row_formula=row_expr,
                col_formula=col_expr,
            )
        )

    return CipherResult(
        operation="decrypt",
        input_text=upper_cipher,
        output_text="".join(decrypted_chars),
        keyword=clean_key,
        freq_hz=freq_hz,
        steps=steps,
        path_coords=path_coords,
        path_hash=_compute_path_hash(path_coords),
    )


def simulate_aco_pheromone(
    path_coords: list[tuple[int, int]],
    keyword: str,
    freq_hz: float | None = None,
    n_ants: int = 16,
    iterations: int = 20,
    evaporation: float = 0.25,
    alpha: float = 1.0,
    beta: float = 2.0,
) -> dict:
    """
    6×8 matris üzerinde Karınca Koloni Optimizasyonu (ACO) feromon simülasyonu çalıştırır.

    Şifreli harflerin matris üzerindeki hedeflerini ziyaret eden sanal karıncalar,
    feromon yoğunluğu τ ve ters mesafe sezgisi η = 1/(1 + d) ile yollar keşfeder.
    Sonuç olarak 6×8 feromon yoğunluk haritası ve iterasyon yakınsama verisi döner.
    """
    unique_targets: list[tuple[int, int]] = []
    for coord in path_coords:
        if coord not in unique_targets:
            unique_targets.append(coord)

    pheromone = [[0.15 for _ in range(COLS)] for _ in range(ROWS)]
    if len(unique_targets) <= 1:
        for r, c in unique_targets:
            pheromone[r - 1][c - 1] = 1.0
        return {
            "pheromone_grid": pheromone,
            "best_path": [list(c) for c in unique_targets],
            "best_length": 0.0,
            "convergence": [0.0],
            "n_ants": n_ants,
            "iterations": 1,
        }

    seed_str = f"{keyword}:{round(freq_hz, 2) if freq_hz else 0}:{len(unique_targets)}"
    seed = int(hashlib.sha256(seed_str.encode("utf-8")).hexdigest()[:8], 16)
    rng = random.Random(seed)

    n_nodes = len(unique_targets)
    # Düğümler arası Öklid mesafesi ve başlangıç kenar feromonu
    dist = [[0.0] * n_nodes for _ in range(n_nodes)]
    edge_tau = [[1.0] * n_nodes for _ in range(n_nodes)]
    for i in range(n_nodes):
        for j in range(n_nodes):
            if i != j:
                dr = unique_targets[i][0] - unique_targets[j][0]
                dc = unique_targets[i][1] - unique_targets[j][1]
                dist[i][j] = math.hypot(dr, dc)

    best_tour: list[int] = list(range(n_nodes))
    best_len = float("inf")
    convergence: list[float] = []

    for _ in range(iterations):
        ant_tours: list[tuple[list[int], float]] = []
        for _ in range(n_ants):
            current = 0
            visited = {0}
            tour = [0]
            total_d = 0.0
            while len(tour) < n_nodes:
                candidates = [idx for idx in range(n_nodes) if idx not in visited]
                weights = []
                for nxt in candidates:
                    tau = edge_tau[current][nxt] ** alpha
                    eta = (1.0 / (dist[current][nxt] + 0.1)) ** beta
                    weights.append(tau * eta)
                w_sum = sum(weights)
                pick = rng.uniform(0.0, w_sum)
                acc = 0.0
                chosen = candidates[-1]
                for cand, w in zip(candidates, weights):
                    acc += w
                    if acc >= pick:
                        chosen = cand
                        break
                total_d += dist[current][chosen]
                tour.append(chosen)
                visited.add(chosen)
                current = chosen
            ant_tours.append((tour, total_d))
            if total_d < best_len:
                best_len = total_d
                best_tour = tour

        # Buharlaşma
        for i in range(n_nodes):
            for j in range(n_nodes):
                edge_tau[i][j] = max(0.05, edge_tau[i][j] * (1.0 - evaporation))
        # Feromon bırakma
        for tour, length in ant_tours:
            deposit = 1.0 / max(length, 0.5)
            for a, b in zip(tour, tour[1:]):
                edge_tau[a][b] += deposit
                edge_tau[b][a] += deposit

        convergence.append(round(best_len, 3))

    # Hücre bazlı feromon yoğunluğu haritası (0..1 normalize)
    for idx, (r, c) in enumerate(unique_targets):
        inflow = sum(edge_tau[idx][j] for j in range(n_nodes) if j != idx)
        pheromone[r - 1][c - 1] += inflow

    # Şifreli yolun ardışık geçişlerinde ara hücrelere iz yayılımı
    for (r1, c1), (r2, c2) in zip(path_coords, path_coords[1:]):
        steps_line = max(abs(r2 - r1), abs(c2 - c1), 1)
        for s in range(steps_line + 1):
            rr = int(round(r1 + (r2 - r1) * s / steps_line)) - 1
            cc = int(round(c1 + (c2 - c1) * s / steps_line)) - 1
            pheromone[rr][cc] += 0.45

    max_p = max(max(row) for row in pheromone) or 1.0
    norm_grid = [[round(val / max_p, 4) for val in row] for row in pheromone]
    best_coords = [list(unique_targets[i]) for i in best_tour]

    return {
        "pheromone_grid": norm_grid,
        "best_path": best_coords,
        "best_length": round(best_len, 3),
        "convergence": convergence,
        "n_ants": n_ants,
        "iterations": iterations,
    }
