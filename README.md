# PharmaFlow Edge

**Next-Generation Pharmaceutical Inventory & Wholesale Operations System** with an offline-first architecture and a **self-healing SQLite database engine**.

Built with **Python 3**, **Tkinter/ttk**, **Pillow (PIL)**, and **SQLite3** as an MCA (Semester-III) Summer Industrial Training project.

---

## Key Features

- **100% Offline Operation:** Runs locally using SQLite (`pharmaflow.db`) with zero internet dependency or subscription fees.
- **Self-Healing Database Engine:** Automatically checks database integrity (`PRAGMA integrity_check`), inspects tables and columns (`sqlite_master` / `PRAGMA table_info`), repairs missing schema elements on launch, and restores default configuration/user rows.
- **Live Stock Reconciliation:** Purchase orders automatically increment stock (`+Qty`) and sales bills automatically deduct stock (`-Qty`), keeping KPIs, charts, and alerts in sync.
- **Low-Stock & Expiry Alerts:** Flags items at or below the configurable threshold (default `<= 5` units) so stockouts are caught early.
- **Security & Backups:** Password hashing with **SHA-256** and one-click local `.db` backup snapshots.

---

## Integrated Modules (11)

1. **Dashboard** – Live KPIs, Sales vs. Purchases trend chart, Stock Distribution ring, and recent transactions
2. **Products** – SKU catalogue, pricing, batch/expiry tracking, and stock status
3. **Categories** – Dosage-form grouping (Tablets, Capsules, Syrups, Injectables, etc.)
4. **Customers** – Buyer directory, contact details, and purchase history
5. **Suppliers** – Vendor directory, GSTIN details, and filters
6. **Purchases** – Purchase orders (`+Stock`) and supplier invoice history
7. **Sales** – Billing/invoice generation (`-Stock`) and recent sales log
8. **Stock** – Live inventory audit, search/status filtering, and stock movement alerts
9. **Reports** – Sales, Purchase, Profit & Loss, Stock, Low Stock, Expiry, and Party ledgers
10. **Settings** – Profile/avatar, SHA-256 password update, stock alert thresholds, pharmacy details, and backups
11. **AI Assistant** – Built-in PharmaBot for quick inventory Q&A and alerts

---

## Tech Stack

- **Language:** Python 3
- **Frontend / UI:** Tkinter / ttk, Pillow (PIL)
- **Database:** SQLite3 (`pharmaflow.db`)
- **Security:** SHA-256 password hashing

---

## Getting Started

### Prerequisites
- Python 3.8 or higher

### Installation & Run
1. **Clone the repository:**
   ```bash
   git clone [https://github.com/dishikasahu20-tech/PharmaFlow-Edge.git](https://github.com/dishikasahu20-tech/PharmaFlow-Edge.git)
   cd PharmaFlow-Edge
