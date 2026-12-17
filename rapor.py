"""Excel raporu ve grafik üretir. Hesaplamalar analiz.py'de.

Tek başına çalıştır:  python rapor.py
"""
from datetime import date
from pathlib import Path

import pandas as pd

import analiz
import db

CIKTI = Path(__file__).parent / "raporlar"


def grafik_ciz(ozet, dosya):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("  matplotlib yok, grafik atlandı.")
        return None
    fig, ax = plt.subplots(figsize=(9, 4.5))
    x = range(len(ozet))
    ax.bar([i - 0.2 for i in x], ozet["gelir"], width=0.4, label="Hak edilen gelir")
    ax.bar([i + 0.2 for i in x], ozet["tahsilat"], width=0.4, label="Tahsilat")
    ax.plot(list(x), ozet["birikmis_alacak"], color="black", marker="o", label="Birikmiş alacak")
    ax.set_xticks(list(x), ozet.index, rotation=45)
    ax.set_ylabel("₺")
    ax.set_title("Aylık gelir ve tahsilat")
    ax.legend(loc="upper left")
    fig.tight_layout()
    fig.savefig(dosya, dpi=120)
    plt.close(fig)
    return dosya


def excel_olustur(hedef, dersler, odemeler, bakiye):
    """Tüm analizleri sayfa sayfa Excel'e yazar. hedef: dosya yolu ya da BytesIO."""
    ozet = analiz.aylik_ozet(dersler, odemeler)
    with pd.ExcelWriter(hedef) as w:
        ozet.to_excel(w, sheet_name="Aylık özet")
        analiz.ogrenci_karlilik(dersler, odemeler).to_excel(w, sheet_name="Öğrenci kârlılık")
        analiz.alacak_yaslandirma(dersler, odemeler).to_excel(w, sheet_name="Alacak yaşlandırma")
        analiz.gelir_tahmini(ozet).to_excel(w, sheet_name="Gelir tahmini", index=False)
        bakiye.to_excel(w, sheet_name="Bakiyeler", index=False)
        dersler.drop(columns=["ogrenci_id"]).sort_values("tarih").to_excel(w, sheet_name="Dersler", index=False)
        odemeler.drop(columns=["ogrenci_id"]).sort_values("tarih").to_excel(w, sheet_name="Ödemeler", index=False)
    return hedef


def excel_rapor(con):
    dersler, odemeler, bakiye = analiz.tablolari_yukle(con)
    if dersler.empty and odemeler.empty:
        print("  Henüz ders veya ödeme kaydı yok.")
        return None
    CIKTI.mkdir(exist_ok=True)
    ozet = analiz.aylik_ozet(dersler, odemeler)
    dosya = CIKTI / f"rapor_{date.today().isoformat()}.xlsx"
    excel_olustur(dosya, dersler, odemeler, bakiye)
    print(f"✓ Excel rapor: {dosya}")
    png = grafik_ciz(ozet, CIKTI / f"grafik_{date.today().isoformat()}.png")
    if png:
        print(f"✓ Grafik: {png}")
    print("\nAylık özet:")
    print(ozet.to_string())
    return dosya


if __name__ == "__main__":
    excel_rapor(db.baglan())
