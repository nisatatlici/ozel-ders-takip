"""Özel Ders Takip - terminal menüsü.

Çalıştır:  python app.py
"""
from datetime import date

import db


def tl(x):
    return f"{x:,.2f} ₺".replace(",", "X").replace(".", ",").replace("X", ".")


def sor(mesaj, tip=str, varsayilan=None, bos_olabilir=False):
    """Kullanıcıdan değer ister; hatalı girişte tekrar sorar."""
    ek = f" [{varsayilan}]" if varsayilan is not None else ""
    while True:
        cevap = input(f"{mesaj}{ek}: ").strip()
        if tip is float:
            cevap = cevap.replace(",", ".")   # 1,5 yazılırsa 1.5 olarak al
        if not cevap:
            if varsayilan is not None:
                return varsayilan
            if bos_olabilir:
                return None
            print("  Boş bırakılamaz.")
            continue
        try:
            deger = tip(cevap)
            if tip is float and deger < 0:
                raise ValueError
            return deger
        except ValueError:
            print("  Geçersiz değer, tekrar dene.")


def tarih_sor(mesaj="Tarih (YYYY-AA-GG)"):
    while True:
        t = sor(mesaj, varsayilan=date.today().isoformat())
        try:
            return date.fromisoformat(t).isoformat()
        except ValueError:
            print("  Tarih YYYY-AA-GG biçiminde olmalı, örn. 2026-12-17")


def ogrenci_sec(con):
    ogrenciler = db.ogrencileri_listele(con)
    if not ogrenciler:
        print("Önce öğrenci eklemelisin.")
        return None
    for o in ogrenciler:
        print(f"  {o['id']:>3}) {o['ad']}  ({tl(o['saatlik_ucret'])}/saat)")
    while True:
        secim = sor("Öğrenci no", int)
        if any(o["id"] == secim for o in ogrenciler):
            return secim
        print("  Listede yok.")


def tablo_yazdir(satirlar, basliklar, para_sutunlari=()):
    if not satirlar:
        print("  (kayıt yok)")
        return
    veri = [[tl(r[i]) if i in para_sutunlari else ("" if r[i] is None else str(r[i]))
             for i in range(len(basliklar))] for r in satirlar]
    genislik = [max(len(b), *(len(v[i]) for v in veri)) for i, b in enumerate(basliklar)]
    print("  " + "  ".join(b.ljust(g) for b, g in zip(basliklar, genislik)))
    print("  " + "  ".join("-" * g for g in genislik))
    for v in veri:
        print("  " + "  ".join(x.ljust(g) for x, g in zip(v, genislik)))


# ---------- Menü işlemleri ----------
def ogrenci_ekle(con):
    ad = sor("Ad soyad")
    ucret = sor("Saatlik ücret (₺)", float)
    tel = sor("Telefon", bos_olabilir=True)
    db.ogrenci_ekle(con, ad, ucret, tel)
    print(f"✓ {ad} eklendi.")


def ders_ekle(con):
    oid = ogrenci_sec(con)
    if oid is None:
        return
    ogr = db.ogrenci_getir(con, oid)
    tarih = tarih_sor()
    sure = sor("Süre (saat)", float, varsayilan=1.0)
    ucret = sor("Ücret (₺)", float, varsayilan=round(ogr["saatlik_ucret"] * sure, 2))
    konu = sor("Konu", bos_olabilir=True)
    db.ders_ekle(con, oid, tarih, sure, ucret, konu)
    print(f"✓ Ders kaydedildi: {ogr['ad']}, {sure} saat, {tl(ucret)}")


def odeme_ekle(con):
    oid = ogrenci_sec(con)
    if oid is None:
        return
    bakiye = next(b for b in db.bakiyeler(con) if b["id"] == oid)
    print(f"  Güncel borç: {tl(bakiye['kalan_borc'])}")
    tarih = tarih_sor()
    tutar = sor("Tutar (₺)", float, varsayilan=bakiye["kalan_borc"] if bakiye["kalan_borc"] > 0 else None)
    yontem = sor("Yöntem (nakit/havale...)", bos_olabilir=True)
    db.odeme_ekle(con, oid, tarih, tutar, yontem)
    print(f"✓ Ödeme kaydedildi. Kalan borç: {tl(bakiye['kalan_borc'] - tutar)}")


def bakiye_goster(con):
    satirlar = db.bakiyeler(con)
    tablo_yazdir(satirlar, ["id", "ad", "saatlik_ucret", "toplam_saat", "toplam_ucret", "toplam_odeme", "kalan_borc"],
                 para_sutunlari=(2, 4, 5, 6))
    print(f"\n  Toplam alacak: {tl(sum(max(r['kalan_borc'], 0) for r in satirlar))}")


def dersleri_goster(con):
    ay = sor("Ay filtresi (YYYY-AA, boş = hepsi)", bos_olabilir=True)
    satirlar = db.dersleri_listele(con, ay=ay)
    tablo_yazdir(satirlar, ["id", "tarih", "ad", "sure_saat", "ucret", "konu"], para_sutunlari=(4,))
    if satirlar:
        print(f"\n  Toplam: {sum(r['sure_saat'] for r in satirlar)} saat, {tl(sum(r['ucret'] for r in satirlar))}")


def odemeleri_goster(con):
    ay = sor("Ay filtresi (YYYY-AA, boş = hepsi)", bos_olabilir=True)
    satirlar = db.odemeleri_listele(con, ay=ay)
    tablo_yazdir(satirlar, ["id", "tarih", "ad", "tutar", "yontem"], para_sutunlari=(3,))
    if satirlar:
        print(f"\n  Toplam: {tl(sum(r['tutar'] for r in satirlar))}")


def kayit_sil(con):
    tur = sor("Ne silinecek? (d = ders, o = ödeme)")
    tablo = {"d": "dersler", "o": "odemeler"}.get(tur.lower())
    if not tablo:
        print("  d veya o yaz.")
        return
    kid = sor("Kayıt id", int)
    if sor(f"{kid} numaralı kayıt silinsin mi? (e/h)").lower() == "e":
        print("✓ Silindi." if db.kayit_sil(con, tablo, kid) else "  Bu id ile kayıt yok.")


def ogrenci_duzenle(con):
    oid = ogrenci_sec(con)
    if oid is None:
        return
    ogr = db.ogrenci_getir(con, oid)
    yeni = sor("Yeni saatlik ücret (₺)", float, varsayilan=ogr["saatlik_ucret"])
    aktif = sor("Ders almaya devam ediyor mu? (e/h)", varsayilan="e").lower() == "e"
    db.ogrenci_guncelle(con, oid, saatlik_ucret=yeni, aktif=aktif)
    print("✓ Güncellendi. (Eski derslerin ücreti değişmez.)")


def rapor(con):
    try:
        import rapor as r
    except ImportError as e:
        print(f"  Rapor için paketler eksik ({e.name}). Kur: pip install -r requirements.txt")
        return
    r.excel_rapor(con)


MENU = [
    ("Öğrenci ekle", ogrenci_ekle),
    ("Ders ekle", ders_ekle),
    ("Ödeme ekle", odeme_ekle),
    ("Bakiyeler (kim ne kadar borçlu)", bakiye_goster),
    ("Dersleri listele", dersleri_goster),
    ("Ödemeleri listele", odemeleri_goster),
    ("Öğrenci düzenle (ücret / aktiflik)", ogrenci_duzenle),
    ("Ders veya ödeme sil", kayit_sil),
    ("Excel rapor + grafik oluştur (pandas)", rapor),
]


def main():
    con = db.baglan()
    while True:
        print("\n===== ÖZEL DERS TAKİP =====")
        for i, (ad, _) in enumerate(MENU, 1):
            print(f"  {i}) {ad}")
        print("  0) Çıkış")
        secim = input("Seçim: ").strip()
        if secim == "0":
            break
        if secim.isdigit() and 1 <= int(secim) <= len(MENU):
            print()
            try:
                MENU[int(secim) - 1][1](con)
            except KeyboardInterrupt:
                print("\n  İptal edildi.")
        else:
            print("  Geçersiz seçim.")
    con.close()


if __name__ == "__main__":
    main()
