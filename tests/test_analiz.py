"""Analiz ve veritabanı fonksiyonlarının testleri. Çalıştır:  pytest"""
import pandas as pd
import pytest

import analiz
import db


@pytest.fixture
def con(tmp_path):
    """Her test için boş, geçici bir veritabanı."""
    c = db.baglan(tmp_path / "test.db")
    yield c
    c.close()


@pytest.fixture
def ornek(con):
    """Elle hesaplanabilen küçük bir senaryo.

    Ayşe (500 ₺/saat): 3 ders x 1 saat = 1500 ₺, 1 ödeme 700 ₺
        1 Oca 500 -> 10 Oca'da kapandı (9 gün)
        1 Şub 500 -> 200'ü ödendi, 300 açık
        1 Mar 500 -> tamamen açık
    Mehmet (400 ₺/saat): 1 ders 2 saat = 800 ₺, ön ödeme 1000 ₺ (200 fazla)
    """
    a = db.ogrenci_ekle(con, "Ayşe", 500)
    m = db.ogrenci_ekle(con, "Mehmet", 400)
    for t in ["2026-01-01", "2026-02-01", "2026-03-01"]:
        db.ders_ekle(con, a, t, 1)
    db.odeme_ekle(con, a, "2026-01-10", 700)
    db.odeme_ekle(con, m, "2026-01-01", 1000)
    db.ders_ekle(con, m, "2026-01-05", 2)
    return analiz.tablolari_yukle(con)


def test_ders_ucreti_otomatik_hesaplanir(con):
    oid = db.ogrenci_ekle(con, "Test", 450)
    db.ders_ekle(con, oid, "2026-01-01", 1.5)
    assert db.dersleri_listele(con)[0]["ucret"] == 675


def test_bakiye_view(ornek):
    _, _, bakiye = ornek
    b = bakiye.set_index("ad")
    assert b.loc["Ayşe", "kalan_borc"] == 800
    assert b.loc["Mehmet", "kalan_borc"] == -200      # fazla ödeme negatif bakiye


def test_bakiye_view_join_satir_cogaltmaz(con):
    """Çok ders + çok ödeme olunca toplamlar şişmemeli (fan-out hatası)."""
    oid = db.ogrenci_ekle(con, "X", 100)
    for i in range(3):
        db.ders_ekle(con, oid, f"2026-01-0{i + 1}", 1)
        db.odeme_ekle(con, oid, f"2026-01-0{i + 1}", 50)
    b = db.bakiyeler(con)[0]
    assert (b["toplam_ucret"], b["toplam_odeme"], b["kalan_borc"]) == (300, 150, 150)


def test_aylik_ozet(ornek):
    dersler, odemeler, _ = ornek
    oz = analiz.aylik_ozet(dersler, odemeler)
    assert list(oz.index) == ["2026-01", "2026-02", "2026-03"]
    assert oz.loc["2026-01", "gelir"] == 1300 and oz.loc["2026-01", "tahsilat"] == 1700
    assert oz.loc["2026-03", "birikmis_alacak"] == 600   # 2300 gelir - 1700 tahsilat


def test_alacak_yaslandirma_fifo(ornek):
    dersler, odemeler, _ = ornek
    yas = analiz.alacak_yaslandirma(dersler, odemeler, bugun="2026-03-15")
    assert yas.loc["Ayşe", "0-30 gün"] == 500             # 1 Mar dersi, 14 gün
    assert yas.loc["Ayşe", "31-60 gün"] == 300            # 1 Şub dersinin kalanı, 42 gün
    assert yas.loc["Ayşe", "toplam"] == 800
    assert "Mehmet" not in yas.index                      # borcu yok


def test_odeme_gecikmesi(ornek):
    dersler, odemeler, _ = ornek
    g = analiz.odeme_gecikmesi(dersler, odemeler).set_index(["ad", "tarih"])["gecikme_gun"]
    assert g.loc[("Ayşe", pd.Timestamp("2026-01-01"))] == 9
    assert g.loc[("Mehmet", pd.Timestamp("2026-01-05"))] == 0   # ön ödeme -> 0 gün
    assert len(g) == 2                                           # açık dersler listede yok


def test_ogrenci_karlilik(ornek):
    dersler, odemeler, _ = ornek
    k = analiz.ogrenci_karlilik(dersler, odemeler)
    assert k.loc["Ayşe", "efektif_saatlik_ucret"] == 500
    assert k["gelir_payi_%"].sum() == pytest.approx(100, abs=0.2)
    assert k.loc["Ayşe", "tahsilat_orani_%"] == pytest.approx(46.7)


def test_gelir_tahmini_dogrusal_trend():
    ozet = pd.DataFrame({"gelir": [1000.0, 2000.0, 3000.0, 4000.0]},
                        index=["2026-01", "2026-02", "2026-03", "2026-04"])
    t = analiz.gelir_tahmini(ozet, ay_sayisi=2, bugun="2026-06-01")
    tahmin = t[t["tur"] == "tahmin"].set_index("ay")["gelir"]
    assert tahmin.to_dict() == pytest.approx({"2026-05": 5000, "2026-06": 6000})


def test_gelir_tahmini_bitmemis_ayi_kullanmaz():
    ozet = pd.DataFrame({"gelir": [1000.0, 1000.0, 1000.0, 100.0]},
                        index=["2026-01", "2026-02", "2026-03", "2026-04"])
    t = analiz.gelir_tahmini(ozet, ay_sayisi=1, bugun="2026-04-10")
    assert t[t["tur"] == "tahmin"]["gelir"].iloc[0] == pytest.approx(1000)


def test_kpi_alacak_bakiyelerle_tutarli(ornek):
    dersler, odemeler, bakiye = ornek
    kpi = analiz.ozet_kpi(dersler, odemeler, bugun="2026-03-15")
    assert kpi["toplam_alacak"] == bakiye["kalan_borc"].clip(lower=0).sum()


def test_bos_veri_hata_vermez(con):
    dersler, odemeler, _ = analiz.tablolari_yukle(con)
    assert analiz.aylik_ozet(dersler, odemeler).empty
    assert analiz.alacak_yaslandirma(dersler, odemeler).empty
    assert analiz.ogrenci_karlilik(dersler, odemeler).empty


def test_ornek_veri_uretilir(tmp_path):
    from ornek_veri import uret
    c = db.baglan(uret(tmp_path / "ornek.db", ay=6))
    assert len(db.ogrencileri_listele(c, sadece_aktif=False)) == 8
    assert len(db.dersleri_listele(c)) > 50
