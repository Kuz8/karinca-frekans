# Karınca-Frekans — TÜBİTAK Matematik & Kriptoloji Projesi

> **Destek ve Kaynak Beyanı (TÜBİTAK Şeffaflık Bildirimi):**  
> Bu yazılım projesi, **yapay zeka asistanı (Google Antigravity / Gemini)** desteğinden yararlanılarak geliştirilmiştir. Her bir kaynak kod dosyasının üst bölümünde destek beyanı açıkça yer almaktadır. Ayrıntılı beyan ve kaynakça için [KAYNAKCA_VE_YZ_BEYANI.md](KAYNAKCA_VE_YZ_BEYANI.md) dosyasına bakınız.

## Proje Özeti

Bu proje, iki güçlü matematiksel yaklaşımı tek bir **saf Python** sisteminde birleştirir:

1. **Çift Yöntemli Ses Frekansı (Perde) Algılama (`audio_pitch.py`):**
   - Mikrofon kaydı, WAV dosyası veya sentetik nota üzerinden ses sinyalini analiz eder.
   - **YIN (zaman uzayı)** ve **HPS-FFT (frekans uzayı)** algoritmalarını bağımsız çalıştırır, tahminleri **sent (cent)** uzayında birleştirir ve **oktav uyuşmazlığı korumasıyla** yanlış ortalama alınmasını önler.
2. **10×10 Asal Frekans Matrisi (`freq_matrix.py`):**
   - $f(m) = 440 \cdot 2^{(m-69)/12}$ formülüyle MIDI 12–111 arası 100 notayı 10×10 matrise yerleştirir.
   - Frekansın tam sayı kısmının (`int(Hz)`) asal olup olmamasına göre hücreleri kodlar (**Asal → Beyaz**, **Asal Değil → Siyah**) ve CSV/SVG olarak dışa aktarır.
3. **6×8 Karınca Kolonisi Matris Şifrelemesi & ACO Feromon Simülasyonu (`ant_cipher.py`):**
   - 29 Türkçe harf + `X, Q, W` + `0–9` rakamları + 6 benzersiz noktalama/boşluk karakteriyle **48 benzersiz hücreli (%100 veri kayıpsız / bijektif)** 6×8 matris kullanır.
   - Anahtar kelimenin koordinat toplamına ek olarak, algılanan ses frekansı ve asallık özelliğinden türetilen **akustik feromon kayması** uygular.
   - Gerçek Karınca Koloni Optimizasyonu (ACO) feromon ısı haritası ve adım adım modüler aritmetik tablosu üretir.
4. **AES-256-GCM Şifreli QR Kod Üretimi ve OpenCV ile Çözme (`qr_crypto.py`):**
   - Şifreli karınca metnini, tam hassasiyetli ses frekansını, nota adını, asallık durumunu ve SHA-256 yol özetini **AES-256-GCM + PBKDF2-HMAC-SHA256** ile mühürleyip **taranabilir QR koda (PNG/SVG)** dönüştürür.
   - İsteğe bağlı **Akustik Nota Kilidi** ile QR kodun yalnızca doğru parola **ve** eşleşen müzik notası/frekansı verildiğinde açılmasını sağlar.
   - Yüklenen QR görsellerini doğrudan **OpenCV** ile okuyup geri çözer.
5. **Görselleştirme & Kriptanaliz (`visualize.py`, `security.py`):**
   - Rapor için **Görsel 2 (6×8 Karınca Yolu ve Feromon Haritası)** ve **Görsel 4 (Harfsiz Gizli Karınca Deseni)** PNG çıktılarını üretir.
   - Sezar şifrelemesi ile Karınca-Frekans modelini **Shannon entropisi** ve **çığ etkisi (avalanche effect)** açısından karşılaştırır.

## Çalıştırma (Windows)

Gerekli tüm Python paketleri `.venv` sanal ortamına kurulmuştur.

### 1. Etkileşimli Arayüzü Başlatma (Önerilen)
```powershell
.\.venv\Scripts\python.exe run.py
```
Tarayıcı otomatik olarak `http://127.0.0.1:8000/` adresinde açılır.

### 2. Komut Satırı (CLI) Kullanımı
```powershell
# Ses frekansı algılama doğrulama testi
.\.venv\Scripts\python.exe -m karinca_frekans synth-test

# Mesaj + ses frekansını şifreleyip QR ve karınca görselleri üretme
.\.venv\Scripts\python.exe -m karinca_frekans seal --message "KRİPTOLOJİ2025" --keyword "KRİPTOKARINCA" --hz 523.2511 --out cikti

# Üretilen QR görselini okuyup geri çözme
.\.venv\Scripts\python.exe -m karinca_frekans decode-qr --image cikti\sifreli_qr.png --keyword "KRİPTOKARINCA"

# 10x10 Asal Frekans Matrisini CSV ve SVG olarak kaydetme
.\.venv\Scripts\python.exe -m karinca_frekans export-matrix --out cikti

# Sezar vs. Karınca-Frekans güvenlik karşılaştırması
.\.venv\Scripts\python.exe -m karinca_frekans compare --out cikti
```

### 3. Otomatik Testleri Çalıştırma
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```
