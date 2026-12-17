-- Özel Ders Takip veritabanı şeması (SQLite)
-- Para tutarları TL cinsinden REAL olarak tutulur.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS ogrenciler (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    ad            TEXT    NOT NULL,
    saatlik_ucret REAL    NOT NULL CHECK (saatlik_ucret >= 0),
    telefon       TEXT,
    aktif         INTEGER NOT NULL DEFAULT 1,          -- 1: ders alıyor, 0: bıraktı
    kayit_tarihi  TEXT    NOT NULL DEFAULT (date('now'))
);

CREATE TABLE IF NOT EXISTS dersler (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    ogrenci_id  INTEGER NOT NULL REFERENCES ogrenciler(id) ON DELETE CASCADE,
    tarih       TEXT    NOT NULL,                       -- YYYY-AA-GG
    sure_saat   REAL    NOT NULL CHECK (sure_saat > 0),
    ucret       REAL    NOT NULL CHECK (ucret >= 0),    -- dersin toplam ücreti
    konu        TEXT
);

CREATE TABLE IF NOT EXISTS odemeler (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    ogrenci_id  INTEGER NOT NULL REFERENCES ogrenciler(id) ON DELETE CASCADE,
    tarih       TEXT    NOT NULL,
    tutar       REAL    NOT NULL CHECK (tutar > 0),
    yontem      TEXT                                     -- nakit, havale, ...
);

CREATE INDEX IF NOT EXISTS idx_dersler_ogrenci  ON dersler(ogrenci_id, tarih);
CREATE INDEX IF NOT EXISTS idx_odemeler_ogrenci ON odemeler(ogrenci_id, tarih);

-- Her öğrencinin toplam ders ücreti, ödediği ve kalan borcu.
-- Alt sorgularla topluyoruz; iki tabloyu doğrudan JOIN'lemek satırları çoğaltıp
-- toplamları yanlış yapardı (klasik "fan-out" hatası).
CREATE VIEW IF NOT EXISTS v_bakiye AS
SELECT
    o.id,
    o.ad,
    o.saatlik_ucret,
    COALESCE(d.toplam_saat, 0)                          AS toplam_saat,
    COALESCE(d.toplam_ucret, 0)                         AS toplam_ucret,
    COALESCE(p.toplam_odeme, 0)                         AS toplam_odeme,
    COALESCE(d.toplam_ucret, 0) - COALESCE(p.toplam_odeme, 0) AS kalan_borc
FROM ogrenciler o
LEFT JOIN (SELECT ogrenci_id, SUM(sure_saat) AS toplam_saat, SUM(ucret) AS toplam_ucret
           FROM dersler GROUP BY ogrenci_id) d ON d.ogrenci_id = o.id
LEFT JOIN (SELECT ogrenci_id, SUM(tutar) AS toplam_odeme
           FROM odemeler GROUP BY ogrenci_id) p ON p.ogrenci_id = o.id;
