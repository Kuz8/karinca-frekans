# TÜBİTAK 2204-A Deneysel Bulgular Raporu

## Araştırma Odağı ve Hipotez

> **Hipotez:** YIN (zaman uzayı) ve HPS-FFT (frekans uzayı) algoritmalarının sent uzayında birleştirilmesi, gürültülü ortamlarda tekil yöntemlere göre perde algılama kararlılığını artırır. Ancak düşük entropili akustik nota bilgisi (~100 MIDI notası, ≈6,64 bit) ve klasik ikame yöntemleri **tek başına kriptografik güvenlik sağlamaz**; gerçek güvenlik yalnızca AES-256-GCM gibi modern standartlardan gelir.

---

## Deney 1: Gürültü (SNR) Altında Perde Algılama

- **Test Seti:** 7 nota (`C3, A3, C4, E4, A4, C5, G5`) × 5 tekrar = **35 ölçüm / SNR seviyesi** (harmonikli sentetik sinyal, beyaz Gauss gürültüsü, sabit tohum `seed=42`).
- **Doğru Nota Kriteri:** `|hata| ≤ 50 sent` (yarım ton içi).

| SNR | Yöntem | Algılama (%) | Doğru Nota (%) | Oktav Hatası (%) | Medyan Hata (sent) |
| --- | --- | ---: | ---: | ---: | ---: |
| Temiz | YIN | 100.0 | 100.0 | 0.0 | 0.22 |
| Temiz | HPS-FFT | 100.0 | 100.0 | 0.0 | 0.0 |
| Temiz | Hibrit | 100.0 | 100.0 | 0.0 | 0.11 |
| 20 dB | YIN | 100.0 | 100.0 | 0.0 | 0.68 |
| 20 dB | HPS-FFT | 100.0 | 100.0 | 0.0 | 0.01 |
| 20 dB | Hibrit | 100.0 | 100.0 | 0.0 | 0.34 |
| 10 dB | YIN | 100.0 | 100.0 | 0.0 | 4.02 |
| 10 dB | HPS-FFT | 100.0 | 100.0 | 0.0 | 0.04 |
| 10 dB | Hibrit | 100.0 | 100.0 | 0.0 | 2.13 |
| 5 dB | YIN | 100.0 | 14.3 | 22.9 | 1897.94 |
| 5 dB | HPS-FFT | 100.0 | 100.0 | 0.0 | 0.05 |
| 5 dB | Hibrit | 100.0 | 100.0 | 0.0 | 0.07 |
| 0 dB | YIN | 100.0 | 14.3 | 17.1 | 1508.62 |
| 0 dB | HPS-FFT | 100.0 | 100.0 | 0.0 | 0.1 |
| 0 dB | Hibrit | 100.0 | 100.0 | 0.0 | 0.12 |

![Deney 1 Grafiği](deney1_gurultu_snr.png)

---

## Deney 2: Dürüst Kriptografik Karşılaştırma

> [!IMPORTANT]
> Metin tabanlı yöntemler 48 karakterlik alfabe üzerinden (maks. entropi `5,585` bit/karakter), AES-256-GCM ise ham baytlar üzerinden (maks. entropi `8,0` bit/bayt) ölçülür. AES'in mesaj çığ etkisi gerçekte sabit nonce ile test edildiğinde de tüm blokta bit bazlı değişim üretir; **asıl belirleyici fark anahtar uzayıdır**.

| Yöntem | Entropi | Maks | Oran (%) | Anahtar Çığ Etkisi (%) | Mesaj Çığ Etkisi (%) | Gerçekçi Güvenlik Rolü |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Sezar (+3) | 4.2159 | 5.585 | 75.5 | 100.0 | 0.85 | Eğitsel / Anında kırılır (48 anahtar) |
| Karınca 6×8 (Klasik) | 5.1316 | 5.585 | 91.9 | 8.47 | 0.85 | Eğitsel / Klasik ikame (modern standart değil) |
| Karınca 6×8 + Ses Frekansı | 5.327 | 5.585 | 95.4 | 8.47 | 0.85 | Eğitsel / Ek katman (~100 nota kolay denenir) |
| AES-256-GCM (Dış Zarf) | 6.7771 | 8.0 | 84.7 | 49.91 | 5.57 | Gerçek kriptografik güvenlik (2^256, QR=615B) |

![Deney 2 Grafiği](deney2_kripto_karsilastirma.png)

---

## Deney 3: Akustik Nota Kilidi Benzetimi (10 dB Gürültü, La4 = 440 Hz)

Sınıf ortamı benzeri 10 dB gürültü altında, akort sapmasının kilit açma oranına etkisi (25 deneme / seviye):

| Akort Sapması (sent) | SNR (dB) | Kilit Açma Oranı (%) | Beklenen Davranış |
| ---: | ---: | ---: | --- |
| ±0 | 10 | 100.0 | Doğru kabul (aynı nota) |
| ±10 | 10 | 100.0 | Doğru kabul (aynı nota) |
| ±25 | 10 | 100.0 | Doğru kabul (aynı nota) |
| ±40 | 10 | 100.0 | Doğru kabul (aynı nota) |
| ±60 | 10 | 0.0 | Doğru ret (komşu nota) |

### Sınırlılıklar ve Dürüst Değerlendirme

1. **Akustik Entropi Sınırı:** MIDI 12–111 aralığı yalnızca **100 olası nota (≈6,64 bit)** içerir; tek başına kaba kuvvet (brute-force) saldırısına açık olduğundan yalnızca **ikincil doğrulama faktörü** olarak anlamlıdır.
2. **Klasik Katman Sınırı:** 6×8 Karınca matrisi ve 10×10 asal frekans matrisi modern kriptografik güvenlik sağlamaz; eğitim ve karşılaştırma (kontrol grubu) amacıyla kullanılmıştır.
3. **Sonraki Adım (Gerçek Dünya):** Sentetik beyaz gürültü yerine gerçek telefon/bilgisayar mikrofonundan sessiz oda ve sınıf ortamında 30–50 kayıt alınarak sonuçlar doğrulanmalıdır.
