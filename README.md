# Dashboard BI Penggunaan AI Generatif

1. `pip install -r requirements.txt`
2. `streamlit run app.py`  (data uji: `data/data_uji.csv`; data baru dapat diunggah dari menu samping)
3. `python etl.py` membangun data mart ke `data/mart/`
4. `python uji_fungsional.py` menjalankan uji fungsional otomatis S1-S5 (hasil: `hasil_uji_fungsional.json`)

Catatan: `data/data_uji.csv` berisi 7 baris jawaban nyata dan 25 baris data simulasi (kolom `Status Data`).
Dashboard menampilkan peringatan DATA UJI selama ada baris simulasi. Angka dari data uji bukan temuan penelitian.
Untuk data nyata, ekspor CSV dari Google Form (tanpa kolom `Status Data`) lalu unggah pada dashboard.
