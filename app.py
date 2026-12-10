"""Dashboard BI penggunaan AI generatif - mahasiswa Sistem Informasi.
Jalankan: streamlit run app.py
"""
import pandas as pd
import plotly.express as px
import streamlit as st

from etl import jalankan_etl

N_MIN = 10  # batas n kecil (K-06)
BUTIR = {
    "q4": "Q4 Memahami materi sulit", "q5": "Q5 Penjelasan mudah dipahami",
    "q6": "Q6 Contoh membantu penerapan", "q7": "Q7 Memahami langkah penyelesaian",
    "q8": "Q8 Dapat menjelaskan kembali",
}
BUTIR_B = {"q9": "Q9 AI sebagai alat bantu belajar", "q10": "Q10 Memeriksa kembali jawaban AI"}

st.set_page_config(page_title="Dashboard BI Penggunaan AI Generatif", layout="wide")


def kategori(x):
    return ("Sangat rendah" if x <= 1.8 else "Rendah" if x <= 2.6 else "Sedang" if x <= 3.4
            else "Tinggi" if x <= 4.2 else "Sangat tinggi")


@st.cache_data(show_spinner=False)
def muat(sumber):
    return jalankan_etl(sumber)


# ---------------- sumber data (K-01) ----------------
st.sidebar.title("Dashboard BI")
unggah = st.sidebar.file_uploader("Perbarui data (CSV ekspor Google Form)", type="csv")
if unggah is not None:
    mart, log = muat(pd.read_csv(unggah))
else:
    mart, log = muat("data/data_uji.csv")

F = mart["Fact_Respon"].merge(mart["Dim_Semester"], on="id_semester").merge(mart["Dim_Frekuensi"], on="id_frekuensi")
AI = mart["Bridge_AI"].merge(mart["Dim_AI"], on="id_ai")
TJ = mart["Bridge_Tujuan"].merge(mart["Dim_Tujuan"], on="id_tujuan")
KD = mart["Bridge_Kendala"].merge(mart["Dim_Kendala"], on="id_kendala")

# ---------------- filter global (K-05) ----------------
st.sidebar.subheader("Filter")
f_sem = st.sidebar.multiselect("Semester", mart["Dim_Semester"].semester.tolist(), default=mart["Dim_Semester"].semester.tolist())
f_frek = st.sidebar.multiselect("Frekuensi penggunaan", mart["Dim_Frekuensi"].label_frekuensi.tolist(), default=mart["Dim_Frekuensi"].label_frekuensi.tolist())
f_ai = st.sidebar.multiselect("Jenis AI (pernah digunakan)", mart["Dim_AI"].nama_ai.tolist(), default=mart["Dim_AI"].nama_ai.tolist())
statuses = sorted(F.status.unique())
f_status = statuses
if len(statuses) > 1 or statuses[0] != "Tidak ditandai":
    f_status = st.sidebar.multiselect("Sumber data", statuses, default=statuses)

d = F[F.semester.isin(f_sem) & F.label_frekuensi.isin(f_frek) & F.status.isin(f_status)]
d = d[d.id_respon.isin(AI[AI.nama_ai.isin(f_ai)].id_respon)]
ids = set(d.id_respon)
ai_f, tj_f, kd_f = AI[AI.id_respon.isin(ids)], TJ[TJ.id_respon.isin(ids)], KD[KD.id_respon.isin(ids)]
n = len(d)

halaman = st.sidebar.radio("Halaman", ["Ringkasan", "Pola Penggunaan", "Pemahaman Materi", "Verifikasi, Risiko, dan Kendala"])

# ---------------- penanda data uji dan n (K-06) ----------------
st.title("Penggunaan AI Generatif oleh Mahasiswa Sistem Informasi")
if (F.status == "Simulasi").any():
    ns = int((F.status == "Simulasi").sum())
    st.warning(f"DATA UJI: dari {len(F)} baris pada data mart, {ns} baris adalah data simulasi untuk menguji sistem. "
               "Angka pada dashboard ini bukan temuan penelitian.")
st.caption(f"Jumlah responden terfilter: n = {n}")
if n == 0:
    st.error("Tidak ada responden pada kombinasi filter ini.")
    st.stop()
if n < N_MIN:
    st.warning(f"n = {n} < {N_MIN}: hasil tidak representatif dan tidak boleh ditafsirkan berlebihan.")


def bar(df, x, y, orient="v", title=None, warna=None, **kw):
    fig = px.bar(df, x=x, y=y, orientation=orient, title=title, color=warna, text_auto=True, **kw)
    fig.update_layout(margin=dict(l=10, r=10, t=40, b=10), legend_title_text="")
    return fig


def hitung_pilihan(b, kol):
    t = b.groupby(kol).id_respon.nunique().sort_values(ascending=False).reset_index(name="jumlah")
    t["persen"] = (t.jumlah / n * 100).round(1)
    return t


def per_semester_label(g):
    """Label semester dengan n; kelompok n < N_MIN diberi tanda."""
    cnt = d.groupby("semester").size()
    return g.semester.map(lambda s: f"{s} (n={cnt[s]}{', tidak representatif' if cnt[s] < N_MIN else ''})")


# ================= HALAMAN =================
if halaman == "Ringkasan":
    c = st.columns(4)
    c[0].metric("Responden valid (n)", n)
    c[1].metric("IPM", f"{d.ipm.mean():.2f}", kategori(d.ipm.mean()))
    c[2].metric("IPB", f"{d.ipb.mean():.2f}", kategori(d.ipb.mean()))
    c[3].metric("Q11 skor 4-5", f"{d.flag_risiko.mean() * 100:.1f}%")
    s = d.groupby("semester").size().reset_index(name="n")
    st.plotly_chart(bar(s, "semester", "n", title="Sebaran responden menurut semester"), width="stretch")
    st.caption("IPM = rata-rata Q4-Q8; IPB = rata-rata Q9-Q10; Q11 skor 4-5 = pernah menemukan jawaban AI yang keliru.")

elif halaman == "Pola Penggunaan":
    fr = d.groupby(["urutan", "label_frekuensi"]).size().reset_index(name="jumlah").sort_values("urutan")
    st.plotly_chart(bar(fr, "label_frekuensi", "jumlah", title="Frekuensi penggunaan AI (Q1)"), width="stretch")
    a, t = st.columns(2)
    ta = hitung_pilihan(ai_f, "nama_ai")
    a.plotly_chart(bar(ta.sort_values("jumlah"), "jumlah", "nama_ai", "h", "Jenis AI yang digunakan (Q2)"), width="stretch")
    tt = hitung_pilihan(tj_f, "nama_tujuan")
    t.plotly_chart(bar(tt.sort_values("jumlah"), "jumlah", "nama_tujuan", "h", "Tujuan penggunaan (Q3)"), width="stretch")
    st.caption("Q2 dan Q3 berupa pilihan ganda; persentase dihitung terhadap jumlah responden sehingga total dapat melebihi 100%.")
    st.dataframe(ta.rename(columns={"nama_ai": "Jenis AI", "jumlah": "n", "persen": "%"}), hide_index=True)
    st.dataframe(tt.rename(columns={"nama_tujuan": "Tujuan", "jumlah": "n", "persen": "%"}), hide_index=True)
    tab = d.groupby(["semester", "label_frekuensi"]).size().reset_index(name="jumlah")
    tab["semester"] = per_semester_label(tab)
    st.plotly_chart(bar(tab, "semester", "jumlah", title="Frekuensi penggunaan menurut semester", warna="label_frekuensi"), width="stretch")

elif halaman == "Pemahaman Materi":
    r = pd.DataFrame({"Butir": [BUTIR[k] for k in BUTIR],
                      "Rata-rata": [d[k].mean() for k in BUTIR],
                      "Top-2-box (%)": [(d[k] >= 4).mean() * 100 for k in BUTIR]}).round(2)
    r["Kategori"] = r["Rata-rata"].map(kategori)
    st.plotly_chart(bar(r.sort_values("Rata-rata"), "Rata-rata", "Butir", "h", "Rata-rata skor pemahaman (skala 1-5)"), width="stretch")
    st.dataframe(r, hide_index=True)
    g = d.groupby("semester").agg(n=("ipm", "size"), IPM=("ipm", "mean")).reset_index()
    g["IPM"] = g.IPM.round(2)
    g["Keterangan"] = g.n.map(lambda x: "tidak representatif" if x < N_MIN else "-")
    st.subheader("IPM menurut semester")
    st.plotly_chart(bar(g.assign(semester=per_semester_label(g)), "semester", "IPM"), width="stretch")
    st.dataframe(g.rename(columns={"semester": "Semester"}), hide_index=True)
    st.caption("Pemahaman diukur sebagai persepsi mahasiswa (self-report), bukan capaian belajar yang diuji.")

else:
    c = st.columns(3)
    c[0].metric("IPB", f"{d.ipb.mean():.2f}", kategori(d.ipb.mean()))
    c[1].metric("Q10 memeriksa jawaban (rata-rata)", f"{d.q10.mean():.2f}")
    c[2].metric("Q11 skor 4-5", f"{d.flag_risiko.mean() * 100:.1f}%")
    r = pd.DataFrame({"Butir": [BUTIR_B[k] for k in BUTIR_B], "Rata-rata": [d[k].mean() for k in BUTIR_B]}).round(2)
    st.plotly_chart(bar(r, "Rata-rata", "Butir", "h", "Penggunaan bertanggung jawab (skala 1-5)"), width="stretch")
    bins = lambda x: "Skor 1-2" if x <= 2 else "Skor 3" if x == 3 else "Skor 4-5"
    sil = pd.crosstab(d.q10.map(bins), d.q11.map(bins)).reindex(index=["Skor 1-2", "Skor 3", "Skor 4-5"],
                                                                 columns=["Skor 1-2", "Skor 3", "Skor 4-5"], fill_value=0)
    sil.index.name = "Q10 \\ Q11"
    st.subheader("Tabel silang Q10 (verifikasi) dan Q11 (jawaban keliru)")
    st.dataframe(sil)
    st.caption("Q11 dibaca bersama Q10: menemukan jawaban keliru dapat menandakan penggunaan kritis atau paparan risiko tinggi.")
    tk = hitung_pilihan(kd_f, "kategori_kendala")
    st.plotly_chart(bar(tk.sort_values("jumlah"), "jumlah", "kategori_kendala", "h", "Kendala penggunaan AI (Q12)"), width="stretch")
    st.dataframe(tk.rename(columns={"kategori_kendala": "Kendala", "jumlah": "n", "persen": "%"}), hide_index=True)

with st.sidebar.expander("Log ETL"):
    for a, b in log:
        st.write(f"{a}: **{b}**")
