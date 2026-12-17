"""Finansal analiz fonksiyonları (pandas).

Her fonksiyon DataFrame alır, DataFrame döndürür. Veritabanına dokunmaz;
bu sayede hem dashboard'da hem Excel raporunda hem de testlerde aynı kod kullanılır.

Metrikler:
- aylik_ozet:        aylık hak edilen gelir, tahsilat, tahsilat oranı, birikmiş alacak
- alacak_yaslandirma: ödenmemiş tutarların kaç gündür beklediği (0-30 / 31-60 / 61-90 / 90+)
- odeme_gecikmesi:   bir dersin parası ders tarihinden kaç gün sonra tamamlandı
- ogrenci_karlilik:  öğrenci başına gelir, efektif saatlik ücret, gelir payı, tahsilat oranı
- gelir_tahmini:     doğrusal trend ile önümüzdeki ayların gelir tahmini
"""
from datetime import date

import numpy as np
import pandas as pd

YASLANDIRMA_ARALIKLARI = [-1, 30, 60, 90, np.inf]
YASLANDIRMA_ETIKETLERI = ["0-30 gün", "31-60 gün", "61-90 gün", "90+ gün"]


def tablolari_yukle(con):
    """SQL'den pandas DataFrame'lerine."""
    dersler = pd.read_sql_query(
        "SELECT d.*, o.ad FROM dersler d JOIN ogrenciler o ON o.id = d.ogrenci_id",
        con, parse_dates=["tarih"])
    odemeler = pd.read_sql_query(
        "SELECT p.*, o.ad FROM odemeler p JOIN ogrenciler o ON o.id = p.ogrenci_id",
        con, parse_dates=["tarih"])
    bakiye = pd.read_sql_query("SELECT * FROM v_bakiye ORDER BY kalan_borc DESC", con)
    return dersler, odemeler, bakiye


def aylik_ozet(dersler, odemeler):
    """Her ay: ders sayısı, saat, hak edilen gelir, tahsilat, tahsilat oranı, birikmiş alacak."""
    gelir = (dersler.assign(ay=dersler["tarih"].dt.to_period("M"))
             .groupby("ay").agg(ders_sayisi=("id", "count"), saat=("sure_saat", "sum"),
                                gelir=("ucret", "sum")))
    tahsilat = (odemeler.assign(ay=odemeler["tarih"].dt.to_period("M"))
                .groupby("ay").agg(tahsilat=("tutar", "sum")))
    ozet = gelir.join(tahsilat, how="outer").fillna(0).sort_index()
    if ozet.empty:
        return ozet
    # Arada hiç ders olmayan ay varsa onu da 0 olarak göster
    ozet = ozet.reindex(pd.period_range(ozet.index.min(), ozet.index.max(), freq="M"), fill_value=0)
    ozet["tahsilat_orani_%"] = (100 * ozet["tahsilat"] / ozet["gelir"].where(ozet["gelir"] > 0)).round(1)
    ozet["birikmis_alacak"] = (ozet["gelir"] - ozet["tahsilat"]).cumsum()
    ozet.index = ozet.index.astype(str)
    ozet.index.name = "ay"
    return ozet


def _fifo_eslestir(dersler, odemeler):
    """Ödemeleri FIFO mantığıyla (önce en eski ders) derslere dağıtır.

    Her ders için döndürür:
      odenmemis: bu dersin hâlâ ödenmemiş kısmı
      kapanis_tarihi: dersin parasının tamamlandığı ödeme tarihi (ödenmediyse NaT)

    Mantık: öğrencinin ders ücretlerinin kümülatif toplamı ile ödemelerinin
    kümülatif toplamını karşılaştırırız. Bir ders, kümülatif ödeme o dersin
    kümülatif ücretine ulaştığı anda kapanmış olur.
    """
    sonuc = []
    for ogr_id, d in dersler.sort_values(["tarih", "id"]).groupby("ogrenci_id"):
        p = odemeler[odemeler["ogrenci_id"] == ogr_id].sort_values(["tarih", "id"])
        kum_ucret = d["ucret"].cumsum().to_numpy()
        kum_odeme = p["tutar"].cumsum().to_numpy()
        toplam_odeme = kum_odeme[-1] if len(kum_odeme) else 0.0

        # Dersin başlangıcına kadar olan ücret toplamı
        onceki = kum_ucret - d["ucret"].to_numpy()
        odenen = np.clip(toplam_odeme - onceki, 0, d["ucret"].to_numpy())
        # Kümülatif ödemenin kümülatif ücrete ilk ulaştığı ödeme (1 kuruş tolerans)
        idx = np.searchsorted(kum_odeme, kum_ucret - 0.005, side="left")
        kapanis = [p["tarih"].iloc[i] if i < len(p) else pd.NaT for i in idx]

        sonuc.append(d.assign(odenmemis=(d["ucret"].to_numpy() - odenen).round(2),
                              kapanis_tarihi=kapanis))
    if not sonuc:
        return dersler.assign(odenmemis=pd.Series(dtype=float), kapanis_tarihi=pd.Series(dtype="datetime64[ns]"))
    return pd.concat(sonuc)


def alacak_yaslandirma(dersler, odemeler, bugun=None):
    """Öğrenci x yaş aralığı tablosu: ödenmemiş tutarlar kaç gündür bekliyor?"""
    bugun = pd.Timestamp(bugun or date.today())
    d = _fifo_eslestir(dersler, odemeler)
    d = d[d["odenmemis"] > 0]
    if d.empty:
        return pd.DataFrame(columns=YASLANDIRMA_ETIKETLERI + ["toplam"])
    d = d.assign(gun=(bugun - d["tarih"]).dt.days)
    d["aralik"] = pd.cut(d["gun"], YASLANDIRMA_ARALIKLARI, labels=YASLANDIRMA_ETIKETLERI)
    tablo = d.pivot_table(index="ad", columns="aralik", values="odenmemis",
                          aggfunc="sum", fill_value=0, observed=False)
    tablo = tablo.reindex(columns=YASLANDIRMA_ETIKETLERI, fill_value=0)
    tablo["toplam"] = tablo.sum(axis=1)
    tablo.columns.name = None
    return tablo.sort_values("toplam", ascending=False)


def odeme_gecikmesi(dersler, odemeler):
    """Parası tamamlanmış her ders için gecikme (gün). Ön ödeme varsa 0 sayılır."""
    d = _fifo_eslestir(dersler, odemeler)
    d = d[d["kapanis_tarihi"].notna()].copy()
    d["gecikme_gun"] = (d["kapanis_tarihi"] - d["tarih"]).dt.days.clip(lower=0)
    return d[["id", "ad", "tarih", "ucret", "kapanis_tarihi", "gecikme_gun"]]


def ogrenci_karlilik(dersler, odemeler):
    """Öğrenci başına: gelir, saat, efektif saatlik ücret, gelir payı, tahsilat, ort. gecikme."""
    if dersler.empty:
        return pd.DataFrame()
    t = dersler.groupby("ad").agg(ders_sayisi=("id", "count"), saat=("sure_saat", "sum"),
                                  gelir=("ucret", "sum"), ilk_ders=("tarih", "min"),
                                  son_ders=("tarih", "max"))
    t["efektif_saatlik_ucret"] = (t["gelir"] / t["saat"]).round(2)
    t["gelir_payi_%"] = (100 * t["gelir"] / t["gelir"].sum()).round(1)
    t["tahsilat"] = odemeler.groupby("ad")["tutar"].sum().reindex(t.index, fill_value=0)
    t["tahsilat_orani_%"] = (100 * t["tahsilat"] / t["gelir"]).round(1)
    gecikme = odeme_gecikmesi(dersler, odemeler).groupby("ad")["gecikme_gun"].mean()
    t["ort_gecikme_gun"] = gecikme.reindex(t.index).round(1)
    return t.sort_values("gelir", ascending=False)


def gelir_tahmini(ozet, ay_sayisi=3, son_n_ay=6, bugun=None):
    """Son `son_n_ay` tamamlanmış ayın gelirine doğru (y = a*x + b) uydurup sonraki ayları tahmin eder.

    İçinde bulunduğumuz ay henüz bitmediği için gelir düşük görünür; trendi bozmasın
    diye hesaba katılmaz. Basit ve açıklanabilir bir yöntem: amaç trendi göstermek.
    En az 3 tamamlanmış ay gerekir. Döndürür: ay, gelir, tur ('gerçek' / 'tahmin').
    """
    bu_ay = str(pd.Timestamp(bugun or date.today()).to_period("M"))
    sonuc = pd.DataFrame({"ay": ozet.index, "gelir": ozet["gelir"].to_numpy(), "tur": "gerçek"})
    tamamlanan = ozet["gelir"][ozet.index < bu_ay]
    gercek = tamamlanan.tail(son_n_ay)
    if len(gercek) < 3:
        return sonuc
    x = np.arange(len(gercek))
    egim, kesim = np.polyfit(x, gercek.to_numpy(), 1)
    son_ay = pd.Period(gercek.index[-1], freq="M")
    tahmin = pd.DataFrame({
        "ay": [str(son_ay + i) for i in range(1, ay_sayisi + 1)],
        "gelir": np.clip(egim * np.arange(len(gercek), len(gercek) + ay_sayisi) + kesim, 0, None).round(2),
        "tur": "tahmin",
    })
    return pd.concat([sonuc, tahmin], ignore_index=True)


def ozet_kpi(dersler, odemeler, bugun=None):
    """Dashboard'un üstündeki ana göstergeler."""
    bugun = pd.Timestamp(bugun or date.today())
    bu_ay = bugun.to_period("M")
    ay_ders = dersler[dersler["tarih"].dt.to_period("M") == bu_ay]
    ay_odeme = odemeler[odemeler["tarih"].dt.to_period("M") == bu_ay]
    gecikme = odeme_gecikmesi(dersler, odemeler)["gecikme_gun"]
    toplam_gelir = dersler["ucret"].sum()
    return {
        "bu_ay_saat": float(ay_ders["sure_saat"].sum()),
        "bu_ay_gelir": float(ay_ders["ucret"].sum()),
        "bu_ay_tahsilat": float(ay_odeme["tutar"].sum()),
        "toplam_alacak": float(_fifo_eslestir(dersler, odemeler)["odenmemis"].sum()) if not dersler.empty else 0.0,
        "tahsilat_orani": float(100 * odemeler["tutar"].sum() / toplam_gelir) if toplam_gelir else 0.0,
        "ort_gecikme_gun": float(gecikme.mean()) if len(gecikme) else 0.0,
    }
