# ChristAsset – Smart Campus Equipment & Resource Management Dashboard

A Python + Streamlit smart dashboard application designed to manage, monitor, and analyze equipment and resources across **CHRIST University**. **Google Sheets** is integrated as the real-time cloud persistent datastore (replacing SQLite3) via `gspread` and a Google Cloud service account, with an offline **Demo mode** available for local exploration.

## Features

- **Real-time Google Sheets Persistence**: Reads and writes across 5 structured worksheet tabs (`Equipment Inventory`, `Maintenance Records`, `Asset Allocation`, `Department Details`, `Categories`) with auto-header initialization and one-click sample seeding.
- **Overview & Smart Alerts**: KPI cards, **Maintenance Reminders** (overdue & upcoming service within 30 days), **Damaged / Unavailable Equipment Monitor**, **Warranty Alerts**, and **Overdue Return Alerts**.
- **Equipment Inventory**: Full CRUD (add, edit, delete), search across all fields, multi-select sidebar filters, dynamic Department/Category dropdowns, and CSV export.
- **Maintenance & Reminders**: Track repairs, inspections, and servicing; log/update records with automatic `Equipment Inventory` status synchronization.
- **Asset Allocation**: Assign equipment to departments, labs, or faculty; track expected/actual return dates and auto-sync asset availability on return.
- **Reports & Analytics**: Interactive **Plotly** comparisons, equipment age histogram, warranty coverage donut, and a **Matplotlib** executive summary (Department Status stacked bar + Capital vs. Maintenance Spend).
- **Departments & Categories**: Full CRUD management for campus blocks, department contacts, and equipment categories.

## Tech Stack

- **Frontend / App Framework**: Streamlit
- **Data Processing**: Pandas, Datetime
- **Visualizations**: Plotly, Matplotlib
- **Cloud Database**: Google Sheets (`gspread`, `google-auth`)

## 1. Run Locally

Python 3.10 or newer is recommended.

```bash
python -m venv .venv
source .venv/bin/activate       # macOS/Linux
# .venv\Scripts\activate        # Windows

pip install -r requirements.txt
streamlit run app.py
```

When `.streamlit/secrets.toml` is configured, the app automatically connects to **Google Sheets** by default. You can also toggle **Demo mode** in the sidebar at any time.

## 2. Google Sheets Setup

1. Create a Google Cloud project and enable **Google Sheets API** and **Google Drive API**.
2. Create a Service Account and generate a JSON key.
3. Create a Google Spreadsheet and copy its ID from the URL:
   `https://docs.google.com/spreadsheets/d/SPREADSHEET_ID/edit`
4. Share the spreadsheet with the service account's `client_email` as **Editor**.
5. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and fill in `spreadsheet_id` and `[gcp_service_account]`.
6. Verify connectivity anytime with:
   ```bash
   python test_connection.py
   ```

**Security Note:** Never commit `.streamlit/secrets.toml` or service-account JSON keys to GitHub (`.gitignore` already excludes `.streamlit/secrets.toml`). For **Streamlit Community Cloud** deployment, paste the contents of `.streamlit/secrets.toml` into **App Settings → Secrets**.

## 3. Worksheet Schema

- **Equipment Inventory**: `Asset_ID, Asset_Name, Category, Brand, Model, Serial_Number, Department, Location, Purchase_Date, Purchase_Cost, Warranty_Expiry, Condition, Status, Assigned_To, Last_Updated`
- **Maintenance Records**: `Maintenance_ID, Asset_ID, Maintenance_Type, Issue_Description, Reported_Date, Maintenance_Date, Technician, Maintenance_Cost, Maintenance_Status, Next_Service_Date, Remarks`
- **Asset Allocation**: `Allocation_ID, Asset_ID, Department, Assigned_To, Allocation_Location, Allocation_Date, Expected_Return_Date, Actual_Return_Date, Allocation_Status, Remarks`
- **Department Details**: `Department_ID, Department_Name, Block, Floor, Department_Contact, Contact_Email`
- **Categories**: `Category_ID, Category_Name, Description, Default_Maintenance_Period`
