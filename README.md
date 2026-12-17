# Özel Ders Takip

Özel ders veren biri için ders saati ve ödeme takip uygulaması. **Python + SQLite (SQL) + pandas** ile yazıldı.

## Ne yapıyor?
- Öğrenci, ders (tarih, süre, ücret, konu) ve ödeme kaydı
- Her öğrencinin toplam ders ücreti, ödediği ve **kalan borcu**
- **pandas** ile aylık gelir / tahsilat / tahsilat oranı / birikmiş alacak analizi
- Excel raporu (5 sayfa) ve **matplotlib** grafiği
- `sql/ornek_sorgular.sql` içinde CTE, window function, HAVING gibi analiz sorguları

## Kurulum
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

## Kullanım
```bash
python app.py      # menü: öğrenci / ders / ödeme ekle, bakiyeleri gör
python rapor.py    # raporlar/ klasörüne Excel + grafik üretir
```
Veritabanı ilk çalıştırmada `ozel_ders.db` olarak oluşur.
Görsel olarak incelemek için [DB Browser for SQLite](https://sqlitebrowser.org/) ile açabilirsin.

## Proje yapısı
| Dosya | Görevi |
|---|---|
| `sql/schema.sql` | Tablolar (`ogrenciler`, `dersler`, `odemeler`) ve `v_bakiye` görünümü |
| `sql/ornek_sorgular.sql` | Analiz için örnek SQL sorguları |
| `db.py` | Veritabanı bağlantısı ve ekleme/listeleme fonksiyonları (parametreli sorgular) |
| `app.py` | Terminal menüsü |
| `rapor.py` | pandas ile analiz, Excel ve grafik çıktısı |

## Gizlilik
`ozel_ders.db` ve `raporlar/` `.gitignore` içinde, yani öğrenci bilgileri ve ödemeler GitHub'a yüklenmez.
Veritabanının yedeğini almak için `ozel_ders.db` dosyasını kopyalaman yeterli.

## Geliştirme fikirleri
- Streamlit ile web arayüzü / dashboard
- Öğrenci bazında gelir tahmini (zaman serisi)
- Ödeme gecikmesi analizi
