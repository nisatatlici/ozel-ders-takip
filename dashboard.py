"""Streamlit dashboard.

Çalıştır:  streamlit run dashboard.py
"""
import io
from datetime import date

import altair as alt
import streamlit as st

import analiz
import db
import rapor
from ornek_veri import ORNEK_DB, uret

st.set_page_config(page_title="Özel Ders Takip", page_icon="📚", layout="wide")


def tl(x):
    return f"{x:,.0f} ₺".replace(",", ".")


# ---------- Veri kaynağı ----------
with st.sidebar:
    st.header("📚 Özel Ders Takip")
    kaynak = st.radio("Veri", ["Benim verilerim", "Örnek veri (demo)"],
                      help="Örnek veri uydurmadır, denemek ve ekran görüntüsü için.")
    if kaynak.startswith("Örnek"):
        if not ORNEK_DB.exists() or st.button("Örnek veriyi yeniden üret"):
            uret()
        yol = ORNEK_DB
    else:
        yol = db.DB_YOLU
    st.caption(f"Dosya: `{yol.name}`")

con = db.baglan(yol)
dersler, odemeler, bakiye = analiz.tablolari_yukle(con)

st.title("Gelir ve tahsilat paneli")

sekme_genel, sekme_ogr, sekme_ekle, sekme_veri = st.tabs(
    ["📊 Genel bakış", "👩‍🎓 Öğrenciler", "➕ Kayıt ekle", "🗂️ Veriler"])

# ---------- Genel bakış ----------
with sekme_genel:
    if dersler.empty:
        st.info("Henüz ders kaydı yok. **Kayıt ekle** sekmesinden başla ya da soldan örnek veriyi seç.")
    else:
        kpi = analiz.ozet_kpi(dersler, odemeler)
        c = st.columns(6)
        c[0].metric("Bu ay ders saati", f"{kpi['bu_ay_saat']:g}")
        c[1].metric("Bu ay gelir", tl(kpi["bu_ay_gelir"]))
        c[2].metric("Bu ay tahsilat", tl(kpi["bu_ay_tahsilat"]))
        c[3].metric("Toplam alacak", tl(kpi["toplam_alacak"]))
        c[4].metric("Tahsilat oranı", f"%{kpi['tahsilat_orani']:.1f}")
        c[5].metric("Ort. ödeme gecikmesi", f"{kpi['ort_gecikme_gun']:.0f} gün")

        ozet = analiz.aylik_ozet(dersler, odemeler)
        sol, sag = st.columns([3, 2])
        with sol:
            st.subheader("Aylık gelir, tahsilat ve tahmin")
            tahmin = analiz.gelir_tahmini(ozet)
            uzun = ozet.reset_index().melt(id_vars="ay", value_vars=["gelir", "tahsilat"],
                                           var_name="seri", value_name="tutar")
            cubuk = alt.Chart(uzun).mark_bar().encode(
                x=alt.X("ay:N", title=None), xOffset="seri:N",
                y=alt.Y("tutar:Q", title="₺"),
                color=alt.Color("seri:N", title=None,
                                scale=alt.Scale(domain=["gelir", "tahsilat"], range=["#4C78A8", "#72B7B2"])),
                tooltip=["ay", "seri", alt.Tooltip("tutar:Q", format=",.0f")])
            cizgi = alt.Chart(tahmin[tahmin["tur"] == "tahmin"]).mark_line(
                point=True, strokeDash=[6, 4], color="#E45756").encode(
                x="ay:N", y="gelir:Q", tooltip=["ay", alt.Tooltip("gelir:Q", format=",.0f", title="tahmin")])
            st.altair_chart(cubuk + cizgi, use_container_width=True)
            st.caption("Kesikli kırmızı çizgi: son 6 tamamlanmış aya göre doğrusal gelir tahmini.")
        with sag:
            st.subheader("Alacak yaşlandırma")
            yas = analiz.alacak_yaslandirma(dersler, odemeler)
            if yas.empty:
                st.success("Bekleyen alacak yok 🎉")
            else:
                yas_uzun = (yas.drop(columns="toplam").reset_index()
                            .melt(id_vars="ad", var_name="aralik", value_name="tutar"))
                st.altair_chart(alt.Chart(yas_uzun[yas_uzun["tutar"] > 0]).mark_bar().encode(
                    y=alt.Y("ad:N", sort="-x", title=None), x=alt.X("tutar:Q", title="₺"),
                    color=alt.Color("aralik:N", title="Bekleme süresi",
                                    sort=analiz.YASLANDIRMA_ETIKETLERI,
                                    scale=alt.Scale(domain=analiz.YASLANDIRMA_ETIKETLERI,
                                                    range=["#9ecae9", "#f2cf5b", "#f58518", "#e45756"])),
                    tooltip=["ad", "aralik", alt.Tooltip("tutar:Q", format=",.0f")]),
                    use_container_width=True)
                st.caption("Ödemeler önce en eski derse sayılır (FIFO).")

        st.subheader("Aylık özet tablosu")
        st.dataframe(ozet, use_container_width=True)

# ---------- Öğrenciler ----------
with sekme_ogr:
    if dersler.empty:
        st.info("Henüz veri yok.")
    else:
        kar = analiz.ogrenci_karlilik(dersler, odemeler)
        st.subheader("Öğrenci bazında gelir ve tahsilat")
        st.dataframe(kar, use_container_width=True, column_config={
            "gelir": st.column_config.NumberColumn(format="%.0f ₺"),
            "tahsilat": st.column_config.NumberColumn(format="%.0f ₺"),
            "efektif_saatlik_ucret": st.column_config.NumberColumn(format="%.0f ₺"),
            "gelir_payi_%": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%.1f%%"),
            "ilk_ders": st.column_config.DateColumn(format="DD.MM.YYYY"),
            "son_ders": st.column_config.DateColumn(format="DD.MM.YYYY"),
        })
        sol, sag = st.columns(2)
        with sol:
            st.subheader("Gelir payı")
            st.altair_chart(alt.Chart(kar.reset_index()).mark_bar().encode(
                x=alt.X("gelir:Q", title="₺"), y=alt.Y("ad:N", sort="-x", title=None),
                tooltip=["ad", alt.Tooltip("gelir:Q", format=",.0f"), "gelir_payi_%"]),
                use_container_width=True)
        with sag:
            st.subheader("Ortalama ödeme gecikmesi (gün)")
            st.altair_chart(alt.Chart(kar.reset_index()).mark_bar(color="#F58518").encode(
                x=alt.X("ort_gecikme_gun:Q", title="gün"), y=alt.Y("ad:N", sort="-x", title=None),
                tooltip=["ad", "ort_gecikme_gun"]), use_container_width=True)

# ---------- Kayıt ekle ----------
with sekme_ekle:
    ogrenciler = db.ogrencileri_listele(con)
    secenek = {o["ad"]: o for o in ogrenciler}
    k1, k2, k3 = st.columns(3)
    with k1, st.form("ogrenci", clear_on_submit=True):
        st.subheader("Öğrenci")
        ad = st.text_input("Ad soyad")
        ucret = st.number_input("Saatlik ücret (₺)", min_value=0.0, step=50.0)
        tel = st.text_input("Telefon")
        if st.form_submit_button("Ekle") and ad.strip():
            db.ogrenci_ekle(con, ad.strip(), ucret, tel or None)
            st.success(f"{ad} eklendi")
            st.rerun()
    with k2, st.form("ders", clear_on_submit=True):
        st.subheader("Ders")
        secilen = st.selectbox("Öğrenci", list(secenek), index=0 if secenek else None,
                               placeholder="Önce öğrenci ekle", key=f"ders_ogr_{yol.name}_{len(secenek)}")
        tarih = st.date_input("Tarih", date.today(), format="DD.MM.YYYY", key="ders_tarih")
        sure = st.number_input("Süre (saat)", min_value=0.25, value=1.0, step=0.25)
        ozel = st.number_input("Ücret (₺) — boş bırakırsan saatlik ücret × süre", min_value=0.0, value=None)
        konu = st.text_input("Konu")
        if st.form_submit_button("Ekle") and secilen:
            db.ders_ekle(con, secenek[secilen]["id"], tarih.isoformat(), sure, ozel, konu or None)
            st.success("Ders eklendi")
            st.rerun()
    with k3, st.form("odeme", clear_on_submit=True):
        st.subheader("Ödeme")
        secilen = st.selectbox("Öğrenci", list(secenek), index=0 if secenek else None,
                               placeholder="Önce öğrenci ekle", key=f"odeme_ogr_{yol.name}_{len(secenek)}")
        tarih = st.date_input("Tarih", date.today(), format="DD.MM.YYYY", key="odeme_tarih")
        tutar = st.number_input("Tutar (₺)", min_value=0.0, step=100.0)
        yontem = st.selectbox("Yöntem", ["nakit", "havale", "diğer"])
        if st.form_submit_button("Ekle") and secilen and tutar > 0:
            db.odeme_ekle(con, secenek[secilen]["id"], tarih.isoformat(), tutar, yontem)
            st.success("Ödeme eklendi")
            st.rerun()

# ---------- Veriler ----------
with sekme_veri:
    st.subheader("Bakiyeler")
    st.dataframe(bakiye, use_container_width=True, hide_index=True)
    sol, sag = st.columns(2)
    sol.subheader("Dersler")
    sol.dataframe(dersler.drop(columns="ogrenci_id").sort_values("tarih", ascending=False),
                  use_container_width=True, hide_index=True)
    sag.subheader("Ödemeler")
    sag.dataframe(odemeler.drop(columns="ogrenci_id").sort_values("tarih", ascending=False),
                  use_container_width=True, hide_index=True)

    if not dersler.empty:
        tampon = rapor.excel_olustur(io.BytesIO(), dersler, odemeler, bakiye)
        st.download_button("Excel raporu indir", tampon.getvalue(),
                           file_name=f"ozel_ders_rapor_{date.today()}.xlsx")
