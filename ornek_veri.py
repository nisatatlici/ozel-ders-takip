"""Demo için gerçekçi, uydurma veri üretir (gerçek öğrenci bilgisi içermez).

Çalıştır:  python ornek_veri.py            -> ornek_ders.db oluşturur
           python ornek_veri.py --ay 18    -> 18 aylık veri

Öğrencilerin ödeme alışkanlıkları farklıdır (dakik, ay sonu, geç ödeyen, ön ödemeli,
bırakan) ki alacak yaşlandırma ve gecikme analizleri anlamlı sonuç versin.
"""
import argparse
import random
from datetime import date, timedelta
from pathlib import Path

import db

ORNEK_DB = Path(__file__).parent / "ornek_ders.db"

SAATLIK_UCRET = 1500   # tüm öğrenciler için saatlik ders ücreti (₺)

# (ad, haftalık ders, ders süresi (saat), ödeme alışkanlığı)
OGRENCILER = [
    ("Ece K.",    2, 1.5, "dakik"),
    ("Mert A.",   1, 2.0, "ay_sonu"),
    ("Zeynep T.", 2, 1.0, "ay_sonu"),
    ("Can D.",    1, 1.5, "gec"),
    ("Elif S.",   1, 2.0, "on_odeme"),
    ("Burak Y.",  2, 1.0, "cok_gec"),
    ("Deniz Ö.",  1, 1.5, "dakik"),
    ("Selin M.",  1, 1.0, "birakti"),
]
KONULAR = ["Türev", "İntegral", "Limit", "Olasılık", "Fonksiyonlar", "Trigonometri",
           "Logaritma", "Diziler", "Deneme sınavı çözümü", "Geometri"]


def uret(yol=ORNEK_DB, ay=12, bugun=None, tohum=42):
    rnd = random.Random(tohum)            # aynı tohum -> her seferinde aynı veri
    bugun = bugun or date.today()
    baslangic = (bugun.replace(day=1) - timedelta(days=30 * (ay - 1))).replace(day=1)
    Path(yol).unlink(missing_ok=True)
    con = db.baglan(yol)

    for ad, haftalik, sure, aliskanlik in OGRENCILER:
        oid = db.ogrenci_ekle(con, ad, SAATLIK_UCRET)
        kayit = baslangic + timedelta(days=rnd.randint(0, 60))
        bitis = bugun - timedelta(days=120) if aliskanlik == "birakti" else bugun
        ders_gunleri = []
        gun = kayit
        while gun <= bitis:
            for _ in range(haftalik):
                g = gun + timedelta(days=rnd.randint(0, 6))
                if g <= bitis and rnd.random() > 0.1:            # %10 iptal
                    ders_gunleri.append(g)
            gun += timedelta(days=7)
        for g in sorted(ders_gunleri):
            db.ders_ekle(con, oid, g.isoformat(), sure, SAATLIK_UCRET * sure, rnd.choice(KONULAR))

        odemeleri_ekle(con, oid, ders_gunleri, sure, aliskanlik, bugun, rnd)
        if aliskanlik == "birakti":
            db.ogrenci_guncelle(con, oid, aktif=False)

    con.close()
    return yol


def odemeleri_ekle(con, oid, ders_gunleri, sure, aliskanlik, bugun, rnd):
    ders_ucreti = SAATLIK_UCRET * sure

    if aliskanlik == "dakik":
        for g in ders_gunleri:                               # her dersten sonra 0-2 gün
            t = min(g + timedelta(days=rnd.randint(0, 2)), bugun)
            db.odeme_ekle(con, oid, t.isoformat(), ders_ucreti, rnd.choice(["nakit", "havale"]))
        return

    # Ay bazında toplu ödeme yapanlar
    aylar = {}
    for g in ders_gunleri:
        aylar.setdefault((g.year, g.month), 0)
        aylar[(g.year, g.month)] += ders_ucreti

    gecikme_gun = {"ay_sonu": (0, 5), "gec": (15, 40), "cok_gec": (40, 100),
                   "on_odeme": (-30, -25), "birakti": (5, 20)}[aliskanlik]
    for (y, m), tutar in sorted(aylar.items()):
        ay_sonu = (date(y, m, 28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
        t = ay_sonu + timedelta(days=rnd.randint(*gecikme_gun))
        if t > bugun:
            continue                                          # henüz ödenmedi -> alacak
        if aliskanlik == "birakti" and (y, m) == max(aylar):
            tutar = round(tutar * 0.5, 2)                      # son ayın yarısını ödemeden bıraktı
        db.odeme_ekle(con, oid, t.isoformat(), round(tutar, 2), "havale")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Örnek veri üret")
    p.add_argument("--ay", type=int, default=12, help="kaç aylık veri (varsayılan 12)")
    p.add_argument("--db", default=str(ORNEK_DB), help="veritabanı dosyası")
    a = p.parse_args()
    print(f"✓ Örnek veri oluşturuldu: {uret(a.db, a.ay)}")
