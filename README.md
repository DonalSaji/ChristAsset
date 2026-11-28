# ChristAsset – Smart Campus Equipment & Resource Management Dashboard

A Python + Streamlit application for managing campus equipment, allocations, maintenance records and resource analytics. Google Sheets is used as the persistent data store. A demo mode with sample records is included so the application can be explored before Google Sheets is configured.

## Features

- Overview dashboard with KPI cards and interactive Plotly charts
- Equipment inventory: add, edit, delete, search, filter and CSV export
- Maintenance register with status and cost visualizations
- Asset allocation register with department and status visualizations
- Reports: category/department/brand comparisons, equipment age histogram and warranty analysis
- Department and equipment category management
- Google Sheets integration using a service account
- Demo mode for local testing

## 1. Run locally

Python 3.10 or newer is recommended.

```bash
python -m venv .venv
source .venv/bin/activate       # macOS/Linux
# .venv\Scripts\activate        # Windows

pip install -r requirements.txt
streamlit run app.py
```

Choose **Demo mode** in the sidebar to test the app with sample data.

## 2. Set up Google Sheets

1. Create a Google Cloud project.
2. Enable **Google Sheets API** and **Google Drive API**.
3. Create a service account and generate a JSON key.
4. Create a Google spreadsheet.
5. Copy the spreadsheet ID from its URL:
   `https://docs.google.com/spreadsheets/d/SPREADSHEET_ID/edit`
6. Share the spreadsheet with the service account's `client_email` and give it **Editor** access.
7. In the project, copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml`.
8. Add the spreadsheet ID and service-account JSON fields to `secrets.toml`.
9. Run the app and select **Google Sheets** in the sidebar.

The application creates the five required worksheet tabs and writes the column headers if they do not already exist:
- Equipment Inventory
- Maintenance Records
- Asset Allocation
- Department Details
- Categories

**Important:** Never commit `secrets.toml`, a service-account JSON key, or private keys to GitHub. Add `.streamlit/secrets.toml` to `.gitignore`. For Streamlit Community Cloud, add the same secrets in the app's Settings → Secrets area.

## 3. Data fields

### Equipment Inventory
`Asset_ID, Asset_Name, Category, Brand, Model, Serial_Number, Department, Location, Purchase_Date, Purchase_Cost, Warranty_Expiry, Condition, Status, Assigned_To, Last_Updated`

### Maintenance Records
`Maintenance_ID, Asset_ID, Maintenance_Type, Issue_Description, Reported_Date, Maintenance_Date, Technician, Maintenance_Cost, Maintenance_Status, Next_Service_Date, Remarks`

### Asset Allocation
`Allocation_ID, Asset_ID, Department, Assigned_To, Allocation_Location, Allocation_Date, Expected_Return_Date, Actual_Return_Date, Allocation_Status, Remarks`

### Department Details
`Department_ID, Department_Name, Block, Floor, Department_Contact, Contact_Email`

### Categories
`Category_ID, Category_Name, Description, Default_Maintenance_Period`

## 4. Notes and limitations

- Demo mode is in-memory. Changes are reset when the app session is restarted.
- Google Sheets is a lightweight store for an academic prototype, not a transactional database. Avoid simultaneous bulk edits by multiple users.
- The current starter app writes a whole worksheet when a record is changed. For larger datasets or multi-user use, switch to row-level updates and add stronger validation.
- Before using real campus data, obtain permission and avoid storing personal or sensitive information unnecessarily.
- The included records and dashboard figures are illustrative sample data, not official CHRIST University information.
