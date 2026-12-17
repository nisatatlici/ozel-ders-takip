# 📚 Özel Ders Takip — Gelir ve Tahsilat Analizi

![Testler](https://github.com/nisatatlici/ozel-ders-takip/actions/workflows/test.yml/badge.svg)
![Python](https://img.shields.io/badge/Python-3.10+-blue)
![SQL](https://img.shields.io/badge/SQL-SQLite-lightgrey)
![pandas](https://img.shields.io/badge/pandas-analiz-150458)
![Streamlit](https://img.shields.io/badge/Streamlit-dashboard-FF4B4B)

Özel ders veren biri için ders saati, gelir ve tahsilat takibi yapan; alacak yaşlandırma,
ödeme gecikmesi, müşteri (öğrenci) bazında kârlılık ve gelir tahmini gibi **finansal analizler**
üreten bir veri uygulaması.

> *EN: A small-business revenue & receivables tracker built with Python, SQL (SQLite), pandas and Streamlit.
> Includes accounts-receivable aging, FIFO payment matching, days-to-pay, customer profitability and a trend-based revenue forecast.*

![Genel bakış](docs/img/genel_bakis.png)

## Neden?
Özel ders verirken "kim ne kadar borçlu, hangi öğrenci geç ödüyor, bu ay ne kadar kazandım?"
sorularının cevabı genelde bir defterde kaybolur. Bu proje, küçük bir işletmenin muhasebe
ihtiyacını gerçek finans metrikleriyle modelliyor.

## Finansal metrikler
| Metrik | Ne anlatır | Nasıl hesaplanır |
|---|---|---|
| **Tahsilat oranı** | Hak edilen gelirin ne kadarı kasaya girdi | tahsilat / gelir |
| **Alacak yaşlandırma** (AR aging) | Ödenmemiş tutarlar kaç gündür bekliyor: 0-30 / 31-60 / 61-90 / 90+ | Ödemeler **FIFO** ile en eski derse sayılır, kalan tutarın yaşı = bugün − ders tarihi |
| **Ödeme gecikmesi** (days-to-pay) | Bir dersin parası kaç günde tamamlandı | Kümülatif ödeme, kümülatif ücrete ulaştığı ilk tarih − ders tarihi (`numpy.searchsorted`) |
| **Öğrenci kârlılığı** | Gelir payı, efektif saatlik ücret, tahsilat oranı | `groupby` + oranlar |
| **Gelir tahmini** | Önümüzdeki 3 ayın beklenen geliri | Son 6 **tamamlanmış** ayın gelirine doğrusal trend (`numpy.polyfit`) |
| **Birikmiş alacak** | Zaman içinde açık bakiyenin seyri | (gelir − tahsilat) kümülatif toplamı |

![Öğrenciler](docs/img/ogrenciler.png)

## Teknik yapı
```
sql/schema.sql          Tablolar, kısıtlar (CHECK, FOREIGN KEY), index'ler ve v_bakiye view'ı
sql/ornek_sorgular.sql  CTE, window function (SUM() OVER), HAVING, tarih fonksiyonları
db.py                   Veritabanı katmanı, parametreli sorgular (SQL injection'a karşı)
analiz.py               Tüm finansal hesaplamalar (saf pandas fonksiyonları, test edilebilir)
dashboard.py            Streamlit arayüzü: KPI'lar, Altair grafikleri, kayıt formları, Excel indirme
rapor.py                Çok sayfalı Excel raporu + matplotlib grafiği
app.py                  Terminal menüsü (alternatif arayüz)
ornek_veri.py           Farklı ödeme alışkanlıklarına sahip öğrencilerle gerçekçi demo verisi
tests/                  pytest testleri, GitHub Actions'ta her push'ta çalışır
```

Öne çıkan tasarım kararları:
- **Fan-out hatasından kaçınma:** `v_bakiye` view'ında dersler ve ödemeler önce ayrı ayrı toplanıp sonra
  birleştiriliyor. İkisini doğrudan JOIN'lemek satırları çoğaltır ve toplamları şişirir (bunun için ayrıca test var).
- **Hesaplama ile arayüzün ayrılması:** `analiz.py` veritabanına ve Streamlit'e bağımlı değil; aynı fonksiyonlar
  dashboard'da, Excel raporunda ve testlerde kullanılıyor.
- **Bitmemiş ay tahmini bozmasın:** içinde bulunulan ayın geliri eksik olduğundan trend hesabına katılmıyor.

## Kurulum ve çalıştırma
```bash
git clone https://github.com/nisatatlici/ozel-ders-takip.git
cd ozel-ders-takip
python -m venv .venv
# Windows: .venv\Scripts\activate    Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt

streamlit run dashboard.py   # web paneli (soldan "Örnek veri" seçip hemen deneyebilirsin)
python app.py                # terminal menüsü
python rapor.py              # raporlar/ klasörüne Excel + grafik
python ornek_veri.py         # örnek veritabanını yeniden üret
pytest                       # testler
```

![Kayıt ekle](docs/img/kayit_ekle.png)

## Gizlilik
Gerçek veriler `ozel_ders.db` dosyasında tutulur ve `.gitignore` sayesinde GitHub'a yüklenmez.
Ekran görüntülerindeki isimler ve tutarlar `ornek_veri.py` ile üretilmiş uydurma verilerdir.

## Yol haritası
- [ ] Mevsimsellik içeren tahmin (sınav dönemleri, yaz tatili)
- [ ] Öğrenci kaybı (churn) analizi
- [ ] Ödeme hatırlatma mesajı taslağı
- [ ] Streamlit Community Cloud'da canlı demo
