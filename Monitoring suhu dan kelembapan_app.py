import streamlit as st
import pandas as pd
import sqlite3
import io
import os

from datetime import date, datetime
from pathlib import Path

# ==========================================
# KONFIGURASI APLIKASI
# ==========================================

st.set_page_config(
    page_title="Monitoring Suhu dan RH",
    page_icon="🌡️",
    layout="wide"
)

DB_PATH = "monitoring.db"


# ==========================================
# DATABASE
# ==========================================

def get_conn():

    conn = sqlite3.connect(DB_PATH)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tanggal TEXT,
            waktu TEXT,
            personil TEXT,
            ruangan TEXT,
            suhu REAL,
            rh REAL,
            catatan TEXT
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS calibration_sets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nama TEXT,
            nomor_alat TEXT,
            tanggal_kalibrasi TEXT
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS correction_points (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            set_id INTEGER,
            parameter TEXT,
            nilai_terbaca REAL,
            koreksi REAL
        )
    """)

    conn.commit()

    return conn


conn = get_conn()


# ==========================================
# FUNGSI INTERPOLASI
# ==========================================

def interpolasi(nilai, titik):

    titik = sorted(titik, key=lambda x: x[0])

    if len(titik) < 2:
        return None

    if nilai < titik[0][0] or nilai > titik[-1][0]:
        return None

    for i in range(len(titik)-1):

        x1, y1 = titik[i]
        x2, y2 = titik[i+1]

        if x1 <= nilai <= x2:

            koreksi = y1 + (
                (nilai-x1)/(x2-x1)
            ) * (y2-y1)

            return koreksi

    return None


# ==========================================
# JUDUL APLIKASI
# ==========================================

st.title("🌡️ MONITORING SUHU DAN KELEMBAPAN")

st.caption(
    "Sistem Monitoring Suhu dan Relative Humidity (RH)"
)

st.sidebar.title("MENU UTAMA")

menu = st.sidebar.radio(
    "Pilih Menu",
    [
        "Input Monitoring",
        "Pengolahan Data"
    ]
)


# ==========================================
# MENU 1: INPUT MONITORING
# ==========================================

if menu == "Input Monitoring":

    st.header("Form Monitoring Suhu dan RH")

    with st.form("form_monitoring"):

        col1, col2 = st.columns(2)

        with col1:

            tanggal = st.date_input(
                "Tanggal Monitoring",
                date.today()
            )

            waktu = st.time_input(
                "Waktu Monitoring"
            )

            personil = st.text_input(
                "Nama Personil"
            )

        with col2:

            ruangan = st.text_input(
                "Nama Ruangan"
            )

            suhu = st.number_input(
                "Suhu (°C)",
                value=25.0,
                format="%.2f"
            )

            rh = st.number_input(
                "Kelembapan RH (%)",
                min_value=0.0,
                max_value=100.0,
                value=50.0,
                format="%.2f"
            )

        catatan = st.text_area(
            "Catatan"
        )

        simpan = st.form_submit_button(
            "SIMPAN DATA",
            use_container_width=True
        )

    if simpan:

        if not personil.strip() or not ruangan.strip():

            st.error(
                "Nama personil dan ruangan wajib diisi."
            )

        else:

            conn.execute("""
                INSERT INTO readings
                (tanggal, waktu, personil, ruangan,
                 suhu, rh, catatan)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                str(tanggal),
                str(waktu),
                personil,
                ruangan,
                suhu,
                rh,
                catatan
            ))

            conn.commit()

            st.success(
                "Data monitoring berhasil disimpan!"
            )


    # MENAMPILKAN DATA

    st.subheader("Data Monitoring Terbaru")

    data = pd.read_sql_query(
        "SELECT * FROM readings ORDER BY tanggal DESC",
        conn
    )

    st.dataframe(
        data,
        use_container_width=True,
        hide_index=True
    )


# ==========================================
# MENU 2: PENGOLAHAN DATA
# ==========================================

elif menu == "Pengolahan Data":

    st.header("Pengolahan Data Monitoring")

    # PROTEKSI PASSWORD

    if "akses" not in st.session_state:

        st.session_state.akses = False

    if not st.session_state.akses:

        password = st.text_input(
            "Masukkan Kode Akses",
            type="password"
        )

        if st.button("LOGIN"):

            try:
                kode = st.secrets["ADMIN_CODE"]

            except Exception:
                kode = os.environ.get("ADMIN_CODE", "")

            if kode and password == kode:

                st.session_state.akses = True

                st.rerun()

            else:

                st.error(
                    "Kode akses salah atau belum dikonfigurasi."
                )

        st.stop()


    if st.button("LOGOUT"):

        st.session_state.akses = False

        st.rerun()


    tab1, tab2 = st.tabs([
        "Input Koreksi Kalibrasi",
        "Rekap Bulanan"
    ])


    # ======================================
    # INPUT KOREKSI KALIBRASI
    # ======================================

    with tab1:

        st.subheader(
            "Input Nilai Koreksi Thermohygrometer"
        )

        nama = st.text_input(
            "Nama Set Kalibrasi"
        )

        nomor = st.text_input(
            "Nomor Alat / Serial Number"
        )

        tanggal_kal = st.date_input(
            "Tanggal Kalibrasi",
            key="tanggal_kalibrasi"
        )

        st.markdown("### Koreksi Suhu")

        suhu_df = st.data_editor(

            pd.DataFrame({

                "Nilai Terbaca (°C)": [
                    20.0, 25.0, 30.0
                ],

                "Koreksi (°C)": [
                    0.0, 0.0, 0.0
                ]

            }),

            num_rows="dynamic",

            use_container_width=True,

            key="suhu_editor"

        )


        st.markdown("### Koreksi Kelembapan RH")

        rh_df = st.data_editor(

            pd.DataFrame({

                "Nilai Terbaca (%RH)": [
                    30.0, 50.0, 70.0
                ],

                "Koreksi (%RH)": [
                    0.0, 0.0, 0.0
                ]

            }),

            num_rows="dynamic",

            use_container_width=True,

            key="rh_editor"

        )


        if st.button("SIMPAN KOREKSI"):

            if not nama.strip():

                st.error(
                    "Nama set kalibrasi wajib diisi."
                )

            elif (
                suhu_df.dropna().shape[0] < 2
                or rh_df.dropna().shape[0] < 2
            ):

                st.error(
                    "Minimal 2 titik koreksi untuk setiap parameter."
                )

            elif (
                suhu_df["Nilai Terbaca (°C)"].dropna().duplicated().any()
                or rh_df["Nilai Terbaca (%RH)"].dropna().duplicated().any()
            ):

                st.error(
                    "Nilai terbaca tidak boleh duplikat."
                )

            else:

                cursor = conn.execute("""

                    INSERT INTO calibration_sets
                    (nama, nomor_alat, tanggal_kalibrasi)

                    VALUES (?, ?, ?)

                """, (
                    nama,
                    nomor,
                    str(tanggal_kal)
                ))

                set_id = cursor.lastrowid


                for _, row in suhu_df.dropna().iterrows():

                    conn.execute("""

                        INSERT INTO correction_points
                        (set_id, parameter, nilai_terbaca, koreksi)

                        VALUES (?, ?, ?, ?)

                    """, (
                        set_id,
                        "Suhu",
                        float(row["Nilai Terbaca (°C)"]),
                        float(row["Koreksi (°C)"])
                    ))


                for _, row in rh_df.dropna().iterrows():

                    conn.execute("""

                        INSERT INTO correction_points
                        (set_id, parameter, nilai_terbaca, koreksi)

                        VALUES (?, ?, ?, ?)

                    """, (
                        set_id,
                        "RH",
                        float(row["Nilai Terbaca (%RH)"]),
                        float(row["Koreksi (%RH)"])
                    ))


                conn.commit()

                st.success(
                    "Data koreksi berhasil disimpan!"
                )


    # ======================================
    # REKAP BULANAN
    # ======================================

    with tab2:

        st.subheader(
            "Rekapitulasi Monitoring Bulanan"
        )

        data = pd.read_sql_query(
            "SELECT * FROM readings",
            conn
        )

        kalibrasi = pd.read_sql_query(
            "SELECT * FROM calibration_sets",
            conn
        )

        if data.empty:

            st.warning(
                "Belum terdapat data monitoring."
            )

        elif kalibrasi.empty:

            st.warning(
                "Belum ada data koreksi kalibrasi."
            )

        else:

            data["tanggal"] = pd.to_datetime(
                data["tanggal"]
            )

            data["bulan"] = data["tanggal"].dt.strftime(
                "%Y-%m"
            )

            bulan = st.selectbox(
                "Pilih Bulan",
                sorted(data["bulan"].unique(), reverse=True)
            )

            pilihan = st.selectbox(
                "Pilih Set Kalibrasi",
                kalibrasi["id"].tolist(),
                format_func=lambda x: kalibrasi.loc[
                    kalibrasi["id"] == x, "nama"
                ].iloc[0]
            )


            hasil = data[
                data["bulan"] == bulan
            ].copy()


            # AMBIL TITIK KOREKSI

            def ambil_titik(parameter):

                titik = conn.execute("""

                    SELECT nilai_terbaca, koreksi

                    FROM correction_points

                    WHERE set_id = ? AND parameter = ?

                    ORDER BY nilai_terbaca

                """, (
                    int(pilihan),
                    parameter
                )).fetchall()

                return [
                    (float(x), float(y))
                    for x, y in titik
                ]


            titik_suhu = ambil_titik("Suhu")

            titik_rh = ambil_titik("RH")


            # INTERPOLASI

            hasil["Koreksi Suhu"] = hasil["suhu"].apply(
                lambda x: interpolasi(x, titik_suhu)
            )

            hasil["Suhu Terkoreksi"] = (
                hasil["suhu"] + hasil["Koreksi Suhu"]
            )

            hasil["Koreksi RH"] = hasil["rh"].apply(
                lambda x: interpolasi(x, titik_rh)
            )

            hasil["RH Terkoreksi"] = (
                hasil["rh"] + hasil["Koreksi RH"]
            )


            st.dataframe(
                hasil,
                use_container_width=True,
                hide_index=True
            )


            # STATISTIK

            suhu_valid = hasil[
                "Suhu Terkoreksi"
            ].dropna()

            rh_valid = hasil[
                "RH Terkoreksi"
            ].dropna()


            c1, c2, c3 = st.columns(3)

            c1.metric(
                "Rata-rata Suhu",
                f"{suhu_valid.mean():.2f} °C"
                if len(suhu_valid) else "—"
            )

            c2.metric(
                "Rata-rata RH",
                f"{rh_valid.mean():.2f} %"
                if len(rh_valid) else "—"
            )

            c3.metric(
                "Jumlah Monitoring",
                len(hasil)
            )


            # GRAFIK

            st.subheader(
                "Grafik Suhu Terkoreksi"
            )

            st.line_chart(
                hasil.set_index("tanggal")[
                    "Suhu Terkoreksi"
                ]
            )


            st.subheader(
                "Grafik RH Terkoreksi"
            )

            st.line_chart(
                hasil.set_index("tanggal")[
                    "RH Terkoreksi"
                ]
            )


            # EXPORT EXCEL

            output = io.BytesIO()

            with pd.ExcelWriter(
                output,
                engine="openpyxl"
            ) as writer:

                hasil.to_excel(
                    writer,
                    index=False,
                    sheet_name="Rekap Monitoring"
                )


            st.download_button(

                "DOWNLOAD REKAP EXCEL",

                data=output.getvalue(),

                file_name=f"Rekap_Monitoring_{bulan}.xlsx",

                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

            )
