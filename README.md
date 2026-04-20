# Integrated Manufacturing & Quality Assurance System (Odoo 17)
[![Odoo Version](https://img.shields.io/badge/Odoo-17.0-purple.svg)](https://www.odoo.com/)
[![License](https://img.shields.io/badge/License-LGPL--3-blue.svg)](https://www.gnu.org/licenses/lgpl-3.0.html)
[![Testing](https://img.shields.io/badge/Tests-Passing-success)](https://github.com/)

## 📌 Project Overview
Sistem ini merupakan solusi ERP terintegrasi yang dirancang untuk mengelola alur produksi pabrik kipas angin hingga ke manajemen garansi di sisi ritel. Studi kasus ini diangkat dari operasional **Toko Soni Elektronik**, memastikan setiap unit yang diproduksi memenuhi standar kualitas tinggi sebelum sampai ke tangan pelanggan.

### 🏢 Business Context
Dalam industri manufaktur elektronik, kegagalan satu komponen kecil dapat merusak reputasi brand. Proyek ini menjembatani proses produksi dengan:
1. **Quality Gatekeeper**: Memastikan tidak ada produk cacat yang keluar dari lantai produksi.
2. **Traceability**: Pelacakan nomor seri (Serial Number) dari tahap bahan baku hingga klaim garansi pelanggan.

---

## 🛠 Tech Stack & Architecture
Sistem dijalankan menggunakan arsitektur containerized untuk konsistensi lingkungan pengembangan dan produksi.

| Layer | Technology |
| :--- | :--- |
| **Backend** | Python 3.10+, Odoo Framework |
| **Database** | PostgreSQL 15 |
| **Frontend** | Odoo Web Library (OWL), XML, JavaScript |
| **Infrastructure** | Docker & Docker Compose |
| **Testing** | Odoo Unit Test (TransactionCase) |

---

## 🚀 Key Modules

### 1. `fan_qc_control` (The Gatekeeper)
Modul inti yang berfungsi sebagai filter kualitas pada `mrp.production`.
- **Constraint Logic**: Memblokir tombol *Mark as Done* jika data QC belum diisi atau hasil QC dinyatakan "Fail".
- **Parameter Teknis**: Validasi ambang batas kebisingan (Noise Level < 60dB) dan stabilitas motor.

### 2. `fan_warranty` (Customer Trust)
Menghubungkan hasil produksi dengan layanan purna jual.
- **Serial Number Sync**: Otomatisasi pembuatan kartu garansi saat produksi selesai.
- **Warranty Dashboard**: Pemantauan masa berlaku garansi secara real-time.

---

## 🧪 Quality Assurance (Automated Testing)
Kualitas kode dijamin melalui unit testing yang mencakup skenario kritis:

```bash
# Command execution
docker exec -it odoo-web odoo -d mfg_electronics_prod --test-enable --test-tags /fan_qc_control --stop-after-init
