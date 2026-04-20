# 🏭 Integrated Manufacturing & Quality Assurance System
### Built on Odoo 17 · Enterprise-Grade ERP Customization

[![Odoo Version](https://img.shields.io/badge/Odoo-17.0-714B67?style=for-the-badge&logo=odoo)](https://www.odoo.com/)
[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=for-the-badge&logo=docker&logoColor=white)](https://www.docker.com/)
[![License](https://img.shields.io/badge/License-LGPL--3.0-blue?style=for-the-badge)](https://www.gnu.org/licenses/lgpl-3.0.html)
[![Tests](https://img.shields.io/badge/Tests-4%2F4%20Passing-success?style=for-the-badge)](/)

---

## 📌 Project Overview

A production-ready ERP customization built on **Odoo 17** to automate quality control across an electronics manufacturing line (electric fans) through to post-sales warranty management. The system enforces **Quality Gates** — preventing any defective unit from reaching the distribution network without passing automated inspection criteria.

This project demonstrates end-to-end Odoo development skills: **custom module creation, ORM business logic, automated testing, and Docker-based deployment**.

---

## 🎯 Business Problems Solved

| Problem | Solution Implemented |
| :--- | :--- |
| Defective units slipping past production | Hard-constraint QC blocking on `mrp.production` |
| No traceability from factory to end-user | Serial number sync from MO to warranty database |
| Manual warranty lookups causing delays | Real-time warranty dashboard with repair history |
| QC data integrity not enforced | Automated unit tests validating all business rules |

---

## 🛠 Tech Stack

| Layer | Technology |
| :--- | :--- |
| **Backend** | Python 3.10+, Odoo 17 Framework |
| **ORM / Models** | Odoo ORM (`models.Model`, `AbstractModel`) |
| **Frontend** | Odoo Web Library (OWL), QWeb XML, JavaScript |
| **Database** | PostgreSQL 15 |
| **Infrastructure** | Docker & Docker Compose |
| **Testing** | Odoo `TransactionCase` Unit Tests |

---

## 📦 Custom Modules

### 1. `fan_qc_control` — The Quality Gatekeeper

> Extends `mrp.production` with hard-constraint quality control logic.

**Key Implementations:**
- Overrides the `button_mark_done()` action to inject validation logic before any production order can be finalized
- Raises `UserError` with descriptive messages when QC conditions are not met
- Validates technical inspection thresholds: **Noise Level < 60dB**, motor stability score
- Links QC inspection records to production orders via `Many2one` relational field

```python
# Core constraint logic (simplified)
def button_mark_done(self):
    for production in self:
        if not production.lot_producing_id:
            raise UserError(_("Cannot validate: Serial Number has not been assigned."))
        if not production.qc_inspection_id:
            raise UserError(_("Cannot validate: No QC Inspection record found."))
        if production.qc_inspection_id.state == 'fail':
            raise UserError(_("Cannot validate: Unit failed QC inspection (Noise: %.1f dB).") 
                            % production.qc_inspection_id.noise_level)
    return super().button_mark_done()
```

---

### 2. `fan_warranty` — Post-Sales Management

> Automates warranty lifecycle management, triggered by successful production completion.

**Key Implementations:**
- Uses `@api.model_create_multi` and automated actions to register serial numbers into the warranty database upon MO completion
- `warranty.card` model with full CRUD, tracking warranty expiry, repair history, and customer linkage
- Custom **Warranty Dashboard** view built with OWL components for real-time monitoring
- Scheduled action (`ir.cron`) for automated warranty expiry notifications

---

## 🗂 Project Structure

```
odoo-fan-manufacturing/
│
├── fan_qc_control/
│   ├── models/
│   │   ├── mrp_production.py        # MRP override with QC constraints
│   │   └── qc_inspection.py         # QC Inspection model
│   ├── views/
│   │   └── mrp_production_views.xml # Extended production form
│   ├── tests/
│   │   └── test_qc_flow.py          # 4 automated test cases
│   ├── security/
│   │   └── ir.model.access.csv
│   └── __manifest__.py
│
├── fan_warranty/
│   ├── models/
│   │   ├── warranty_card.py         # Warranty model
│   │   └── mrp_production.py        # Serial sync automation
│   ├── views/
│   │   ├── warranty_card_views.xml
│   │   └── warranty_dashboard.xml   # OWL Dashboard
│   ├── static/src/
│   │   └── components/
│   │       └── warranty_dashboard/  # OWL Component
│   ├── security/
│   │   └── ir.model.access.csv
│   └── __manifest__.py
│
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## 🧪 Automated Testing

Business logic integrity is validated through a comprehensive test suite using Odoo's `TransactionCase`. All tests are isolated and run against a dedicated test database.

```bash
docker exec -it odoo-web odoo \
  -d mfg_electronics_prod \
  --test-enable \
  --test-tags /fan_qc_control \
  --stop-after-init
```

### Test Results

| # | Test Case | Scenario | Status |
| :- | :--- | :--- | :---: |
| 01 | `test_01_no_lot_blocks_done` | Production order blocked when Serial Number is unassigned | ✅ Pass |
| 02 | `test_02_no_qc_blocks_done` | Production order blocked when no QC Inspection record exists | ✅ Pass |
| 03 | `test_03_failed_qc_blocks_done` | Production order blocked when unit noise level exceeds 60dB threshold | ✅ Pass |
| 04 | `test_04_passed_qc_permits_done` | Production order completes successfully when all QC criteria are met | ✅ Pass |

**Test architecture highlights:**
- Each test creates its own isolated MO (Manufacturing Order) using `self.env` factory methods
- Mock QC inspection records are created with controlled parameters to test boundary conditions
- `assertRaises(UserError)` is used to assert that the system correctly rejects invalid states

---

## 🚀 Setup & Installation

### Prerequisites

- Docker Engine `24.x+` & Docker Compose `v2.x+`
- Git

### 1. Clone the Repository

```bash
git clone https://github.com/your-username/odoo-fan-manufacturing.git
cd odoo-fan-manufacturing
```

### 2. Configure Environment Variables

```bash
cp .env.example .env
```

Open `.env` and fill in your credentials:

```env
POSTGRES_DB=mfg_electronics_prod
POSTGRES_USER=odoo
POSTGRES_PASSWORD=your_secure_password
ODOO_ADMIN_PASSWD=your_master_password
```

### 3. Build & Run with Docker

```bash
docker-compose up -d
```

This command spins up two services: `odoo-web` (Odoo 17) and `odoo-db` (PostgreSQL 15).

### 4. Initialize the Database & Install Modules

On first run, access the database manager to create the database and install the custom modules:

```
http://localhost:8069/web/database/manager
```

Or via CLI:

```bash
docker exec -it odoo-web odoo \
  -d mfg_electronics_prod \
  -i fan_qc_control,fan_warranty \
  --stop-after-init
```

### 5. Access the System

| Resource | Detail |
| :--- | :--- |
| 🌐 **URL** | http://localhost:8069 |
| 🗄️ **Database** | `mfg_electronics_prod` |
| 🔑 **Login** | Credentials defined in your `.env` file |

---

## 🔑 Key Odoo Concepts Demonstrated

- ✅ **Model Inheritance** — `_inherit = 'mrp.production'` to extend core MRP without modifying source code
- ✅ **ORM Methods** — Custom `@api.constrains`, `@api.onchange`, and method overrides
- ✅ **Automated Actions** — `ir.actions.server` triggered on MO state change for warranty sync
- ✅ **Security** — Record rules and access control via `ir.model.access.csv`
- ✅ **OWL Components** — Modern JavaScript frontend component for the warranty dashboard
- ✅ **Scheduled Actions** — `ir.cron` for periodic warranty expiry checks
- ✅ **Unit Testing** — `TransactionCase` with full setup/teardown isolation

---

## 👤 Author

**[Your Name]**  
Odoo Developer · Python Backend · ERP Specialist

[![LinkedIn](https://img.shields.io/badge/LinkedIn-Connect-0A66C2?style=flat-square&logo=linkedin)](https://linkedin.com/in/your-profile)
[![GitHub](https://img.shields.io/badge/GitHub-Follow-181717?style=flat-square&logo=github)](https://github.com/your-username)
[![Email](https://img.shields.io/badge/Email-Contact-EA4335?style=flat-square&logo=gmail)](mailto:your@email.com)

---

> *"Quality is not an act, it is a habit."* — Built to enforce that habit, automatically.
