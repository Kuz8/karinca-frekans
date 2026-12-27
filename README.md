# Karınca-Frekans — TÜBİTAK 2204-A Deneysel Ses Analizi & Kriptografi Karşılaştırma Projesi

> **Destek ve Kaynak Beyanı (TÜBİTAK Şeffaflık Bildirimi):**  
> Bu yazılım projesi, **yapay zeka asistanı (Google Antigravity / Gemini)** desteğinden yararlanılarak geliştirilmiştir. Her bir kaynak kod dosyasının üst bölümünde destek beyanı açıkça yer almaktadır. Ayrıntılı beyan ve kaynakça için [KAYNAKCA_VE_YZ_BEYANI.md](KAYNAKCA_VE_YZ_BEYANI.md) dosyasına bakınız.

## Araştırma Odağı (Bilimsel Çerçeve)

Bu proje **"yeni ve kırılmaz bir şifreleme algoritması"** iddiasında bulunmaz. Bunun yerine iki ölçülebilir soruyu deneysel olarak inceler:

1. **Gürültü (SNR) altında ses frekansı (perde) algılama:** Zaman uzayı (`YIN`) ve frekans uzayı (`HPS-FFT`) yöntemleri ile sent uzayında birleştirme (hibrit) stratejisi farklı gürültü ve akort sapması koşullarında ne kadar kararlıdır?
2. **Klasik vs. modern kriptografi sınırları:** Biyo-esinlenmeli klasik ikame (`6×8 Karınca Matrisi`) ve düşük entropili akustik nota bilgisi (`~100 MIDI notası ≈ 6,64 bit`), modern standart olan `AES-256-GCM + PBKDF2` ile entropi, çığ etkisi ve anahtar uzayı bakımından nasıl karşılaştırılır?

> **Not:** `10×10 Asal Frekans Matrisi` (`freq_matrix.py`) ana tezin kriptografik güvenlik iddiasının bir parçası değil, yardımcı bir görselleştirme/örnekleme modülü olarak korunmuştur.

## Modüller ve Deneyler

1. **Çift Yöntemli Ses Frekansı (Perde) Algılama (`audio_pitch.py`):**
   - Mikrofon kaydı, WAV dosyası veya sentetik nota üzerinden ses sinyalini analiz eder.
   - **YIN (zaman uzayı)** ve **HPS-FFT (frekans uzayı)** algoritmalarını bağımsız çalıştırır, tahminleri **sent (cent)** uzayında karşılaştırır ve **oktav uyuşmazlığı koruması** uygular.
2. **Tekrarlanabilir TÜBİTAK Deneyleri (`deneyler/calistir.py`):**
   - **Deney 1 (SNR Testi):** Temiz, 20, 10, 5 ve 0 dB beyaz gürültü altında `YIN`, `HPS-FFT` ve `Hibrit` başarısını/oktav hatasını ölçer.
   - **Deney 2 (Dürüst Kriptografik Karşılaştırma):** Sezar, Karınca 6×8, Karınca+Ses ve AES-256-GCM için entropi ve çığ etkisini karşılaştırır.
   - **Deney 3 (Akustik Kilit Benzetimi):** 10 dB gürültü ve ±0…±60 sent akort sapmasında doğru kabul/ret oranlarını ölçer.
   - Güncel çıktılar ve grafikler: [deneyler/cikti/DENEY_RAPORU.md](deneyler/cikti/DENEY_RAPORU.md).
3. **6×8 Karınca Kolonisi Matris Şifrelemesi (`ant_cipher.py` — Karşılaştırma / Kontrol Modeli):**
   - 48 benzersiz hücreli (%100 veri kayıpsız / bijektif) 6×8 matris ve akustik kayma modeli. Modern şifreleme standardı değildir; eğitsel ve karşılaştırmalı model olarak kullanılır.
4. **AES-256-GCM Şifreli QR Kod (`qr_crypto.py`):**
   - Gerçek kriptografik güvenlik sağlayan **AES-256-GCM + PBKDF2-HMAC-SHA256** dış zarfı ve isteğe bağlı ikincil **Akustik Nota Kilidi**.
   - Yüklenen QR görsellerini doğrudan **OpenCV** ile okuyup geri çözer.
5. **Yardımcı Görselleştirme (`freq_matrix.py`, `visualize.py`, `security.py`):**
   - 10×10 Asal Frekans Matrisi (CSV/SVG yardımcı görselleştirme), karınca yolu haritası ve karşılaştırma grafikleri.

## Çalıştırma (Windows)

Gerekli tüm Python paketleri `.venv` sanal ortamına kurulmuştur.

### 1. Etkileşimli Arayüzü Başlatma (Önerilen)
```powershell
.\.venv\Scripts\python.exe run.py
```
Tarayıcı otomatik olarak `http://127.0.0.1:8000/` adresinde açılır.

### 2. TÜBİTAK Deneylerini Çalıştırma (Tablo + Grafik + Rapor)
```powershell
.\.venv\Scripts\python.exe deneyler/calistir.py
```
Çıktılar `deneyler/cikti/` klasörüne CSV, PNG ve `DENEY_RAPORU.md` olarak kaydedilir.

### 3. Komut Satırı (CLI) Kullanımı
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
