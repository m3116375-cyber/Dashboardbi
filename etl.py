"""ETL dashboard BI penggunaan AI generatif.
Alur: CSV (ekspor Google Form) -> saring -> bersihkan -> pecah multi-pilihan -> hitung indeks -> data mart skema bintang.
"""
import pandas as pd

KOLOM = ["ts", "s1", "sem", "s3", "q1", "q2", "q3", "q4", "q5", "q6", "q7", "q8",
         "q9", "q10", "q11", "q12"]
LIKERT = ["q4", "q5", "q6", "q7", "q8", "q9", "q10", "q11"]
URUT_FREKUENSI = ["Jarang", "Sekitar sekali seminggu", "Beberapa kali seminggu", "Setiap hari"]
TIDAK_ADA_KENDALA = "Tidak mengalami kendala"


def _kelompok_semester(s):
    """Kelompok semester berdasarkan angka awal rentang (mis. '5-6' -> 5)."""
    try:
        awal = int(str(s).split("-")[0].strip())
    except ValueError:
        return "Tidak diketahui"
    return "Semester 1-4" if awal <= 4 else "Semester 5-8"


def _pecah(df, kolom, nama):
    """Memecah jawaban multi-pilihan (dipisah koma) menjadi satu baris per pilihan."""
    s = df.set_index("id_respon")[kolom].dropna().str.split(",").explode().str.strip()
    s = s[s != ""].rename(nama).reset_index()
    return s.drop_duplicates()


def jalankan_etl(sumber):
    """sumber: path CSV atau DataFrame mentah. Mengembalikan (mart: dict DataFrame, log: list)."""
    raw = pd.read_csv(sumber) if isinstance(sumber, str) else sumber.copy()
    # kolom penanda opsional: 'Status Data' (Asli/Simulasi); 'Email Address' dibuang bila ada (anonim)
    status = raw["Status Data"] if "Status Data" in raw.columns else None
    raw = raw.drop(columns=[c for c in ["Email Address", "Status Data"] if c in raw.columns])
    raw.columns = KOLOM
    raw["status"] = status.values if status is not None else "Tidak ditandai"
    log = [("Baris mentah", len(raw))]

    # 1. saring responden yang tidak lolos pertanyaan penyaring
    df = raw[(raw.s1.str.strip() == "Ya") & (raw.s3.str.strip() == "Ya")].copy()
    log.append(("Setelah penyaringan (S1 dan S3 = Ya)", len(df)))
    # 2. hapus duplikat (baris identik termasuk timestamp) dan data kosong pada butir wajib
    df = df.drop_duplicates()
    df = df.dropna(subset=["sem", "q1", "q2", "q3", "q12"] + LIKERT)
    log.append(("Setelah hapus duplikat dan data kosong", len(df)))
    # 3. konversi Likert ke angka 1-5; buang nilai di luar rentang
    for c in LIKERT:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df[df[LIKERT].apply(lambda col: col.between(1, 5)).all(axis=1)].copy()
    log.append(("Setelah validasi skala Likert 1-5", len(df)))

    df = df.reset_index(drop=True)
    df["id_respon"] = df.index + 1
    # 4-5. dimensi
    sem = pd.DataFrame({"semester": sorted(df["sem"].unique())})
    sem["id_semester"] = sem.index + 1
    sem["kelompok_semester"] = sem.semester.map(_kelompok_semester)
    frek = pd.DataFrame({"label_frekuensi": [f for f in URUT_FREKUENSI if f in set(df.q1)] +
                         sorted(set(df.q1) - set(URUT_FREKUENSI))})
    frek["id_frekuensi"] = frek.index + 1
    frek["urutan"] = frek.id_frekuensi

    # 6. indeks
    fact = df.merge(sem[["semester", "id_semester"]], left_on="sem", right_on="semester") \
             .merge(frek[["label_frekuensi", "id_frekuensi"]], left_on="q1", right_on="label_frekuensi")
    fact["ipm"] = fact[["q4", "q5", "q6", "q7", "q8"]].mean(axis=1)
    fact["ipb"] = fact[["q9", "q10"]].mean(axis=1)
    fact["flag_risiko"] = (fact.q11 >= 4).astype(int)
    fact = fact[["id_respon", "id_semester", "id_frekuensi", "q4", "q5", "q6", "q7", "q8", "q9",
                 "q10", "q11", "ipm", "ipb", "flag_risiko", "status"]].sort_values("id_respon").reset_index(drop=True)

    # tabel penghubung multi-pilihan
    ai = _pecah(df, "q2", "nama_ai")
    tuj = _pecah(df, "q3", "nama_tujuan")
    ken = _pecah(df, "q12", "kategori_kendala")
    # aturan: jika 'Tidak mengalami kendala' dipilih bersama kendala lain (kontradiktif), pilihan itu dibuang
    punya_lain = set(ken[ken.kategori_kendala != TIDAK_ADA_KENDALA].id_respon)
    kontra = ken[(ken.kategori_kendala == TIDAK_ADA_KENDALA) & ken.id_respon.isin(punya_lain)]
    ken = ken.drop(kontra.index)
    log.append(("Jawaban Q12 kontradiktif (Tidak mengalami kendala + kendala lain) diperbaiki", len(kontra)))

    def dim(b, nama, idn):
        d = pd.DataFrame({nama: sorted(b[nama].unique())})
        d[idn] = d.index + 1
        return d
    d_ai, d_tuj, d_ken = dim(ai, "nama_ai", "id_ai"), dim(tuj, "nama_tujuan", "id_tujuan"), dim(ken, "kategori_kendala", "id_kendala")
    mart = {
        "Fact_Respon": fact,
        "Dim_Semester": sem[["id_semester", "semester", "kelompok_semester"]],
        "Dim_Frekuensi": frek[["id_frekuensi", "label_frekuensi", "urutan"]],
        "Dim_AI": d_ai[["id_ai", "nama_ai"]],
        "Dim_Tujuan": d_tuj[["id_tujuan", "nama_tujuan"]],
        "Dim_Kendala": d_ken[["id_kendala", "kategori_kendala"]],
        "Bridge_AI": ai.merge(d_ai)[["id_respon", "id_ai"]],
        "Bridge_Tujuan": tuj.merge(d_tuj)[["id_respon", "id_tujuan"]],
        "Bridge_Kendala": ken.merge(d_ken)[["id_respon", "id_kendala"]],
    }
    log.append(("Responden valid dimuat ke data mart", len(fact)))
    return mart, log


if __name__ == "__main__":
    import os, sys
    src = sys.argv[1] if len(sys.argv) > 1 else "data/data_uji.csv"
    mart, log = jalankan_etl(src)
    os.makedirs("data/mart", exist_ok=True)
    for k, v in mart.items():
        v.to_csv(f"data/mart/{k}.csv", index=False)
    for a, b in log:
        print(f"{a}: {b}")
