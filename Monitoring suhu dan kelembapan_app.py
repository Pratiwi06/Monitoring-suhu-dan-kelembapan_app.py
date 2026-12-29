import streamlit as st
import pandas as pd
import numpy as np
import sqlite3
import json
from datetime import date, datetime
from io import BytesIO

# ==========================================
# 1. KONFIGURASI APLIKASI
# ==========================================

st.set_page_config(
    page_title="Monitoring Suhu dan RH",
    page_icon="🌡️",
    layout="wide"
)

DB = "monitoring.db"

ROOMS = [
    "Laboratorium 1",
    "Laboratorium 2",
    "Laboratorium 3",
    "Laboratorium 4"
]

# ==========================================
# 2. DATABASE
# ==========================================

def koneksi():
    return sqlite3.connect(DB)

def buat_database():

    with koneksi() as conn:

        conn.execute("""
        CREATE TABLE IF NOT EXISTS kalibrasi (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nomor_alat TEXT,
            nomor_sertifikat TEXT,
            tanggal_kalibrasi TEXT,
            suhu TEXT,
            rh TEXT
        )
        """)

        conn.execute("""
        CREATE TABLE IF NOT EXISTS monitoring (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tanggal TEXT,
            waktu TEXT,
            personil TEXT,
            ruangan TEXT,
            periode TEXT,
            suhu_uut REAL,
            koreksi_suhu REAL,
            suhu_koreksi REAL,
            rh_uut REAL,
            koreksi_rh REAL,
            rh_koreksi REAL,
            kebersihan TEXT,
            catatan TEXT,
            id_kalibrasi INTEGER
        )
        """)

        conn.commit()

buat_database()

# ==========================================
# 3. FUNGSI INTERPOLASI LINEAR
# ==========================================

def interpolasi(nilai, data):

    data = sorted(
        data,
        key=lambda x: float(x["UUT"])
    )

    x = np.array(
        [float(d["UUT"]) for d in data]
    )

    y = np.array(
        [float(d["Koreksi"]) for d in data]
    )

    # Tidak melakukan ekstrapolasi

    if nilai < x.min() or nilai > x.max():
        return None

    return float(np.interp(nilai, x, y))


# ==========================================
# 4. MEMBACA FILE KALIBRASI
# ==========================================

def baca_kalibrasi(file):

    if file.name.endswith(".csv"):
        df = pd.read_csv(file)
    else:
        df = pd.read_excel(file)

    df.columns = df.columns.str.strip().str.lower()

    if not {"uut", "koreksi"}.issubset(df.columns):
        raise ValueError(
            "Kolom file harus bernama UUT dan Koreksi."
        )

    df = df[["uut", "koreksi"]].copy()

    df.columns = ["UUT", "Koreksi"]

    df["UUT"] = pd.to_numeric(
        df["UUT"], errors="coerce"
    )

    df["Koreksi"] = pd.to_numeric(
        df["Koreksi"], errors="coerce"
    )

    df = df.dropna().sort_values("UUT")

    if len(df) < 2:
        raise ValueError("Minimal dua titik kalibrasi.")

    if df["UUT"].duplicated().any():
        raise ValueError("Terdapat titik UUT duplikat.")

    return df.to_dict("records")


# ==========================================
# 5. SIDEBAR
# ==========================================

st.sidebar.title("🌡️ MONITORING")

menu = st.sidebar.radio(
    "MENU UTAMA",
    [
        "Input Monitoring",
        "Data Kalibrasi",
        "Rekap Monitoring"
    ]
)

st.title("MONITORING SUHU DAN KELEMBAPAN")
st.caption(
    "Sistem pengolahan data monitoring "
    "menggunakan koreksi hasil kalibrasi"
)

# ==========================================
# 6. MENU DATA KALIBRASI
# ==========================================

if menu == "Data Kalibrasi":

    st.header("DATA KALIBRASI TERMOHIGRO")

    with st.form("form_kalibrasi"):

        nomor_alat = st.text_input(
            "Nomor Identitas Termohigro"
        )

        nomor_sertifikat = st.text_input(
            "Nomor Sertifikat Kalibrasi"
        )

        tanggal_kalibrasi = st.date_input(
            "Tanggal Kalibrasi"
        )

        st.subheader("Kalibrasi Suhu")

        file_suhu = st.file_uploader(
            "Upload data suhu",
            type=["xlsx", "csv"]
        )

        st.subheader("Kalibrasi RH")

        file_rh = st.file_uploader(
            "Upload data kelembapan",
            type=["xlsx", "csv"]
        )

        simpan = st.form_submit_button(
            "Simpan Data Kalibrasi"
        )

    if simpan:

        try:

            if not nomor_alat or not nomor_sertifikat:
                raise ValueError(
                    "Nomor alat dan sertifikat wajib diisi."
                )

            if file_suhu is None or file_rh is None:
                raise ValueError(
                    "Upload file suhu dan RH terlebih dahulu."
                )

            data_suhu = baca_kalibrasi(file_suhu)
            data_rh = baca_kalibrasi(file_rh)

            with koneksi() as conn:

                conn.execute("""
                INSERT INTO kalibrasi
                (nomor_alat, nomor_sertifikat,
                 tanggal_kalibrasi, suhu, rh)
                VALUES (?, ?, ?, ?, ?)
                """, (
                    nomor_alat,
                    nomor_sertifikat,
                    str(tanggal_kalibrasi),
                    json.dumps(data_suhu),
                    json.dumps(data_rh)
                ))

                conn.commit()

            st.success(
                "Data kalibrasi berhasil disimpan!"
            )

        except Exception as e:

            st.error(str(e))

    # Riwayat kalibrasi

    st.subheader("Riwayat Kalibrasi")

    with koneksi() as conn:

        riwayat = pd.read_sql_query(
            "SELECT * FROM kalibrasi",
            conn
        )

    if not riwayat.empty:

        tampil = riwayat.drop(
            columns=["suhu", "rh"]
        )

        st.dataframe(
            tampil,
            use_container_width=True
        )

# ==========================================
# 7. MENU INPUT MONITORING
# ==========================================

elif menu == "Input Monitoring":

    st.header("FORM INPUT MONITORING")

    with koneksi() as conn:

        daftar = pd.read_sql_query(
            "SELECT * FROM kalibrasi ORDER BY id DESC",
            conn
        )

    if daftar.empty:

        st.warning(
            "Silakan masukkan data kalibrasi terlebih dahulu."
        )

    else:

        daftar["pilihan"] = (
            daftar["nomor_alat"]
            + " | "
            + daftar["nomor_sertifikat"]
            + " | "
            + daftar["tanggal_kalibrasi"]
        )

        pilihan = st.selectbox(
            "Pilih Termohigro",
            daftar["pilihan"].tolist()
        )

        id_kal = int(
            daftar.loc[
                daftar["pilihan"] == pilihan,
                "id"
            ].iloc[0]
        )

        kal = daftar[
            daftar["id"] == id_kal
        ].iloc[0]

        data_suhu = json.loads(kal["suhu"])
        data_rh = json.loads(kal["rh"])

        st.info(
            f"Sertifikat yang digunakan: "
            f"{kal['nomor_sertifikat']}"
        )

        with st.form("form_monitoring"):

            st.subheader("Identitas Monitoring")

            tanggal = st.date_input(
                "Tanggal Monitoring",
                value=date.today()
            )

            personil = st.text_input(
                "Personil"
            )

            ruangan = st.selectbox(
                "Ruangan",
                ROOMS
            )

            periode = st.radio(
                "Periode",
                ["Pagi (09:00)", "Sore (15:00)"],
                horizontal=True
            )

            st.divider()

            st.subheader("Pengamatan Suhu")

            suhu = st.number_input(
                "Suhu (°C)",
                min_value=-50.0,
                max_value=100.0,
                value=23.0,
                step=0.1
            )

            st.subheader("Pengamatan Kelembapan")

            rh = st.number_input(
                "Kelembapan (%RH)",
                min_value=0.0,
                max_value=100.0,
                value=50.0,
                step=0.1
            )

            kebersihan = st.selectbox(
                "Kebersihan Ruangan",
                ["Bersih", "Tidak Bersih"]
            )

            catatan = st.text_area(
                "Catatan"
            )

            submit = st.form_submit_button(
                "SIMPAN MONITORING",
                type="primary"
            )

        if submit:

            if not personil.strip():

                st.error(
                    "Nama personil harus diisi."
                )

            else:

                koreksi_suhu = interpolasi(
                    suhu,
                    data_suhu
                )

                koreksi_rh = interpolasi(
                    rh,
                    data_rh
                )

                if koreksi_suhu is None:

                    st.error(
                        "Suhu berada di luar rentang kalibrasi."
                    )

                elif koreksi_rh is None:

                    st.error(
                        "RH berada di luar rentang kalibrasi."
                    )

                else:

                    suhu_hasil = suhu + koreksi_suhu

                    rh_hasil = rh + koreksi_rh

                    waktu = (
                        "09:00"
                        if periode == "Pagi (09:00)"
                        else "15:00"
                    )

                    with koneksi() as conn:

                        conn.execute("""
                        INSERT INTO monitoring (
                            tanggal, waktu, personil,
                            ruangan, periode,
                            suhu_uut, koreksi_suhu,
                            suhu_koreksi,
                            rh_uut, koreksi_rh,
                            rh_koreksi,
                            kebersihan, catatan,
                            id_kalibrasi
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """, (
                            str(tanggal),
                            waktu,
                            personil,
                            ruangan,
                            periode,
                            suhu,
                            koreksi_suhu,
                            suhu_hasil,
                            rh,
                            koreksi_rh,
                            rh_hasil,
                            kebersihan,
                            catatan,
                            id_kal
                        ))

                        conn.commit()

                    st.success(
                        "Data monitoring berhasil disimpan!"
                    )

                    col1, col2 = st.columns(2)

                    col1.metric(
                        "Suhu Terkoreksi",
                        f"{suhu_hasil:.2f} °C",
                        f"{koreksi_suhu:+.2f} °C"
                    )

                    col2.metric(
                        "RH Terkoreksi",
                        f"{rh_hasil:.2f} %RH",
                        f"{koreksi_rh:+.2f} %RH"
                    )

# ==========================================
# 8. MENU REKAP MONITORING
# ==========================================

elif menu == "Rekap Monitoring":

    st.header("REKAP MONITORING")

    col1, col2 = st.columns(2)

    with col1:

        bulan = st.selectbox(
            "Pilih Bulan",
            list(range(1, 13)),
            format_func=lambda x: [
                "Januari", "Februari", "Maret",
                "April", "Mei", "Juni",
                "Juli", "Agustus", "September",
                "Oktober", "November", "Desember"
            ][x-1],
            index=date.today().month-1
        )

    with col2:

        tahun = st.number_input(
            "Tahun",
            min_value=2000,
            max_value=2100,
            value=date.today().year
        )

    awal = date(int(tahun), int(bulan), 1)

    if bulan == 12:

        akhir = date(int(tahun)+1, 1, 1)

    else:

        akhir = date(int(tahun), int(bulan)+1, 1)

    akhir = date.fromordinal(
        akhir.toordinal()-1
    )

    with koneksi() as conn:

        df = pd.read_sql_query("""
        SELECT
            m.*,
            k.nomor_sertifikat,
            k.nomor_alat
        FROM monitoring m
        LEFT JOIN kalibrasi k
        ON m.id_kalibrasi = k.id
        WHERE m.tanggal BETWEEN ? AND ?
        ORDER BY m.tanggal, m.waktu
        """, conn, params=(str(awal), str(akhir)))

    if df.empty:

        st.warning(
            "Belum ada data monitoring pada bulan ini."
        )

    else:

        st.subheader("Ringkasan Bulanan")

        c1, c2, c3 = st.columns(3)

        c1.metric(
            "Jumlah Monitoring",
            len(df)
        )

        c2.metric(
            "Rata-rata Suhu",
            f"{df['suhu_koreksi'].mean():.2f} °C"
        )

        c3.metric(
            "Rata-rata RH",
            f"{df['rh_koreksi'].mean():.2f} %RH"
        )

        st.subheader("Data Monitoring")

        st.dataframe(
            df,
            use_container_width=True
        )

        # Pengelompokan minggu ISO

        df["tanggal"] = pd.to_datetime(
            df["tanggal"]
        )

        iso = df["tanggal"].dt.isocalendar()

        df["Minggu"] = (
            iso["year"].astype(str)
            + "-W"
            + iso["week"].astype(str).str.zfill(2)
        )

        rekap = df.groupby("Minggu").agg(

            Jumlah_Data=("id", "count"),

            Suhu_Min=("suhu_koreksi", "min"),

            Suhu_Max=("suhu_koreksi", "max"),

            Suhu_Rata=("suhu_koreksi", "mean"),

            RH_Min=("rh_koreksi", "min"),

            RH_Max=("rh_koreksi", "max"),

            RH_Rata=("rh_koreksi", "mean")

        ).reset_index()

        st.subheader("Rekap Mingguan")

        st.dataframe(
            rekap,
            use_container_width=True
        )

        # Grafik

        st.subheader("Grafik Suhu")

        grafik_suhu = df.set_index(
            "tanggal"
        )[["suhu_koreksi"]]

        st.line_chart(grafik_suhu)

        st.subheader("Grafik RH")

        grafik_rh = df.set_index(
            "tanggal"
        )[["rh_koreksi"]]

        st.line_chart(grafik_rh)

        # Export Excel

        output = BytesIO()

        with pd.ExcelWriter(
            output,
            engine="openpyxl"
        ) as writer:

            df.to_excel(
                writer,
                sheet_name="Data Monitoring",
                index=False
            )

            rekap.to_excel(
                writer,
                sheet_name="Rekap Mingguan",
                index=False
            )

        st.download_button(
            label="DOWNLOAD REKAP EXCEL",
            data=output.getvalue(),
            file_name=f"Monitoring_{bulan}_{tahun}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

# ==========================================
# SELESAI
# ==========================================

st.sidebar.divider()

st.sidebar.caption(
    "Monitoring Suhu dan Kelembapan"
)
