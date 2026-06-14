import streamlit as st
import numpy as np
import matplotlib.pyplot as plt
from scipy import interpolate
import pandas as pd
import io

# ==========================================
# KONFIGURASI PENGATURAN HALAMAN WEB
# ==========================================
st.set_page_config(page_title="Geolistrik 1D WebApp", layout="wide", page_icon="🌍")
st.title("🌍 Pemodelan & Pencocokan Geolistrik 1D")
st.markdown("Masukkan **Data Lapangan** pada tabel pertama (atau unggah file Excel), lalu atur **Parameter Lapisan** pada tabel kedua hingga kurva model (garis biru) sejajar dengan data lapangan (titik biru).")

col1, col2 = st.columns([1, 2])

# ==========================================
# KIRI: ANTARMUKA PENGGUNA (INPUT)
# ==========================================
with col1:
    # --- TABEL 1: DATA LAPANGAN ---
    st.subheader("📍 1. Data Lapangan")
    
    # Toggle Mode Input
    input_mode = st.radio("Pilih Format Data Input:", 
                          ["Data Mentah (Arus & Tegangan)", "Data Matang (Resistivitas)"], 
                          horizontal=True,
                          help="Pilih Data Mentah jika Anda ingin sistem menghitung nilai Resistivitas Semu secara otomatis berdasarkan V dan I.")

    uploaded_file = st.file_uploader("📂 Unggah Data Alat (Excel/CSV)", type=["xlsx", "xls", "csv"])
    
    # ==========================================
    # LOGIKA MODE DATA MENTAH (V & I)
    # ==========================================
    if input_mode == "Data Mentah (Arus & Tegangan)":
        df_field = pd.DataFrame({
            "MN/2 (m)": [0.0] * 5,
            "AB/2 (m)": [0.0] * 5,
            "Arus / I (mA)": [0.0] * 5,
            "Tegangan / V (mV)": [0.0] * 5
        })
        
        # Logika Pemrosesan File Excel (Membaca persis seperti gambar yang Anda kirim)
        if uploaded_file is not None:
            try:
                df_up = pd.read_csv(uploaded_file) if uploaded_file.name.endswith('.csv') else pd.read_excel(uploaded_file)
                # Mengecek apakah ada minimal 5 kolom (Sesuai gambar: MN/2, AB/2, K, I, V)
                if len(df_up.columns) >= 5:
                    df_field = pd.DataFrame({
                        "MN/2 (m)": df_up.iloc[:, 0].fillna(0.0).astype(float),
                        "AB/2 (m)": df_up.iloc[:, 1].fillna(0.0).astype(float),
                        "Arus / I (mA)": df_up.iloc[:, 3].fillna(0.0).astype(float), # Mengambil kolom D (I)
                        "Tegangan / V (mV)": df_up.iloc[:, 4].fillna(0.0).astype(float) # Mengambil kolom E (V)
                    })
                    st.success(f"✅ Berhasil memuat format mentah dari {uploaded_file.name}")
                else:
                    st.error("File tidak memiliki cukup kolom untuk mode Data Mentah.")
            except Exception as e:
                st.error(f"Gagal membaca file. (Error: {e})")

        edited_field = st.data_editor(df_field, num_rows="dynamic", hide_index=True, use_container_width=True)
        clean_field = edited_field.dropna()
        # Filter angka nol agar tidak error dibagi nol saat hitung rumus
        clean_field = clean_field[(clean_field["AB/2 (m)"] > 0) & (clean_field["MN/2 (m)"] > 0) & (clean_field["Arus / I (mA)"] > 0)]
        
        # Ekstrak data untuk grafik
        pos_field_user = clean_field["AB/2 (m)"].astype(float).tolist()
        
        # --- PERHITUNGAN OTOMATIS RHO (SCHLUMBERGER) ---
        mn = clean_field["MN/2 (m)"].astype(float)
        ab = clean_field["AB/2 (m)"].astype(float)
        i_ma = clean_field["Arus / I (mA)"].astype(float)
        v_mv = clean_field["Tegangan / V (mV)"].astype(float)
        
        K_factor = np.pi * ((ab**2) - (mn**2)) / (2 * mn)
        rho_calc = K_factor * (v_mv / i_ma)
        res_field_user = np.abs(rho_calc).tolist() # Nilai absolut agar aman saat di-plot log
        
        # Tampilkan tabel hasil kalkulasi bayangan
        if len(pos_field_user) > 0:
            with st.expander("👁️ Lihat Hasil Kalkulasi Resistivitas Otomatis"):
                df_calc = pd.DataFrame({
                    "AB/2 (m)": pos_field_user,
                    "K Factor": K_factor.round(2),
                    "App. Rho (ohm.m)": rho_calc.round(2)
                })
                st.dataframe(df_calc, use_container_width=True)

    # ==========================================
    # LOGIKA MODE DATA MATANG (Resistivitas)
    # ==========================================
    else:
        df_field = pd.DataFrame({
            "Spasi AB/2 (m)": [0.0] * 5,
            "Observed Data (ohm.m)": [0.0] * 5
        })
        
        if uploaded_file is not None:
            try:
                df_up = pd.read_csv(uploaded_file) if uploaded_file.name.endswith('.csv') else pd.read_excel(uploaded_file)
                if len(df_up.columns) >= 2:
                    df_field = pd.DataFrame({
                        "Spasi AB/2 (m)": df_up.iloc[:, 0].fillna(0.0).astype(float),
                        "Observed Data (ohm.m)": df_up.iloc[:, 1].fillna(0.0).astype(float)
                    })
                    st.success(f"✅ Berhasil memuat data dari {uploaded_file.name}")
            except Exception as e:
                st.error(f"Gagal membaca file. (Error: {e})")

        edited_field = st.data_editor(df_field, num_rows="dynamic", hide_index=True, use_container_width=True)
        clean_field = edited_field.dropna(subset=["Spasi AB/2 (m)", "Observed Data (ohm.m)"])
        clean_field = clean_field[(clean_field["Spasi AB/2 (m)"] > 0) & (clean_field["Observed Data (ohm.m)"] > 0)]
        
        pos_field_user = clean_field["Spasi AB/2 (m)"].astype(float).tolist()
        res_field_user = clean_field["Observed Data (ohm.m)"].astype(float).tolist()


    st.markdown("---")

    # --- TABEL 2: PARAMETER MODEL ---
    st.subheader("⚙️ 2. Parameter Model Lapisan")
    df_model = pd.DataFrame({
        "Kedalaman Bawah (m)": [0.0, 0.0, 0.0],
        "Resistivitas (ohm.m)": [0.0, 0.0, 0.0]
    })
    
    edited_model = st.data_editor(df_model, num_rows="dynamic", hide_index=True, use_container_width=True)
    clean_model = edited_model.dropna(subset=["Kedalaman Bawah (m)", "Resistivitas (ohm.m)"])
    clean_model = clean_model[(clean_model["Kedalaman Bawah (m)"] > 0) & (clean_model["Resistivitas (ohm.m)"] > 0)]
    clean_model = clean_model.sort_values(by="Kedalaman Bawah (m)")
    
    depth_mdl = clean_model["Kedalaman Bawah (m)"].astype(float).tolist()
    res_mdl = clean_model["Resistivitas (ohm.m)"].astype(float).tolist()

    # --- PENGATURAN VISUAL GRAFIK ---
    st.markdown("---")
    with st.expander("🛠️ Pengaturan Visual Grafik"):
        show_grid_major = st.checkbox("Tampilkan Grid Utama", value=True)
        show_grid_minor = st.checkbox("Tampilkan Grid Minor (Log)", value=True)
        show_annotations = st.checkbox("Tampilkan Label Nilai Resistivitas pada Grafik", value=True)


# ==========================================
# KANAN: PROSES, METRIK & VISUALISASI
# ==========================================
with col2:
    has_field_data = len(pos_field_user) > 0
    has_model_data = len(depth_mdl) > 0 and len(res_mdl) > 0 and len(depth_mdl) == len(res_mdl)

    # PANEL METRIK (DASHBOARD STYLE)
    if has_model_data or has_field_data:
        m1, m2, m3 = st.columns(3)
        with m2:
            st.metric(label="Jumlah Lapisan Terdeteksi", value=f"{len(depth_mdl)} Lapis" if has_model_data else "-")
        with m3:
            st.metric(label="Penetrasi Maksimal", value=f"{max(depth_mdl)} m" if has_model_data else "-", help="Kedalaman lapisan paling bawah.")

    st.subheader("📊 Grafik Kurva Matching")

    if has_field_data or has_model_data:
        
        fig, ax = plt.subplots(figsize=(10, 6))
        ax.set_xlabel("Electrode Spacing AB/2 (m)", fontweight='bold')
        ax.set_ylabel("Apparent Resistivity (ohm·m)", fontweight='bold')
        ax.set_xscale("log")
        ax.set_yscale("log")

        if has_field_data:
            ax.plot(pos_field_user, res_field_user, "o", label="Observed Data (Lapangan)", markersize=6, color="blue", markerfacecolor="blue", markeredgecolor="blue")

        RMS = 0.0
        if has_model_data:
            lyr_thickness = [depth_mdl[0]]
            for i in range(len(depth_mdl) - 1):
                lyr_thickness.append(depth_mdl[i + 1] - depth_mdl[i])

            L = np.linspace(-14, 23, 23 + 14 + 1)
            I = [10 ** (i / 6) / 1.14 for i in L]
            K = [-0.000318, 0.002072, -0.004978, 0.01125, -0.02521, 0.05812, -0.1436,  0.393, -1.1324, 2.7044, -3.4507, 0.4248, 1.1817, 0.6194, 0.2374, 0.08688,  0.0235,  0.01284, -0.001198, 0.003042]

            length = len(lyr_thickness)
            Transform = []

            for j in I:
                results = [None] * length
                for i in range(length)[::-1]:
                    if i == length - 1:
                        results[i] = res_mdl[i]
                    else:
                        exp_term = (2 / (1 + np.exp(-2 * lyr_thickness[i] / j))) - 1
                        results[i] = ((results[i + 1] + res_mdl[i] * exp_term) / (1 + results[i + 1] * exp_term / res_mdl[i]))
                Transform.append(results)

            Transform = np.array(Transform)
            Lineal_Filters = []
            for c, k in enumerate(K):
                results = [k * Transform[j + c, 0] for j in range(19)]
                Lineal_Filters.append(results)

            Lineal_Filters = np.array(Lineal_Filters)
            res = [np.sum(Lineal_Filters[:, i]) for i in range(len(Lineal_Filters[0]))]

            depth = [1]
            for i in range(len(res) - 1):
                depth.append(depth[i] * 10 ** (1 / 6))

            box_res = []
            for r in res_mdl: box_res.extend([r, r])
            box_depth = [0]
            for d in depth_mdl: box_depth.extend([d, d])
            box_depth = box_depth[:-1]

            ax.plot(depth, res, label="Calculated Curve (Model)", linewidth=2.5, color="#1f77b4")
            ax.plot(box_depth, box_res, label="Model Parameters (Lapisan)", linewidth=2, linestyle="-", color="#17becf")

            if has_field_data:
                valid_indices = [i for i, p in enumerate(pos_field_user) if min(depth) <= p <= max(depth)]
                pos_field_valid = [pos_field_user[i] for i in valid_indices]
                res_field_valid = [res_field_user[i] for i in valid_indices]

                if len(pos_field_valid) > 0:
                    f = interpolate.interp1d(depth, res, bounds_error=False, fill_value="extrapolate")
                    res_interp = f(pos_field_valid)
                    RMS = np.sqrt(np.mean((np.array(res_field_valid) - np.array(res_interp)) ** 2))

            if show_annotations:
                for i in range(len(res_mdl)):
                    ax.text(depth_mdl[i], res_mdl[i], f" {res_mdl[i]} Ωm", color="#17becf", fontsize=9, va='bottom', ha='right', fontweight='bold')

        if show_grid_major: ax.grid(True, which="major", linestyle="-", linewidth=0.8, alpha=0.7)
        if show_grid_minor: ax.grid(True, which="minor", linestyle=":", linewidth=0.5, alpha=0.5)
            
        ax.legend(loc="upper right", framealpha=0.9)
        st.pyplot(fig)

        if has_model_data and has_field_data:
            with m1:
                if RMS > 0:
                    st.metric(label="Tingkat Kecocokan (RMS Error)", value=f"{RMS:.2f}%", delta="Bagus (< 10%)" if RMS < 10 else "Perlu Disesuaikan", delta_color="inverse" if RMS >= 10 else "normal")
                else:
                    st.metric(label="Tingkat Kecocokan (RMS Error)", value="N/A", help="Rentang kedalaman tidak beririsan.")
        else:
            with m1:
                st.metric(label="Tingkat Kecocokan (RMS Error)", value="Menunggu Data...")

        # EXPORT CENTER
        if has_model_data:
            st.markdown("---")
            st.subheader("💾 Export Hasil")
            col_d1, col_d2 = st.columns(2)
            
            buf = io.BytesIO()
            fig.savefig(buf, format="png", dpi=300, bbox_inches="tight")
            gambar_png = buf.getvalue()
            col_d1.download_button("🖼️ Unduh Grafik (PNG)", data=gambar_png, file_name="Grafik_Matching.png", mime="image/png", use_container_width=True)
            
            csv_data = clean_model.to_csv(index=False).encode('utf-8')
            col_d2.download_button("📄 Unduh Tabel Model (CSV)", data=csv_data, file_name="Data_Model_Lapisan.csv", mime="text/csv", use_container_width=True)
            
        plt.close(fig)

    else:
        st.info("👈 **Area Kosong.** \n\nSilakan isi **Tabel 1 (Data Lapangan)** untuk memunculkan titik acuan grafik.")