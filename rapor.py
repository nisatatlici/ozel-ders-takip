"""pandas ile analiz: aylık gelir/tahsilat, öğrenci bakiyeleri, Excel ve grafik çıktısı.

Tek başına çalıştır:  python rapor.py
"""
from datetime import date
from pathlib import Path

import pandas as pd

import db

CIKTI = Path(__file__).parent / "raporlar"


def tablolari_yukle(con):
    """SQL'den pandas DataFrame'lerine."""
    dersler = pd.read_sql_query(
        "SELECT d.*, o.ad FROM dersler d JOIN ogrenciler o ON o.id = d.ogrenci_id", con, parse_dates=["tarih"])
    odemeler = pd.read_sql_query(
        "SELECT p.*, o.ad FROM odemeler p JOIN ogrenciler o ON o.id = p.ogrenci_id", con, parse_dates=["tarih"])
    bakiye = pd.read_sql_query("SELECT * FROM v_bakiye ORDER BY kalan_borc DESC", con)
    return dersler, odemeler, bakiye


def aylik_ozet(dersler, odemeler):
    """Her ay: ders saati, hak edilen gelir, tahsilat, tahsilat oranı ve kümülatif açık."""
    gelir = (dersler.assign(ay=dersler["tarih"].dt.to_period("M"))
             .groupby("ay").agg(ders_sayisi=("id", "count"), saat=("sure_saat", "sum"), gelir=("ucret", "sum")))
    tahsilat = (odemeler.assign(ay=odemeler["tarih"].dt.to_period("M"))
                .groupby("ay").agg(tahsilat=("tutar", "sum")))
    ozet = gelir.join(tahsilat, how="outer").fillna(0).sort_index()
    ozet["tahsilat_orani_%"] = (100 * ozet["tahsilat"] / ozet["gelir"].where(ozet["gelir"] > 0)).round(1)
    ozet["kumulatif_alacak"] = (ozet["gelir"] - ozet["tahsilat"]).cumsum()
    ozet.index = ozet.index.astype(str)
    return ozet


def ogrenci_aylik_pivot(dersler):
    """Satır: öğrenci, sütun: ay, değer: ders saati."""
    if dersler.empty:
        return pd.DataFrame()
    return (dersler.assign(ay=dersler["tarih"].dt.strftime("%Y-%m"))
            .pivot_table(index="ad", columns="ay", values="sure_saat", aggfunc="sum", fill_value=0))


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
    ax.plot(list(x), ozet["kumulatif_alacak"], color="black", marker="o", label="Birikmiş alacak")
    ax.set_xticks(list(x), ozet.index, rotation=45)
    ax.set_ylabel("₺")
    ax.set_title("Aylık gelir ve tahsilat")
    ax.legend(loc="upper left")
    fig.tight_layout()
    fig.savefig(dosya, dpi=120)
    plt.close(fig)
    return dosya


def excel_rapor(con):
    dersler, odemeler, bakiye = tablolari_yukle(con)
    if dersler.empty and odemeler.empty:
        print("  Henüz ders veya ödeme kaydı yok.")
        return None
    CIKTI.mkdir(exist_ok=True)
    ozet = aylik_ozet(dersler, odemeler)
    dosya = CIKTI / f"rapor_{date.today().isoformat()}.xlsx"
    with pd.ExcelWriter(dosya) as w:
        ozet.to_excel(w, sheet_name="Aylık özet")
        bakiye.to_excel(w, sheet_name="Bakiyeler", index=False)
        ogrenci_aylik_pivot(dersler).to_excel(w, sheet_name="Öğrenci x ay (saat)")
        dersler.drop(columns=["ogrenci_id"]).sort_values("tarih").to_excel(w, sheet_name="Dersler", index=False)
        odemeler.drop(columns=["ogrenci_id"]).sort_values("tarih").to_excel(w, sheet_name="Ödemeler", index=False)
    print(f"✓ Excel rapor: {dosya}")
    png = grafik_ciz(ozet, CIKTI / f"grafik_{date.today().isoformat()}.png")
    if png:
        print(f"✓ Grafik: {png}")
    print("\nAylık özet:")
    print(ozet.to_string())
    return dosya


if __name__ == "__main__":
    excel_rapor(db.baglan())
