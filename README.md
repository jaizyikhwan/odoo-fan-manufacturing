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

| Problem                              | Solution Implemented                                                                              |
| :----------------------------------- | :------------------------------------------------------------------------------------------------ |
| **Defective units on distribution**  | Hard-constraint QC gatekeeper blocks Manufacturing Order completion without successful inspection |
| **No traceability factory→end-user** | Serial number (stock.lot) sync from MO to warranty database on production completion              |
| **Manual warranty lookups delays**   | Real-time OWL-based warranty dashboard + REST API for instant verification                        |
| **QC data integrity not enforced**   | Automated TransactionCase tests validate all business rules (4 passing test cases)                |
| **Product liability tracking**       | Warranty lifecycle management with expiry tracking and repair history logging                     |
| **Unplanned compliance failures**    | Hardcoded noise level thresholds and multi-criteria QC validation prevent non-conforming units    |

---

## 🔄 Manufacturing & Warranty Workflow

```
1. CREATE MO (Manufacturing Order)
   └─ Product must have tracking='serial'

2. CONFIRM MO
   └─ System assigns lot_producing_id (serial number)

3. QC INSPECTION (Smart Button)
   ├─ Visual Check: Pass/Fail
   ├─ Motor Test: Pass/Fail
   └─ Noise Level: < 60dB (numeric threshold)

4. MARK AS DONE (Gatekeeper validation)
   ├─ ✓ lot_producing_id exists
   ├─ ✓ QC check record exists
   └─ ✓ QC check PASSED all criteria
   │
   ├─ FAIL → UserError (block, show reason)
   │
   └─ PASS → Continue to inventory

5. WARRANTY CARD AUTO-GENERATED
   ├─ Automatic action triggered on MO completion
   ├─ Link to serial number (stock.lot)
   ├─ State: draft → active → expired/voided
   └─ Can be tracked via OWL Dashboard + REST API

6. WARRANTY LIFECYCLE MANAGEMENT
   ├─ start_date: Today
   ├─ end_date: Computed (start_date + duration_months)
   ├─ repair_count: Track service history
   └─ Cron job: Auto-expires when end_date < today
```

---

## 🛠 Tech Stack

| Layer              | Technology                                   |
| :----------------- | :------------------------------------------- |
| **Backend**        | Python 3.10+, Odoo 17 Framework              |
| **ORM / Models**   | Odoo ORM (`models.Model`, `AbstractModel`)   |
| **Frontend**       | Odoo Web Library (OWL), QWeb XML, JavaScript |
| **Database**       | PostgreSQL 15                                |
| **Infrastructure** | Docker & Docker Compose                      |
| **Testing**        | Odoo `TransactionCase` Unit Tests            |

---

## 📦 Custom Modules

### 1. `fan_qc_control` — The Quality Gatekeeper

> Extends `mrp.production` with hard-constraint quality control logic and Serial Number tracking.

**Key Implementations:**

- Model **`fan.qc.check`** stores quality control inspection results per serial number (stock.lot)
- Overrides `button_mark_done()` to validate QC criteria before production completion
- Validates multiple inspection thresholds: **Noise Level < 60dB**, Visual Check, Motor Test
- Smart Button with context injection: automatically pre-fills serial number from `lot_producing_id`
- Computed field `allowed_lot_ids` prevents OWL/JS domain evaluation issues by server-side lot filtering
- Links QC checks to production orders with cascade delete for data integrity

**QC Check Criteria:**

- ✅ Visual Check: Pass/Fail selection
- ✅ Motor Test: Pass/Fail selection
- ✅ Noise Level: Numeric value (threshold: 60dB)
- ✅ Serial Number: Many2one link to `stock.lot`

```python
# Core gatekeeper logic (button_mark_done override)
def button_mark_done(self):
    for production in self:
        if not production.lot_producing_id:
            raise UserError(_("No Serial / Lot Number has been set."))
        if not production.qc_check_ids:
            raise UserError(_("No QC inspection record found for this Manufacturing Order."))
        for qc in production.qc_check_ids:
            if not qc.qc_passed:
                raise UserError(
                    _("Unit %s FAILED its QC inspection:\n%s")
                    % (qc.lot_id.name, qc.failure_reason)
                )
    return super().button_mark_done()
```

---

### 2. `fan_warranty` — Post-Sales Warranty Lifecycle

> Automates warranty card generation and lifecycle management, triggered by successful QC completion.

**Key Implementations:**

- **Warranty card model** (`fan.warranty`) with states: Draft → Active → Expired/Voided
- Automatic warranty creation when MO is marked Done + QC passed (via `_create_warranty_if_eligible()`)
- Stores warranty lifecycle: start_date, duration_months, end_date (computed and required at DB level)
- Tracks repair history and customer linkage through Many2one relations to `stock.lot` and `mrp.production`
- **Warranty Dashboard** built with OWL components for real-time monitoring and status visualization
- Scheduled action (`ir.cron`) for automated expiry status updates and notifications
- REST API endpoint integration for third-party warranty verification systems

**Warranty States:**

- `draft`: Initial state, pending QA confirmation
- `active`: Warranty is valid and in effect
- `expired`: Warranty period has ended (auto-updated by cron job)
- `voided`: Manually voided due to DOA, fraud, or other reasons

**OWL Component Architecture:**

- Custom JavaScript component (`warranty_dashboard.js`) renders warranty status board
- SCSS styling (`warranty_dashboard.scss`) for responsive dashboard layout
- XML OWL templates (`warranty_dashboard.xml`) for component rendering
- Bundle management ensures load order: SCSS → XML templates → JS component

---

## 🗂 Project Structure

```
odoo-docker/
│
├── addons/
│   │
│   ├── fan_qc_control/                    # Quality Control Gatekeeper Module
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── fan_qc_check.py           # QC Check model (inspection criteria)
│   │   │   └── mrp_production.py         # MRP override with gatekeeper logic
│   │   ├── views/
│   │   │   ├── fan_qc_check_views.xml    # QC Check form/list/search views
│   │   │   └── mrp_production_views.xml  # Extended MRP with QC smart button
│   │   ├── tests/
│   │   │   ├── __init__.py
│   │   │   └── test_qc_manufacturing.py  # 4 comprehensive test cases
│   │   ├── security/
│   │   │   ├── security.xml              # Group & rule definitions
│   │   │   └── ir.model.access.csv       # Record access control
│   │   └── __manifest__.py
│   │
│   ├── fan_warranty/                      # Warranty Management Module
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── fan_warranty.py           # Warranty card lifecycle + constraints
│   │   │   ├── mrp_production.py         # Serial auto-sync on MO completion
│   │   │   └── stock_lot.py              # Stock lot extensions (optional)
│   │   ├── views/
│   │   │   ├── fan_warranty_views.xml    # Warranty card forms/lists
│   │   │   ├── mrp_production_views.xml  # Extended MRP warranty tracking
│   │   │   ├── stock_lot_views.xml       # Serial number views
│   │   │   └── dashboard_action.xml      # OWL Dashboard action + menuitem
│   │   ├── controllers/
│   │   │   ├── __init__.py
│   │   │   └── warranty_api.py           # REST API endpoint (/warranty/check)
│   │   ├── static/src/
│   │   │   ├── scss/
│   │   │   │   └── warranty_dashboard.scss
│   │   │   ├── xml/
│   │   │   │   └── warranty_dashboard.xml    # OWL template
│   │   │   └── js/
│   │   │       └── warranty_dashboard.js     # OWL component
│   │   ├── security/
│   │   │   └── ir.model.access.csv       # Warranty model access rules
│   │   └── __manifest__.py
│   │
│   ├── muk_web_appsbar/                   # Third-party: Enhanced app bar
│   ├── muk_web_chatter/                   # Third-party: Improved chatter UI
│   ├── muk_web_colors/                    # Third-party: Theme color customization
│   ├── muk_web_dialog/                    # Third-party: Dialog enhancements
│   └── muk_web_theme/                     # Third-party: UI/UX theme
│
├── docker-compose.yml                     # Docker service definition (Odoo + PostgreSQL)
├── README.md                              # This file
└── .env.example                           # Environment variables template
```

---

## 🧪 Automated Testing

Business logic integrity is validated through comprehensive unit tests using Odoo's `TransactionCase`. All tests are isolated and run against a dedicated test database with proper setup/teardown.

### Running Tests

```bash
# Run all fan_qc_control tests
docker exec -it odoo-web odoo \
  -d mfg_electronics_prod \
  --test-enable \
  --test-tags /fan_qc_control \
  --stop-after-init

# Run specific test class
docker exec -it odoo-web odoo \
  -d mfg_electronics_prod \
  --test-enable \
  -m fan_qc_control \
  --stop-after-init
```

### Test Results

| #   | Test Case                        | Scenario                                                                           | Status  |
| :-- | :------------------------------- | :--------------------------------------------------------------------------------- | :-----: |
| 01  | `test_01_no_lot_blocks_done`     | Manufacturing Order blocked when Serial Number is unassigned                       | ✅ Pass |
| 02  | `test_02_no_qc_blocks_done`      | Manufacturing Order blocked when no QC Check record exists for serial number       | ✅ Pass |
| 03  | `test_03_failed_qc_blocks_done`  | Manufacturing Order blocked when unit fails QC criteria (e.g., Noise Level > 60dB) | ✅ Pass |
| 04  | `test_04_passed_qc_permits_done` | Manufacturing Order completes successfully when all QC criteria are met            | ✅ Pass |

**Test architecture highlights:**

- Each test creates an isolated MO with a `fan.qc.check` record using `self.env` factory methods
- QC checks are created with controlled parameters (visual_check, motor_test, noise_level) to test boundary conditions
- `assertRaises(UserError)` validates that the system correctly rejects invalid QC states
- Serial number (stock.lot) creation is required; products must have `tracking='serial'` to trigger the gatekeeper
- Test setup includes BOM and component products to create realistic manufacturing scenarios

---

## 🚀 Setup & Installation

### Prerequisites

- Docker Engine `24.x+` & Docker Compose `v2.x+`
- Git
- macOS, Linux, or WSL (Windows Subsystem for Linux)

### 1. Clone the Repository

```bash
git clone https://github.com/your-username/odoo-docker.git
cd odoo-docker
```

### 2. Configure Environment Variables

```bash
cp .env.example .env
```

Edit `.env` with your preferred credentials:

```env
POSTGRES_DB=mfg_electronics_prod
POSTGRES_USER=odoo
POSTGRES_PASSWORD=your_secure_password
ODOO_MASTER_PASSWORD=your_master_password
```

### 3. Build & Run with Docker Compose

```bash
# Start both Odoo and PostgreSQL services
docker-compose up -d

# Verify services are running
docker-compose ps
```

This spins up two containers:

- **odoo-web**: Odoo 17 application server (port 8069)
- **odoo-db**: PostgreSQL 15 database server

### 4. Initialize the Database & Install Modules

**Option A: Web Interface (recommended for first-time setup)**

Access the database manager:

```
http://localhost:8069/web/database/manager
```

Create a new database `mfg_electronics_prod` and select the following modules to install:

- `fan_qc_control`
- `fan_warranty`

**Option B: Command Line**

```bash
docker exec -it odoo-web odoo \
  -d mfg_electronics_prod \
  -i fan_qc_control,fan_warranty \
  --stop-after-init
```

### 5. Access the System

| Component            | URL / Details                               |
| :------------------- | :------------------------------------------ |
| 🌐 **Web Interface** | http://localhost:8069                       |
| 🗄️ **Database Name** | `mfg_electronics_prod`                      |
| 🔑 **Credentials**   | Admin user (email/password from Odoo setup) |
| 📦 **Modules**       | `fan_qc_control`, `fan_warranty` installed  |

### 6. Verify Installation

```bash
# Check module installation
docker exec -it odoo-web odoo \
  -d mfg_electronics_prod \
  --test-enable \
  -m fan_qc_control \
  --stop-after-init

# Follow logs to confirm test execution
docker-compose logs -f odoo
```

---

## 🔑 Key Odoo Concepts Demonstrated

- ✅ **Model Inheritance** — `_inherit = 'mrp.production'` to extend core MRP without modifying source code
- ✅ **ORM Methods** — Custom `@api.constrains`, `@api.depends`, `@api.onchange`, and method overrides
- ✅ **Computed Fields with Storage** — `end_date` (warranty) and `qc_all_passed` computed at create/update time
- ✅ **Many2many & One2many Relations** — Links between MO, QC Checks, Serial Numbers, and Warranty cards
- ✅ **Security & Access Control** — Role-based record rules and model-level permissions (`ir.model.access.csv`)
- ✅ **OWL Components** — Modern ES6 JavaScript frontend component for warranty dashboard with async rendering
- ✅ **Asset Bundle Management** — SCSS, OWL templates, and JS load order control in `__manifest__.py`
- ✅ **Scheduled Actions** — `ir.cron` jobs for periodic warranty expiry status updates
- ✅ **Unit Testing** — `TransactionCase` with full isolation, fixtures, and error assertions
- ✅ **Automated Actions** — State-triggered server actions for warranty creation on MO completion
- ✅ **Context Injection** — Runtime context construction in Python actions (smart buttons)
- ✅ **Domain Filtering** — Computed fields to bypass OWL/JS domain evaluation limitations

---

## 👤 Author

**Ikhwan Jaizy**  
Odoo 17 Developer | Manufacturing ERP Specialist | Python Backend Engineer

For questions, contributions, or feedback:

- 📧 Email: jaizyikhwan@gmail.com
- 💼 LinkedIn: https://www.linkedin.com/in/jaizyikhwan/

---

## 📝 Additional Notes & Future Enhancements

### Current Scope

✅ QC gatekeeper with hard constraints  
✅ Serial number tracking through production → warranty  
✅ Multi-criteria inspection validation  
✅ Automated warranty lifecycle  
✅ OWL dashboard for real-time monitoring

### Potential Enhancements

- [ ] **Batch QC inspection reports** — PDF export of QC results
- [ ] **Mobile QC app** — Handheld inspection device integration
- [ ] **Advanced analytics** — QC failure rate trends and predictive maintenance
- [ ] **Warehouse integration** — Quarantine/scrap workflow for failed units
- [ ] **Multi-language support** — i18n for Arabic, Chinese, Vietnamese
- [ ] **Barcode scanning** — Automated serial number capture via scanner

---
