-- SIMBA-GURAME MySQL 8.0 Schema & Initial Seed Data
-- Ported faithfully from Modul 5 Relational Schema (12 Entities)

CREATE DATABASE IF NOT EXISTS simba_gurame
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
USE simba_gurame;

SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS evaluasi_siklus_fcr;
DROP TABLE IF EXISTS detail_timbangan_panen;
DROP TABLE IF EXISTS penjualan_panen;
DROP TABLE IF EXISTS log_kualitas_air;
DROP TABLE IF EXISTS sampling_bobot;
DROP TABLE IF EXISTS log_mortalitas;
DROP TABLE IF EXISTS log_pakan_harian;
DROP TABLE IF EXISTS tengkulak;
DROP TABLE IF EXISTS jenis_pakan;
DROP TABLE IF EXISTS siklus_budidaya;
DROP TABLE IF EXISTS kolam;
DROP TABLE IF EXISTS pengguna;
SET FOREIGN_KEY_CHECKS = 1;

-- 1. PENGGUNA
CREATE TABLE pengguna (
    id_pengguna INT AUTO_INCREMENT PRIMARY KEY,
    nama_lengkap VARCHAR(100) NOT NULL,
    email VARCHAR(120) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    peran ENUM('Operator', 'Admin') NOT NULL,
    no_hp VARCHAR(25) NOT NULL,
    status_aktif TINYINT(1) NOT NULL DEFAULT 1,
    dibuat_pada DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. KOLAM
CREATE TABLE kolam (
    id_kolam INT AUTO_INCREMENT PRIMARY KEY,
    kode_kolam VARCHAR(20) NOT NULL UNIQUE,
    nama_kolam VARCHAR(80) NOT NULL,
    jenis_konstruksi ENUM('Tanah', 'Terpal', 'Beton') NOT NULL,
    luas_m2 DECIMAL(8, 2) NOT NULL,
    kapasitas_ekor INT NOT NULL,
    status_aktif TINYINT(1) NOT NULL DEFAULT 1,
    CHECK (luas_m2 > 0),
    CHECK (kapasitas_ekor > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. SIKLUS_BUDIDAYA
CREATE TABLE siklus_budidaya (
    id_siklus INT AUTO_INCREMENT PRIMARY KEY,
    id_kolam INT NOT NULL,
    id_operator INT NOT NULL,
    tanggal_tebar DATE NOT NULL,
    jumlah_tebar_awal INT NOT NULL,
    populasi_saat_ini INT NOT NULL,
    ukuran_awal_cm DECIMAL(5, 2) NOT NULL,
    bobot_rata_awal_gram DECIMAL(8, 2) NOT NULL,
    status_siklus ENUM('Aktif', 'Selesai') NOT NULL DEFAULT 'Aktif',
    tanggal_selesai DATE NULL,
    CONSTRAINT fk_siklus_kolam FOREIGN KEY (id_kolam) REFERENCES kolam(id_kolam) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_siklus_operator FOREIGN KEY (id_operator) REFERENCES pengguna(id_pengguna) ON DELETE RESTRICT ON UPDATE CASCADE,
    CHECK (jumlah_tebar_awal > 0),
    CHECK (populasi_saat_ini >= 0 AND populasi_saat_ini <= jumlah_tebar_awal),
    CHECK (ukuran_awal_cm >= 5.0),
    CHECK (bobot_rata_awal_gram > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. JENIS_PAKAN
CREATE TABLE jenis_pakan (
    id_pakan INT AUTO_INCREMENT PRIMARY KEY,
    kode_pakan VARCHAR(30) NOT NULL UNIQUE,
    nama_pakan VARCHAR(100) NOT NULL,
    ukuran_mm VARCHAR(20) NOT NULL,
    harga_per_kg DECIMAL(12, 2) NOT NULL,
    CHECK (harga_per_kg > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. TENGKULAK
CREATE TABLE tengkulak (
    id_tengkulak INT AUTO_INCREMENT PRIMARY KEY,
    nama_tengkulak VARCHAR(100) NOT NULL,
    no_hp VARCHAR(25) NOT NULL,
    wilayah_asal VARCHAR(80) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. LOG_PAKAN_HARIAN
CREATE TABLE log_pakan_harian (
    id_log_pakan INT AUTO_INCREMENT PRIMARY KEY,
    id_siklus INT NOT NULL,
    id_pakan INT NOT NULL,
    id_operator INT NOT NULL,
    tanggal_pakan DATE NOT NULL,
    waktu_pemberian ENUM('Pagi', 'Sore', 'Gabungan') NOT NULL,
    berat_pakan_kg DECIMAL(10, 2) NOT NULL,
    estimasi_biomassa_kg DECIMAL(10, 2) NOT NULL,
    catatan VARCHAR(255) NULL,
    CONSTRAINT fk_pakan_siklus FOREIGN KEY (id_siklus) REFERENCES siklus_budidaya(id_siklus) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_pakan_jenis FOREIGN KEY (id_pakan) REFERENCES jenis_pakan(id_pakan) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_pakan_operator FOREIGN KEY (id_operator) REFERENCES pengguna(id_pengguna) ON DELETE RESTRICT ON UPDATE CASCADE,
    CHECK (berat_pakan_kg > 0),
    CHECK (estimasi_biomassa_kg >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 7. LOG_MORTALITAS
CREATE TABLE log_mortalitas (
    id_mortalitas INT AUTO_INCREMENT PRIMARY KEY,
    id_siklus INT NOT NULL,
    id_operator INT NOT NULL,
    tanggal_kejadian DATE NOT NULL,
    jumlah_mati INT NOT NULL,
    dugaan_penyebab VARCHAR(120) NOT NULL,
    tindakan_penanganan VARCHAR(200) NOT NULL,
    CONSTRAINT fk_mort_siklus FOREIGN KEY (id_siklus) REFERENCES siklus_budidaya(id_siklus) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_mort_operator FOREIGN KEY (id_operator) REFERENCES pengguna(id_pengguna) ON DELETE RESTRICT ON UPDATE CASCADE,
    CHECK (jumlah_mati > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 8. SAMPLING_BOBOT
CREATE TABLE sampling_bobot (
    id_sampling INT AUTO_INCREMENT PRIMARY KEY,
    id_siklus INT NOT NULL,
    id_operator INT NOT NULL,
    tanggal_sampling DATE NOT NULL,
    bobot_rata_gram DECIMAL(8, 2) NOT NULL,
    panjang_rata_cm DECIMAL(6, 2) NOT NULL,
    catatan VARCHAR(255) NULL,
    CONSTRAINT fk_samp_siklus FOREIGN KEY (id_siklus) REFERENCES siklus_budidaya(id_siklus) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_samp_operator FOREIGN KEY (id_operator) REFERENCES pengguna(id_pengguna) ON DELETE RESTRICT ON UPDATE CASCADE,
    CHECK (bobot_rata_gram > 0),
    CHECK (panjang_rata_cm > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 9. LOG_KUALITAS_AIR
CREATE TABLE log_kualitas_air (
    id_kualitas_air INT AUTO_INCREMENT PRIMARY KEY,
    id_siklus INT NOT NULL,
    id_operator INT NOT NULL,
    tanggal_cek DATE NOT NULL,
    warna_air VARCHAR(60) NOT NULL,
    bau_amonia ENUM('Normal', 'Sedang', 'Pekat') NOT NULL,
    status_sirkulasi_air TINYINT(1) NOT NULL DEFAULT 0,
    catatan VARCHAR(255) NULL,
    CONSTRAINT fk_air_siklus FOREIGN KEY (id_siklus) REFERENCES siklus_budidaya(id_siklus) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_air_operator FOREIGN KEY (id_operator) REFERENCES pengguna(id_pengguna) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 10. PENJUALAN_PANEN
CREATE TABLE penjualan_panen (
    id_panen INT AUTO_INCREMENT PRIMARY KEY,
    kode_transaksi VARCHAR(30) NOT NULL UNIQUE,
    id_siklus INT NOT NULL,
    id_tengkulak INT NOT NULL,
    id_admin INT NOT NULL,
    tanggal_panen DATE NOT NULL,
    total_bruto_kg DECIMAL(10, 2) NOT NULL,
    total_tara_kg DECIMAL(10, 2) NOT NULL,
    total_netto_kg DECIMAL(10, 2) NOT NULL,
    harga_per_kg DECIMAL(12, 2) NOT NULL,
    total_nilai_tunai DECIMAL(14, 2) NOT NULL,
    metode_bayar ENUM('Tunai') NOT NULL DEFAULT 'Tunai',
    status_bayar ENUM('Lunas') NOT NULL DEFAULT 'Lunas',
    CONSTRAINT fk_panen_siklus FOREIGN KEY (id_siklus) REFERENCES siklus_budidaya(id_siklus) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_panen_tengkulak FOREIGN KEY (id_tengkulak) REFERENCES tengkulak(id_tengkulak) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_panen_admin FOREIGN KEY (id_admin) REFERENCES pengguna(id_pengguna) ON DELETE RESTRICT ON UPDATE CASCADE,
    CHECK (total_bruto_kg > 0),
    CHECK (total_tara_kg >= 0),
    CHECK (total_netto_kg > 0),
    CHECK (harga_per_kg > 0),
    CHECK (total_nilai_tunai > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 11. DETAIL_TIMBANGAN_PANEN
CREATE TABLE detail_timbangan_panen (
    id_detail INT AUTO_INCREMENT PRIMARY KEY,
    id_panen INT NOT NULL,
    no_urut_keranjang INT NOT NULL,
    berat_bruto_kg DECIMAL(8, 2) NOT NULL,
    berat_tara_kg DECIMAL(8, 2) NOT NULL,
    berat_netto_kg DECIMAL(8, 2) NOT NULL,
    CONSTRAINT fk_detail_panen FOREIGN KEY (id_panen) REFERENCES penjualan_panen(id_panen) ON DELETE CASCADE ON UPDATE CASCADE,
    CHECK (no_urut_keranjang > 0),
    CHECK (berat_bruto_kg > 0),
    CHECK (berat_tara_kg >= 0),
    CHECK (berat_netto_kg > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 12. EVALUASI_SIKLUS_FCR
CREATE TABLE evaluasi_siklus_fcr (
    id_evaluasi INT AUTO_INCREMENT PRIMARY KEY,
    id_siklus INT NOT NULL UNIQUE,
    total_pakan_kg DECIMAL(12, 2) NOT NULL,
    total_panen_netto_kg DECIMAL(12, 2) NOT NULL,
    bobot_benih_awal_kg DECIMAL(10, 2) NOT NULL,
    fcr_akhir DECIMAL(6, 2) NOT NULL,
    tanggal_evaluasi DATE NOT NULL,
    CONSTRAINT fk_eval_siklus FOREIGN KEY (id_siklus) REFERENCES siklus_budidaya(id_siklus) ON DELETE RESTRICT ON UPDATE CASCADE,
    CHECK (total_pakan_kg >= 0),
    CHECK (total_panen_netto_kg > 0),
    CHECK (bobot_benih_awal_kg >= 0),
    CHECK (fcr_akhir >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE INDEX idx_siklus_status ON siklus_budidaya(status_siklus);
CREATE INDEX idx_pakan_siklus_tgl ON log_pakan_harian(id_siklus, tanggal_pakan);
CREATE INDEX idx_samp_siklus_tgl ON sampling_bobot(id_siklus, tanggal_sampling);
CREATE INDEX idx_air_siklus_tgl ON log_kualitas_air(id_siklus, tanggal_cek);

-- =========================================================================
-- SEED DATA (Konsisten dengan Modul 5 + Telemetri Siklus Aktif)
-- Password Admin/Pemilik: admin2026 | Password Operator: gurame2026
-- =========================================================================

INSERT INTO pengguna (id_pengguna, nama_lengkap, email, password_hash, peran, no_hp, status_aktif) VALUES
(1, 'Haji Slamet Riyadi', 'slamet.pemilik@simbagurame.local', '$2b$10$amDTrby4.Zyckr8mTo5YKutj7e/Nc5h57S3j4RdpuLqeXFc2sbBiS', 'Admin', '081234560001', 1),
(2, 'M. Fadli Rohman', 'fadli.operator@simbagurame.local', '$2b$10$hPEktGEK6blMkMC7PqgGuuBDdTigOI0adp513QiyHE70TzrV/iIWC', 'Operator', '081234560002', 1),
(3, 'Ahmad Fauzan', 'fauzan.operator@simbagurame.local', '$2b$10$hPEktGEK6blMkMC7PqgGuuBDdTigOI0adp513QiyHE70TzrV/iIWC', 'Operator', '081234560003', 1),
(4, 'Rendra Pratama', 'rendra.operator@simbagurame.local', '$2b$10$hPEktGEK6blMkMC7PqgGuuBDdTigOI0adp513QiyHE70TzrV/iIWC', 'Operator', '081234560004', 1),
(5, 'Siti Nurhaliza', 'siti.admin@simbagurame.local', '$2b$10$amDTrby4.Zyckr8mTo5YKutj7e/Nc5h57S3j4RdpuLqeXFc2sbBiS', 'Admin', '081234560005', 1);

INSERT INTO kolam (id_kolam, kode_kolam, nama_kolam, jenis_konstruksi, luas_m2, kapasitas_ekor, status_aktif) VALUES
(1, 'KLM-A1', 'Kolam Terpal A1', 'Terpal', 40.0, 2000, 1),
(2, 'KLM-B1', 'Kolam Beton B1', 'Beton', 60.0, 2500, 1),
(3, 'KLM-C1', 'Kolam Tanah C1', 'Tanah', 80.0, 3000, 1),
(4, 'KLM-A2', 'Kolam Terpal A2', 'Terpal', 35.0, 1800, 1),
(5, 'KLM-B2', 'Kolam Beton B2', 'Beton', 50.0, 2200, 1);

INSERT INTO siklus_budidaya (id_siklus, id_kolam, id_operator, tanggal_tebar, jumlah_tebar_awal, populasi_saat_ini, ukuran_awal_cm, bobot_rata_awal_gram, status_siklus, tanggal_selesai) VALUES
(1, 1, 2, '2026-01-10', 2000, 1920, 7.5, 12.5, 'Selesai', '2026-10-15'),
(2, 5, 3, '2026-02-01', 2200, 2110, 8.0, 14.0, 'Selesai', '2026-11-01'),
(3, 2, 2, '2026-05-15', 2500, 2415, 7.5, 13.0, 'Aktif', NULL),
(4, 3, 4, '2026-03-01', 3000, 2860, 8.0, 15.0, 'Aktif', NULL),
(5, 4, 3, '2026-08-20', 1800, 1750, 7.0, 11.0, 'Aktif', NULL);

INSERT INTO jenis_pakan (id_pakan, kode_pakan, nama_pakan, ukuran_mm, harga_per_kg) VALUES
(1, 'PF-800', 'Prima Feed PF-800 (Halus)', '0.8 mm', 16500),
(2, 'PF-1000', 'Prima Feed PF-1000 (Awal)', '1.0 mm', 16000),
(3, '788-1', 'Hi-Pro-Vite 788-1 (Kecil)', '2.0 mm', 13500),
(4, '788-2', 'Hi-Pro-Vite 788-2 (Sedang)', '3.0 mm', 13200),
(5, '788-3', 'Hi-Pro-Vite 788-3 (Finisher)', '4.0 mm', 12800);

INSERT INTO tengkulak (id_tengkulak, nama_tengkulak, no_hp, wilayah_asal) VALUES
(1, 'Haji Abdullah (Kediri)', '081334455661', 'Kediri'),
(2, 'Mas Budi Santoso (Turen)', '081334455662', 'Turen, Malang'),
(3, 'Bu Siti Aminah (Kepanjen)', '081334455663', 'Kepanjen, Malang'),
(4, 'Pak Eko Wijaya (Blitar)', '081334455664', 'Blitar'),
(5, 'CV Berkah Mina (Malang)', '081334455665', 'Kota Malang');

-- Siklus 1 Histori Pakan (Modul 5) + Siklus Aktif (#3, #4, #5)
INSERT INTO log_pakan_harian (id_siklus, id_pakan, id_operator, tanggal_pakan, waktu_pemberian, berat_pakan_kg, estimasi_biomassa_kg, catatan) VALUES
(1, 1, 2, '2026-01-12', 'Pagi', 0.8, 25.0, 'Pelet awal bibit 7-8 cm'),
(1, 2, 2, '2026-02-15', 'Gabungan', 2.4, 80.0, 'Transisi PF-1000'),
(1, 3, 2, '2026-03-20', 'Gabungan', 6.0, 200.0, 'Fase pertumbuhan 788-1'),
(1, 3, 2, '2026-04-25', 'Gabungan', 12.0, 400.0, 'Nafsu makan stabil'),
(1, 4, 2, '2026-05-30', 'Gabungan', 21.0, 700.0, 'Transisi pelet 788-2'),
(1, 4, 2, '2026-06-28', 'Gabungan', 30.0, 1000.0, 'Dosis tepat 3%'),
(1, 4, 2, '2026-07-30', 'Gabungan', 42.0, 1400.0, 'Cuaca cerah'),
(1, 5, 2, '2026-08-31', 'Gabungan', 54.0, 1800.0, 'Masuk pakan finisher 788-3'),
(1, 5, 2, '2026-09-30', 'Gabungan', 60.0, 2000.0, 'Pembesaran akhir'),
(1, 5, 2, '2026-10-12', 'Pagi', 30.0, 2350.0, 'Puasa parsial jelang panen'),
(3, 4, 2, '2026-11-30', 'Gabungan', 23.0, 772.8, 'Pakan harian dosis 3% Beton B1'),
(3, 4, 2, '2026-12-01', 'Gabungan', 23.1, 772.8, 'Nafsu makan baik pagi dan sore'),
(3, 3, 2, '2026-09-15', 'Gabungan', 1074.4, 520.0, 'Akumulasi konsumsi pelet fase tumbuh Siklus #3'),
(4, 5, 4, '2026-11-30', 'Gabungan', 46.2, 1544.4, 'Pembesaran finisher Tanah C1'),
(4, 5, 4, '2026-12-01', 'Gabungan', 46.0, 1544.4, 'Persiapan panen konsumsi >= 5 ons'),
(4, 4, 4, '2026-08-20', 'Gabungan', 1797.8, 1100.0, 'Akumulasi konsumsi pelet fase tumbuh Siklus #4'),
(5, 3, 3, '2026-12-01', 'Gabungan', 9.4, 315.0, 'Pembesaran awal Terpal A2'),
(5, 2, 3, '2026-10-15', 'Gabungan', 475.6, 180.0, 'Akumulasi konsumsi pelet awal Siklus #5');

-- Mortalitas Siklus 1 + Aktif
INSERT INTO log_mortalitas (id_siklus, id_operator, tanggal_kejadian, jumlah_mati, dugaan_penyebab, tindakan_penanganan) VALUES
(1, 2, '2026-01-18', 15, 'Stres pascatebar', 'Karantina awal dan penggaraman'),
(1, 2, '2026-02-05', 10, 'Hujan deras pH turun', 'Penambahan kapur dolomit'),
(1, 2, '2026-03-11', 8, 'Jamur awal ringan', 'Penggantian 30% air permukaan'),
(1, 2, '2026-04-09', 7, 'Predasi burung', 'Pemasangan jaring paranet'),
(1, 2, '2026-05-14', 12, 'Amonia naik', 'Sirkulasi air dasar kolam'),
(1, 2, '2026-06-19', 6, 'Gejala Aeromonas (borok sirip)', 'Pisahkan ikan bergejala'),
(1, 2, '2026-07-22', 8, 'Fluktuasi suhu malam', 'Kurangi jatah pakan sore 20%'),
(1, 2, '2026-08-18', 5, 'Kompetisi ruang', 'Penjarangan bertahap'),
(1, 2, '2026-09-12', 4, 'Jamur ringan', 'Probiotik + sirkulasi air'),
(1, 2, '2026-10-01', 5, 'Kematian alami akhir siklus', 'Siapkan jadwal panen'),
(3, 2, '2026-11-28', 3, 'Stres fluktuasi hujan', 'Pemantauan aerasi dan garam krosok'),
(4, 4, '2026-11-12', 5, 'Amonia mulai tinggi', 'Disarankan sirkulasi dasar');

-- Sampling Bobot Siklus 1 + Aktif (#3, #4, #5)
INSERT INTO sampling_bobot (id_siklus, id_operator, tanggal_sampling, bobot_rata_gram, panjang_rata_cm, catatan) VALUES
(1, 2, '2026-01-25', 18.0, 8.5, 'Adaptasi minggu ke-2 baik'),
(1, 2, '2026-02-25', 45.0, 11.2, 'Seragam di ukuran 11 cm'),
(1, 2, '2026-03-25', 95.0, 13.8, 'Pertumbuhan optimal'),
(1, 2, '2026-04-25', 160.0, 16.0, 'Masuk kelas 6 ekor/kg'),
(1, 2, '2026-05-25', 240.0, 18.4, 'Cocok pelet 788-2'),
(1, 2, '2026-06-25', 350.0, 20.5, 'Mulai masuk kategori konsumsi'),
(1, 2, '2026-07-25', 480.0, 22.8, 'Mendekati 5 ons per ekor'),
(1, 2, '2026-08-25', 620.0, 25.0, 'Ukuran konsumsi favorit rumah makan'),
(1, 2, '2026-09-25', 790.0, 27.1, 'Siap koordinasi tengkulak'),
(1, 2, '2026-10-10', 895.0, 28.5, 'Final pra-panen'),
(3, 2, '2026-11-29', 320.0, 20.5, 'Pertumbuhan stabil Kolam Beton B1'),
(4, 4, '2026-12-01', 540.0, 24.5, 'Sudah masuk bobot konsumsi >= 5 ons siap panen'),
(5, 3, '2026-11-30', 180.0, 16.5, 'Pertumbuhan fase menengah Terpal A2');

-- Kualitas Air Siklus 1 + Aktif (Siklus 4 sengaja > 21 hari & Pekat agar memicu alert UC-13 nyata!)
INSERT INTO log_kualitas_air (id_siklus, id_operator, tanggal_cek, warna_air, bau_amonia, status_sirkulasi_air, catatan) VALUES
(1, 2, '2026-01-20', 'Hijau Cerah', 'Normal', 0, 'Plankton stabil'),
(1, 2, '2026-02-20', 'Hijau Sedang', 'Normal', 1, 'Sirkulasi rutin bulanan'),
(1, 2, '2026-03-22', 'Hijau Keruh', 'Sedang', 1, 'Sirkulasi 40% dasar kolam'),
(1, 2, '2026-04-20', 'Hijau Cerah', 'Normal', 0, 'Kondisi air sehat'),
(1, 2, '2026-05-18', 'Hijau Pekat', 'Pekat', 1, 'Darurat amonia ditangani dengan buang dasar'),
(1, 2, '2026-06-20', 'Hijau Cerah', 'Normal', 0, 'Pasca sirkulasi kembali normal'),
(1, 2, '2026-07-24', 'Hijau Sedang', 'Sedang', 1, 'Sirkulasi rutin'),
(1, 2, '2026-08-22', 'Hijau Cerah', 'Normal', 0, 'Oksigen cukup'),
(1, 2, '2026-09-21', 'Hijau Keruh', 'Sedang', 1, 'Sirkulasi jelang panen'),
(1, 2, '2026-10-08', 'Hijau Cerah', 'Normal', 0, 'Siap kuras untuk panen total'),
(3, 2, DATE_SUB(CURDATE(), INTERVAL 8 DAY), 'Hijau Cerah Stabil', 'Normal', 1, 'Sirkulasi rutin 8 hari lalu'),
(4, 4, DATE_SUB(CURDATE(), INTERVAL 24 DAY), 'Hijau Pekat', 'Pekat', 0, 'Perlu segera sirkulasi air (Alert UC-13)'),
(5, 3, DATE_SUB(CURDATE(), INTERVAL 11 DAY), 'Hijau Cerah Stabil', 'Normal', 1, 'Air jernih kehijauan terkendali');

-- Panen Historis Siklus 1 & 2 + Detail 10 Keranjang Panen #1 + Evaluasi FCR #1
INSERT INTO penjualan_panen (id_panen, kode_transaksi, id_siklus, id_tengkulak, id_admin, tanggal_panen, total_bruto_kg, total_tara_kg, total_netto_kg, harga_per_kg, total_nilai_tunai, metode_bayar, status_bayar) VALUES
(1, 'PN-2026-0001', 1, 1, 1, '2026-10-15', 2525.0, 150.0, 2375.0, 32000, 76000000, 'Tunai', 'Lunas'),
(2, 'PN-2026-0002', 2, 2, 1, '2026-11-01', 2680.0, 160.0, 2520.0, 31500, 79380000, 'Tunai', 'Lunas');

INSERT INTO detail_timbangan_panen (id_panen, no_urut_keranjang, berat_bruto_kg, berat_tara_kg, berat_netto_kg) VALUES
(1, 1, 250.0, 15.0, 235.0),
(1, 2, 255.0, 15.0, 240.0),
(1, 3, 248.0, 15.0, 233.0),
(1, 4, 260.0, 15.0, 245.0),
(1, 5, 252.0, 15.0, 237.0),
(1, 6, 245.0, 15.0, 230.0),
(1, 7, 258.0, 15.0, 243.0),
(1, 8, 251.0, 15.0, 236.0),
(1, 9, 254.0, 15.0, 239.0),
(1, 10, 252.0, 15.0, 237.0);

INSERT INTO evaluasi_siklus_fcr (id_evaluasi, id_siklus, total_pakan_kg, total_panen_netto_kg, bobot_benih_awal_kg, fcr_akhir, tanggal_evaluasi) VALUES
(1, 1, 2920.0, 2375.0, 25.0, 1.24, '2026-10-15'),
(2, 2, 3310.0, 2520.0, 30.8, 1.33, '2026-11-01');
