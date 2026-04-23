# Manufacturing Quality Assurance & Warranty Management System

**Enterprise-Grade Odoo 17 ERP Customization**

[![Odoo Version](https://img.shields.io/badge/Odoo-17.0-714B67?style=for-the-badge&logo=odoo)](https://www.odoo.com/)
[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=for-the-badge&logo=docker&logoColor=white)](https://www.docker.com/)
[![License](https://img.shields.io/badge/License-LGPL--3.0-blue?style=for-the-badge)](https://www.gnu.org/licenses/lgpl-3.0.html)
[![Test Coverage](https://img.shields.io/badge/Tests-78%2F78%20Passing-success?style=for-the-badge)](./TEST_COVERAGE_SUMMARY.md)

---

## Overview

A production-ready ERP customization for **Odoo 17** that automates quality control and warranty management across electronics manufacturing operations. The system enforces quality gates—preventing defective units from reaching distribution without passing comprehensive automated inspections.

**Key capabilites:** Custom module architecture, ORM business logic implementation, comprehensive test coverage (78 automated tests), and Docker-based deployment infrastructure.

---

## Visual Walkthrough

### QC Control Module

**1. Manufacturing Orders Dashboard**
![Manufacturing Orders](./docs/screenshots/07-manufacturing-orders.png)
Dashboard menampilkan daftar manufacturing orders dengan status QC.

**2. QC Checks List View**
![QC Checks List](./docs/screenshots/02-qc-checks-list.png)
Interface untuk melihat dan mengelola daftar QC checks.

**3. QC Checks Form**
![QC Checks Form](./docs/screenshots/03-qc-checks-form.png)
Form input untuk pencatatan hasil inspeksi QC (visual check, motor test, noise level).

### QC Gatekeeper Validation

**4. Serial Number Requirement**
![QC Gatekeeper - Serial Number](./docs/screenshots/04-qc-gatekeeper-serial-number.png)
Error message ketika mencoba menyelesaikan MO tanpa serial number.

**5. QC Inspection Requirement**
![QC Gatekeeper - No QC Inspection](./docs/screenshots/05-qc-gatekeeper-no-qc-inspection.png)
Validasi yang mencegah penyelesaian MO tanpa QC check record.

### Warranty Management

**6. Warranty Form**
![Warranty Form](./docs/screenshots/06-warranties-form.png)
Warranty card dengan state machine (Draft → Active → Expired/Voided).

### Dashboard & Monitoring

**7. OWL Warranty Dashboard**
![OWL Dashboard](./docs/screenshots/01-owl-dashboard.png)
Real-time dashboard untuk monitoring warranty status dan metrics.

---

## Business Context

| Challenge                        | Solution                                                                                  |
| :------------------------------- | :---------------------------------------------------------------------------------------- |
| **Quality escape prevention**    | Hard-constraint QC gatekeeper enforces inspection completion before MO fulfillment        |
| **End-to-end traceability**      | Automatic serial number synchronization from manufacturing orders to warranty system      |
| **Warranty verification delays** | Real-time OWL dashboard and REST API for instant product warranty status lookups          |
| **Quality data validation**      | Automated test suite (78 tests) enforces comprehensive business rule compliance           |
| **Product liability management** | Integrated warranty lifecycle with expiry tracking and service history logging            |
| **Regulatory compliance**        | Multi-criteria QC validation with defined thresholds (noise level ≤ 60dB) prevent rejects |

---

## Workflow & Process Flow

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

## Technology Stack

| Layer              | Technology                                   |
| :----------------- | :------------------------------------------- |
| **Backend**        | Python 3.10+, Odoo 17 Framework              |
| **ORM / Models**   | Odoo ORM (`models.Model`, `AbstractModel`)   |
| **Frontend**       | Odoo Web Library (OWL), QWeb XML, JavaScript |
| **Database**       | PostgreSQL 15                                |
| **Infrastructure** | Docker & Docker Compose                      |
| **Testing**        | Odoo `TransactionCase` Unit Tests            |

---

## Modules & Components

### 1. Quality Control Module (`fan_qc_control`)

Inspection gatekeeper extending `mrp.production` with hardware-level constraint validation and serial number tracking.

**Key Features:**

- **`fan.qc.check` Model** — Stores inspection results linked to serial numbers (stock.lot)
- **Constraint Validation** — Overrides `button_mark_done()` to enforce QC completion before MO fulfillment
- **Multi-Criteria Inspection** — Validates visual inspection, motor test, and noise level (≤60dB)
- **Smart Buttons** — Context-aware inspection form with automatic serial number pre-population
- **Server-Side Filtering** — Computed field `allowed_lot_ids` optimizes lot availability without OWL domain overhead
- **Data Integrity** — Cascade delete rules maintain referential integrity between QC checks and production orders

**Inspection Criteria:**

| Criterion     | Type        | Specification     |
| :------------ | :---------- | :---------------- |
| Visual Check  | Binary      | Pass / Fail       |
| Motor Test    | Binary      | Pass / Fail       |
| Noise Level   | Threshold   | ≤ 60 dB           |
| Serial Number | Foreign Key | Link to stock.lot |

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

### 2. Warranty Management Module (`fan_warranty`)

Automatic warranty lifecycle management with state transitions triggered by QC completion and production finalization.

**Key Features:**

- **Warranty Card Model** (`fan.warranty`) — State machine implementation (Draft → Active → Expired/Voided)
- **Automatic Generation** — Triggered on MO completion when QC passes via `_create_warranty_if_eligible()`
- **Lifecycle Tracking** — Computes warranty end date and manages active period automatically
- **Repair History** — Logs service events and maintains customer linkage through stock.lot relations
- **Visual Dashboard** — OWL component providing real-time warranty status monitoring and analytics
- **Automated Expiry** — Scheduled cron job updates warranty status and triggers notifications
- **Third-Party Integration** — REST API endpoint for external warranty verification systems

**Warranty States:**

| State   | Description                                  |
| :------ | :------------------------------------------- |
| Draft   | Initial state, awaiting confirmation         |
| Active  | Warranty is valid and in effect              |
| Expired | Warranty period exceeded (auto-updated)      |
| Voided  | Manually voided (DOA, fraud, non-compliance) |

**Frontend Component Architecture:**

- **JavaScript Component** (`warranty_dashboard.js`) — ES6 OWL component managing warranty state and rendering
- **SCSS Styling** (`warranty_dashboard.scss`) — Responsive layout with vendor prefixes for cross-browser compatibility
- **OWL Templates** (`warranty_dashboard.xml`) — Declarative XML markup with data binding and event handlers
- **Asset Bundle Management** — Load order controlled in manifest: SCSS → XML templates → JS execution

---

## Project Architecture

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

## Testing & Quality Assurance

**78 automated tests** provide comprehensive coverage of the QC inspection → warranty pipeline with unit, integration, API, and edge-case validation.

### Test Coverage Overview

| Module             | Test File                           | Test Cases   | Coverage                                  |
| ------------------ | ----------------------------------- | ------------ | ----------------------------------------- |
| **fan_qc_control** | `test_qc_manufacturing.py`          | 4            | Core QC gatekeeper logic                  |
| **fan_qc_control** | `test_qc_manufacturing_extended.py` | 20           | Edge cases, boundary testing (noise 60dB) |
| **fan_warranty**   | `test_fan_warranty.py`              | 21           | Warranty lifecycle, auto-expiry cron      |
| **fan_warranty**   | `test_warranty_api.py`              | 18           | REST API authentication & responses       |
| **fan_warranty**   | `test_stock_lot_warranty.py`        | 15           | Lot-warranty integration, smart buttons   |
| **TOTAL**          | 5 files                             | **78 cases** | ✅ **100% business logic coverage**       |

### Test Categories

**QC Manufacturing Tests (24 cases)**

- Validates MO cannot complete without serial number assignment
- Verifies QC record existence requirement before completion
- Confirms failed QC blocks completion with descriptive error messages
- Validates passing QC allows production fulfillment
- **Boundary Testing:**
  - Noise exactly 60.0 dB → Pass
  - Noise 59.9 dB → Pass
  - Noise 60.1 dB → Fail (threshold exceeded)
- Tests all inspection criteria independently and combined
- Verifies error messages identify specific failure reasons

**Warranty Lifecycle Tests (21 cases)**

- Confirms warranty auto-creation when production completes with passing QC
- Validates warranty creation is skipped if QC fails
- Confirms warranty creation is skipped for non-tracked products
- Ensures warranty creation is idempotent (no duplicates on retry)
- Validates state transitions: Draft → Active → Expired/Voided
- Tests computed fields: days_remaining, is_under_warranty
- Confirms scheduled expiry job updates status based on end_date
- Validates end_date computation accuracy (start_date + duration_months)
- Verifies QC record linkage enables full production traceability

**REST API Tests (18 cases)**

- Validates authentication enforcement: missing/invalid API keys → 401
- Confirms successful authentication with valid credentials
- Tests serial number resolution with existing, missing, and unwarranted items
- Validates response format compliance (JSON structure, ISO-8601 dates)
- Confirms QC inspection details included in API response
- Verifies warranty state and remaining coverage in responses
- Tests error responses with proper HTTP status codes and messages

**Stock.Lot Integration Tests (15 cases)**

- Validates reverse relations enable lot-to-warranty lookups
- Confirms warranty count efficiency using read_group aggregation
- Tests smart button action for immediate warranty access
- Validates domain filtering for lot-specific warranty queries
- Confirms support for multiple warranties per serial number
- Verifies data consistency across lot and warranty models
- Tests warranty deletion maintains referential integrity

### Executing Tests

**Run all tests for both modules:**

```bash
docker-compose exec -u odoo odoo python -m odoo -d test_db \
  --addons-path /mnt/extra-addons \
  -m fan_qc_control,fan_warranty \
  --test-tags=post_install,-at_install \
  --stop-after-init
```

**Run specific test file:**

```bash
# Warranty lifecycle tests only
docker-compose exec -u odoo odoo python -m odoo -d test_db \
  --addons-path /mnt/extra-addons \
  -t fan_warranty.tests.test_fan_warranty.TestFanWarrantyLifecycle \
  --stop-after-init

# QC edge cases
docker-compose exec -u odoo odoo python -m odoo -d test_db \
  --addons-path /mnt/extra-addons \
  -t fan_qc_control.tests.test_qc_manufacturing_extended.TestQcManufacturingEdgeCases \
  --stop-after-init
```

**Run specific test case:**

```bash
# Test noise level exactly at 60dB
docker-compose exec -u odoo odoo python -m odoo -d test_db \
  --addons-path /mnt/extra-addons \
  --test-tags=test_01_noise_exactly_60_passes \
  --stop-after-init
```

### Representative Test Cases

| Scenario             | Test Case                                          | Expected Outcome                      |
| :------------------- | :------------------------------------------------- | :------------------------------------ |
| Missing serial       | `test_02_no_qc_blocks_done`                        | UserError: "No Serial / Lot Number"   |
| No QC record         | `test_03_no_qc_record_blocks_done`                 | UserError: "No QC inspection record"  |
| QC fails             | `test_04_failed_qc_blocks_done`                    | UserError: "Failed QC inspection"     |
| Noise exceeds limit  | `test_03_noise_just_above_60_fails`                | UserError: "Noise Level > 60"         |
| Noise at threshold   | `test_01_noise_exactly_60_passes`                  | MO completion succeeds                |
| Warranty auto-create | `test_warranty_auto_created_on_mo_complete`        | Warranty record created, active state |
| Warranty expiry      | `test_cron_expire_warranties_active_past_end_date` | Warranty state changed to expired     |
| API auth missing     | `test_api_missing_key_returns_401`                 | HTTP 401 Unauthorized                 |
| API auth success     | `test_api_valid_key_permits_access`                | HTTP 200 with warranty details        |
| Lot-warranty link    | `test_lot_warranty_count_single`                   | Warranty count aggregated correctly   |

### Testing Methodologies

**Validation Strategies:**

- Boundary value analysis for noise level thresholds (59.9, 60.0, 60.1 dB)
- State machine verification for warranty lifecycle transitions
- Idempotency checks preventing duplicate record creation
- End-to-end workflow validation from MO creation through warranty activation
- API authentication and authorization enforcement
- Computed field calculation accuracy verification
- Error message clarity and user guidance quality
- Scheduled job execution and state update verification
- Referential integrity across cascaded operations

---

## Installation & Setup

### System Requirements

- **Docker Engine:** 24.x or later
- **Docker Compose:** 2.x or later
- **Operating System:** macOS, Linux, or WSL (Windows Subsystem for Linux)
- **Git:** Version control for repository cloning

### Quick Start

**Step 1: Clone the repository**

```bash
git clone https://github.com/your-username/odoo-docker.git
cd odoo-docker
```

**Step 2: Configure environment**

```bash
cp .env.example .env
# Edit .env with your preferred credentials
```

**Step 3: Start services**

```bash
docker-compose up -d
```

This starts two services:

- **odoo-web** — Odoo 17 application server (port 8069)
- **odoo-db** — PostgreSQL 15 database (port 5432)

**Step 4: Initialize database and install modules**

Option A (Web UI):

```
http://localhost:8069/web/database/manager
```

Option B (CLI):

```bash
docker exec -it odoo-web odoo \
  -d mfg_electronics_prod \
  -i fan_qc_control,fan_warranty \
  --stop-after-init
```

**Step 5: Verify installation**

```bash
docker-compose ps
```

### Access the System

| Component   | Details                  |
| :---------- | :----------------------- |
| Web UI      | http://localhost:8069    |
| Database    | mfg_electronics_prod     |
| Credentials | From Odoo initialization |

---

## Technology & Core Concepts

### Framework-Level Implementations

**Model Architecture**

- Model inheritance extending `mrp.production` and `stock.lot` without modifying core modules
- Computed fields with database storage for end_date and aggregated QC status
- Complex relationship management: one2many, many2one, and many2many relations

**Business Logic & Constraints**

- ORM method overrides (`button_mark_done`) implementing hard-constraint gatekeeper logic
- Decorator-based field dependencies (`@api.depends`) for reactive updates
- Change detection and triggering (`@api.constrains`) for data integrity enforcement

**Frontend & UX**

- OWL (Odoo Web Library) ES6 components for modern, reactive dashboard
- Asset bundle management coordinating SCSS, XML templates, and JavaScript module loading
- Context injection in smart buttons enabling state pre-population

**Data Integrity & Security**

- Role-based access control via `ir.model.access.csv`
- Record-level security rules enforcing data isolation
- Computed fields bypassing OWL domain evaluation limitations with server-side filtering

**Automation & Scheduling**

- Scheduled actions (`ir.cron`) for periodic warranty expiry status updates
- Automatic state transitions triggered by database events
- Error event handling with user-friendly validation messages

**Testing & Quality**

- Unit test isolation using Odoo's `TransactionCase` framework
- Comprehensive edge-case coverage with boundary value testing
- API security validation with authentication enforcement

---

## Author & Contact

**Ikhwan Jaizy**  
Odoo 17 Specialist | Manufacturing ERP | Python Backend Development

For inquiries, contributions, or technical feedback:

- **Email:** jaizyikhwan@gmail.com
- **LinkedIn:** https://www.linkedin.com/in/jaizyikhwan/

---

## Roadmap & Future Enhancements

### Current Implementation

✓ Quality control gatekeeper with hard-constraint enforcement  
✓ End-to-end serial number tracking (production → warranty)  
✓ Multi-criteria inspection validation with thresholds  
✓ Automated warranty lifecycle state management  
✓ Real-time warranty dashboard and REST API

### Planned Enhancements

- **Reporting & Analytics** — QC failure trends, predictive maintenance analysis
- **Mobile Integration** — Handheld device compatibility for factory floor inspection
- **Advanced Workflows** — Quarantine and scrap management for failed units
- **Export Capabilities** — PDF batch reports for QC inspection records
- **Internationalization** — Multi-language support for global operations
- **Barcode Automation** — Scanner integration for serial number capture

---
