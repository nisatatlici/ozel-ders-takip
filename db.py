"""Veritabanı işlemleri: bağlantı, tablo kurulumu ve kayıt ekleme/sorgulama fonksiyonları."""
import sqlite3
from pathlib import Path

KLASOR = Path(__file__).parent
DB_YOLU = KLASOR / "ozel_ders.db"
SEMA_YOLU = KLASOR / "sql" / "schema.sql"


def baglan(yol=DB_YOLU):
    """Veritabanına bağlanır, tablolar yoksa oluşturur."""
    con = sqlite3.connect(yol)
    con.row_factory = sqlite3.Row          # satırlara isimle erişim: satir["ad"]
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript(SEMA_YOLU.read_text(encoding="utf-8"))
    return con


# ---------- Öğrenciler ----------
def ogrenci_ekle(con, ad, saatlik_ucret, telefon=None):
    cur = con.execute(
        "INSERT INTO ogrenciler (ad, saatlik_ucret, telefon) VALUES (?, ?, ?)",
        (ad, saatlik_ucret, telefon),
    )
    con.commit()
    return cur.lastrowid


def ogrencileri_listele(con, sadece_aktif=True):
    sql = "SELECT * FROM ogrenciler"
    if sadece_aktif:
        sql += " WHERE aktif = 1"
    return con.execute(sql + " ORDER BY ad").fetchall()


def ogrenci_getir(con, ogrenci_id):
    return con.execute("SELECT * FROM ogrenciler WHERE id = ?", (ogrenci_id,)).fetchone()


def ogrenci_guncelle(con, ogrenci_id, saatlik_ucret=None, aktif=None):
    if saatlik_ucret is not None:
        con.execute("UPDATE ogrenciler SET saatlik_ucret = ? WHERE id = ?", (saatlik_ucret, ogrenci_id))
    if aktif is not None:
        con.execute("UPDATE ogrenciler SET aktif = ? WHERE id = ?", (int(aktif), ogrenci_id))
    con.commit()


# ---------- Dersler ----------
def ders_ekle(con, ogrenci_id, tarih, sure_saat, ucret=None, konu=None):
    """Ücret verilmezse öğrencinin saatlik ücreti x süre olarak hesaplanır."""
    if ucret is None:
        ogr = ogrenci_getir(con, ogrenci_id)
        if ogr is None:
            raise ValueError(f"{ogrenci_id} numaralı öğrenci yok")
        ucret = round(ogr["saatlik_ucret"] * sure_saat, 2)
    cur = con.execute(
        "INSERT INTO dersler (ogrenci_id, tarih, sure_saat, ucret, konu) VALUES (?, ?, ?, ?, ?)",
        (ogrenci_id, tarih, sure_saat, ucret, konu),
    )
    con.commit()
    return cur.lastrowid


def dersleri_listele(con, ogrenci_id=None, ay=None):
    """ay: 'YYYY-AA' biçiminde, örn. '2026-12'."""
    sql = """SELECT d.id, d.tarih, o.ad, d.sure_saat, d.ucret, d.konu
             FROM dersler d JOIN ogrenciler o ON o.id = d.ogrenci_id WHERE 1=1"""
    params = []
    if ogrenci_id:
        sql += " AND d.ogrenci_id = ?"
        params.append(ogrenci_id)
    if ay:
        sql += " AND strftime('%Y-%m', d.tarih) = ?"
        params.append(ay)
    return con.execute(sql + " ORDER BY d.tarih DESC", params).fetchall()


# ---------- Ödemeler ----------
def odeme_ekle(con, ogrenci_id, tarih, tutar, yontem=None):
    cur = con.execute(
        "INSERT INTO odemeler (ogrenci_id, tarih, tutar, yontem) VALUES (?, ?, ?, ?)",
        (ogrenci_id, tarih, tutar, yontem),
    )
    con.commit()
    return cur.lastrowid


def odemeleri_listele(con, ogrenci_id=None, ay=None):
    sql = """SELECT p.id, p.tarih, o.ad, p.tutar, p.yontem
             FROM odemeler p JOIN ogrenciler o ON o.id = p.ogrenci_id WHERE 1=1"""
    params = []
    if ogrenci_id:
        sql += " AND p.ogrenci_id = ?"
        params.append(ogrenci_id)
    if ay:
        sql += " AND strftime('%Y-%m', p.tarih) = ?"
        params.append(ay)
    return con.execute(sql + " ORDER BY p.tarih DESC", params).fetchall()


def kayit_sil(con, tablo, kayit_id):
    if tablo not in ("dersler", "odemeler"):
        raise ValueError("Sadece ders veya ödeme silinebilir")
    cur = con.execute(f"DELETE FROM {tablo} WHERE id = ?", (kayit_id,))
    con.commit()
    return cur.rowcount


# ---------- Bakiye ----------
def bakiyeler(con):
    return con.execute("SELECT * FROM v_bakiye ORDER BY kalan_borc DESC, ad").fetchall()
