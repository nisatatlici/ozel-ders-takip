-- Örnek analiz sorguları. Çalıştırmak için:
--   sqlite3 ozel_ders.db < sql/ornek_sorgular.sql
-- ya da DB Browser for SQLite ile açıp tek tek dene.

.headers on
.mode column

-- 1) Borcu olan öğrenciler, en çok borçludan başlayarak
SELECT ad, toplam_saat, toplam_ucret, toplam_odeme, kalan_borc
FROM v_bakiye
WHERE kalan_borc > 0
ORDER BY kalan_borc DESC;

-- 2) Aylık gelir (hak edilen) ve tahsilat
WITH aylik_gelir AS (
    SELECT strftime('%Y-%m', tarih) AS ay, SUM(sure_saat) AS saat, SUM(ucret) AS gelir
    FROM dersler GROUP BY ay
),
aylik_tahsilat AS (
    SELECT strftime('%Y-%m', tarih) AS ay, SUM(tutar) AS tahsilat
    FROM odemeler GROUP BY ay
)
SELECT g.ay, g.saat, g.gelir, COALESCE(t.tahsilat, 0) AS tahsilat
FROM aylik_gelir g
LEFT JOIN aylik_tahsilat t ON t.ay = g.ay
ORDER BY g.ay;

-- 3) Öğrenci başına ortalama saatlik kazanç (indirim yaptığın dersler bunu düşürür)
SELECT o.ad,
       ROUND(SUM(d.ucret) / SUM(d.sure_saat), 2) AS ort_saatlik,
       o.saatlik_ucret AS liste_ucreti
FROM dersler d JOIN ogrenciler o ON o.id = d.ogrenci_id
GROUP BY o.id
ORDER BY ort_saatlik DESC;

-- 4) Gelirin öğrencilere dağılımı (yüzde pay) - window function örneği
SELECT o.ad,
       SUM(d.ucret) AS gelir,
       ROUND(100.0 * SUM(d.ucret) / SUM(SUM(d.ucret)) OVER (), 1) AS yuzde_pay
FROM dersler d JOIN ogrenciler o ON o.id = d.ogrenci_id
GROUP BY o.id
ORDER BY gelir DESC;

-- 5) Son ödemesinin üzerinden 30 günden fazla geçmiş ve borcu olanlar
SELECT b.ad, b.kalan_borc, MAX(p.tarih) AS son_odeme
FROM v_bakiye b
LEFT JOIN odemeler p ON p.ogrenci_id = b.id
WHERE b.kalan_borc > 0
GROUP BY b.id
HAVING son_odeme IS NULL OR julianday('now') - julianday(son_odeme) > 30;
