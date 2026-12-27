# Destek, Yapay Zeka Beyanı ve Kaynakça (TÜBİTAK Şeffaflık Bildirimi)

Bu belge, TÜBİTAK araştırma projeleri etik ve şeffaflık kuralları gereğince proje yazılımının geliştirilmesinde yararlanılan **yapay zeka desteğini**, **açık kaynak yazılım kütüphanelerini** ve **bilimsel kaynakları** açıkça belgelemek amacıyla hazırlanmıştır.

---

## 1. Yapay Zeka Desteği Beyanı

Bu projedeki Python yazılım modülleri (`karinca_frekans/*.py`), yerel web arayüzü dosyaları (`karinca_frekans/static/*`), birim testleri (`tests/*.py`) ve başlatıcı betikler (`run.py`) geliştirilirken **yapay zeka asistanından (Google Antigravity / Gemini)** kod yazımı, hata ayıklama, test oluşturma ve dokümantasyon konularında destek alınmıştır.

Her bir kaynak kod dosyasının üst kısmında (docstring / yorum bloğu içinde) bu destek beyanı açıkça belirtilmiştir. Projenin:
- Bilimsel problem tanımı ve biyomimetik yaklaşımı (karınca kolonileri + akustik iletişim),
- Matematiksel model seçimleri (6×8 bijektif matris, 10×10 asal frekans matrisi, sent birleştirme ve AES-256-GCM QR mühürleme),
- Deneysel testlerin çalıştırılması ve sonuçların değerlendirilmesi

proje ekibi tarafından yürütülmüş ve doğrulanmıştır.

---

## 2. Kullanılan Açık Kaynak Python Kütüphaneleri

| Kütüphane | Kullanım Amacı | Lisans |
| --- | --- | --- |
| **Python 3.12** | Ana programlama dili | PSF License |
| **NumPy** | Matris, vektör ve sinyal işleme hesaplamaları | BSD-3-Clause |
| **SciPy** | Sayısal bilimsel araçlar ve FFT desteği | BSD-3-Clause |
| **SoundFile & SoundDevice** | WAV ses okuma/yazma ve mikrofon kaydı | BSD / MIT |
| **Cryptography** | PBKDF2-HMAC-SHA256 anahtar türetme ve AES-256-GCM şifreleme | Apache 2.0 / BSD |
| **qrcode & Pillow** | PNG ve SVG formatında QR kod üretimi | BSD / HPND |
| **OpenCV (`opencv-python-headless`)** | Görsel dosyalarından QR kod algılama ve okuma | Apache 2.0 |
| **Matplotlib** | 6×8 karınca yolu, gizli desen ve entropi karşılaştırma grafikleri | PSF-based |
| **FastAPI & Uvicorn** | Saf Python yerel API ve arayüz sunucusu | MIT / BSD |
| **pytest & httpx** | Otomatik doğrulama ve entegrasyon testleri | MIT / BSD |

---

## 3. Bilimsel ve Kavramsal Kaynaklar

1. **Dorigo, M., & Stützle, T. (2004).** *Ant Colony Optimization.* MIT Press. *(Karınca Kolonisi Optimizasyonu — feromon izi ve buharlaşma modeli)*
2. **de Cheveigné, A., & Kawahara, H. (2002).** *YIN, a fundamental frequency estimator for speech and music.* The Journal of the Acoustical Society of America, 111(4), 1917–1930. *(Zaman uzayında CMNDF tabanlı perde algılama)*
3. **Schroeder, M. R. (1968).** *Period histogram and product spectrum: New methods for fundamental-frequency measurement.* JASA, 43(4), 829–834. *(Harmonik Çarpım Spektrumu — HPS)*
4. **NIST SP 800-38D (2007).** *Recommendation for Block Cipher Modes of Operation: Galois/Counter Mode (GCM).* *(AES-256-GCM kimlik doğrulamalı şifreleme standardı)*
5. **ISO/IEC 18004.** *Information technology — Automatic identification and data capture techniques — QR Code bar code symbology specification.* *(QR kod veri kodlama standardı)*
6. **Proje Ekibi Ön Tasarım Belgeleri:** *Türkiye Yüzyılı Maarif Modeli Çerçevesinde Kriptolojik Yenilik: Karınca Kolonilerinin Mühendisliği* taslak raporu ve *Nota Frekans* (`DESIGN.md`, 10×10 asal frekans matrisi ve sent birleştirme yaklaşımı) çalışma notları.
