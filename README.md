# Monitoring Suhu dan Kelembapan

Aplikasi monitoring suhu dan kelembapan ruangan berbasis Streamlit.

## Fitur

1. Input monitoring suhu dan RH.
2. Input data personil dan ruangan.
3. Input koreksi hasil kalibrasi thermohygrometer.
4. Interpolasi linear nilai koreksi.
5. Rekap data monitoring bulanan.
6. Grafik suhu dan RH terkoreksi.
7. Download hasil rekap dalam Excel.
8. Proteksi halaman pengolahan menggunakan kode akses.

## Instalasi

```bash
pip install -r requirements.txt
```

## Menjalankan aplikasi

```bash
streamlit run app.py
```

## Catatan

Database versi awal menggunakan SQLite.
Untuk penggunaan operasional jangka panjang,
gunakan database persisten dan lakukan backup.
