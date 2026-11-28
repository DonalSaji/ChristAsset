import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import date, datetime, timedelta
from pathlib import Path
import json
import re

try:
    import gspread
    from google.oauth2.service_account import Credentials
except ImportError:
    gspread = None
    Credentials = None

st.set_page_config(page_title="ChristAsset | Campus Resource Management", page_icon="🏫", layout="wide")

# ----------------------------- Configuration -----------------------------
SHEETS = {
    "Equipment Inventory": [
        "Asset_ID", "Asset_Name", "Category", "Brand", "Model", "Serial_Number",
        "Department", "Location", "Purchase_Date", "Purchase_Cost", "Warranty_Expiry",
        "Condition", "Status", "Assigned_To", "Last_Updated"
    ],
    "Maintenance Records": [
        "Maintenance_ID", "Asset_ID", "Maintenance_Type", "Issue_Description",
        "Reported_Date", "Maintenance_Date", "Technician", "Maintenance_Cost",
        "Maintenance_Status", "Next_Service_Date", "Remarks"
    ],
    "Asset Allocation": [
        "Allocation_ID", "Asset_ID", "Department", "Assigned_To", "Allocation_Location",
        "Allocation_Date", "Expected_Return_Date", "Actual_Return_Date",
        "Allocation_Status", "Remarks"
    ],
    "Department Details": [
        "Department_ID", "Department_Name", "Block", "Floor", "Department_Contact", "Contact_Email"
    ],
    "Categories": [
        "Category_ID", "Category_Name", "Description", "Default_Maintenance_Period"
    ],
}

DEMO = {
    "Equipment Inventory": [
        ["CA-001","Desktop Computer","Computers","Dell","OptiPlex 7010","D-1001","Computer Science","Central Block / Lab 1","2024-06-10","52000","2027-06-10","Good","Allocated","Lab 1","2026-11-16"],
        ["CA-002","Laptop","Laptops","HP","ProBook 440","H-2002","Management","Central Block / Room 204","2025-01-15","68000","2028-01-15","Good","Available","","2026-11-16"],
        ["CA-003","Laser Printer","Printers","HP","LaserJet Pro","P-3003","Commerce","Block B / Office 2","2023-03-20","18000","2026-03-20","Fair","Under Maintenance","","2026-11-16"],
        ["CA-004","Projector","Projectors","Epson","EB-X06","E-4004","Computer Science","Central Block / Seminar Hall","2024-08-02","42000","2027-08-02","Good","Allocated","Seminar Hall","2026-11-16"],
        ["CA-005","Network Switch","Networking","Cisco","CBS250","C-5005","Computer Science","R&D Block / Server Room","2022-09-12","35000","2025-09-12","Damaged","Under Maintenance","","2026-11-16"],
        ["CA-006","Laptop","Laptops","Lenovo","ThinkPad E14","L-6006","Commerce","Block B / Room 110","2026-02-05","61000","2029-02-05","New","Available","","2026-11-16"],
        ["CA-007","Desktop Computer","Computers","Dell","OptiPlex 7090","D-7007","Management","Central Block / Lab 2","2023-07-11","49000","2026-07-11","Fair","Allocated","Lab 2","2026-11-16"],
    ],
    "Maintenance Records": [
        ["MR-001","CA-003","Repair","Paper feed issue","2026-11-10","2026-11-12","Campus Technician","1800","In Progress","2026-12-12","Awaiting replacement roller"],
        ["MR-002","CA-005","Inspection","Network port failure","2026-11-08","","Network Team","0","Pending","2026-11-25","Inspection required"],
        ["MR-003","CA-001","Servicing","Routine cleaning","2026-08-01","2026-08-02","Campus Technician","750","Completed","2027-02-02","Completed"],
        ["MR-004","CA-004","Inspection","Periodic inspection","2026-09-10","2026-09-10","AV Team","500","Completed","2027-03-10","Working normally"],
    ],
    "Asset Allocation": [
        ["AL-001","CA-001","Computer Science","Lab 1","Central Block / Lab 1","2025-06-01","","","Active","Lab workstation"],
        ["AL-002","CA-004","Computer Science","AV Team","Central Block / Seminar Hall","2025-08-01","","","Active","Shared equipment"],
        ["AL-003","CA-007","Management","Lab 2","Central Block / Lab 2","2024-07-01","2026-10-30","2026-10-28","Returned","Returned after semester"],
    ],
    "Department Details": [
        ["DPT-01","Computer Science","Central Block","2","Department Office","cucs@example.edu"],
        ["DPT-02","Management","Central Block","1","Department Office","management@example.edu"],
        ["DPT-03","Commerce","Block B","1","Department Office","commerce@example.edu"],
    ],
    "Categories": [
        ["CAT-01","Computers","Desktop computers and workstations","180"],
        ["CAT-02","Laptops","Portable computers","180"],
        ["CAT-03","Printers","Printing and scanning equipment","90"],
        ["CAT-04","Projectors","Presentation and display equipment","180"],
        ["CAT-05","Networking","Routers, switches and network devices","180"],
        ["CAT-06","Others","Other campus equipment","180"],
    ],
}

def make_df(rows, columns):
    return pd.DataFrame(rows, columns=columns)

def demo_data():
    return {name: make_df(rows, SHEETS[name]) for name, rows in DEMO.items()}

def get_gsheet_client():
    if gspread is None:
        raise RuntimeError("Install gspread and google-auth. Run: pip install -r requirements.txt")
    if "gcp_service_account" not in st.secrets or "spreadsheet_id" not in st.secrets:
        raise RuntimeError("Google Sheets credentials are not configured.")
    info = dict(st.secrets["gcp_service_account"])
    scopes = ["https://www.googleapis.com/auth/spreadsheets", "https://www.googleapis.com/auth/drive"]
    creds = Credentials.from_service_account_info(info, scopes=scopes)
    return gspread.authorize(creds)

def load_google_sheets():
    client = get_gsheet_client()
    spreadsheet = client.open_by_key(st.secrets["spreadsheet_id"])
    data = {}
    for name, columns in SHEETS.items():
        try:
            ws = spreadsheet.worksheet(name)
        except gspread.WorksheetNotFound:
            ws = spreadsheet.add_worksheet(title=name, rows=1000, cols=max(20, len(columns)))
            ws.append_row(columns)
        values = ws.get_all_records()
        data[name] = pd.DataFrame(values, columns=columns) if values else pd.DataFrame(columns=columns)
    return data

def save_google_sheet(sheet_name, df):
    client = get_gsheet_client()
    spreadsheet = client.open_by_key(st.secrets["spreadsheet_id"])
    try:
        ws = spreadsheet.worksheet(sheet_name)
    except gspread.WorksheetNotFound:
        ws = spreadsheet.add_worksheet(title=sheet_name, rows=1000, cols=max(20, len(SHEETS[sheet_name])))
    values = [SHEETS[sheet_name]] + df.fillna("").astype(str).values.tolist()
    ws.clear()
    ws.update(values, value_input_option="USER_ENTERED")

def load_data(force=False):
    if "data" in st.session_state and not force:
        return st.session_state.data
    if st.session_state.get("data_mode", "Demo mode") == "Google Sheets":
        data = load_google_sheets()
    else:
        data = demo_data()
    st.session_state.data = data
    return data

def persist(sheet_name, df):
    st.session_state.data[sheet_name] = df.reset_index(drop=True)
    if st.session_state.get("data_mode") == "Google Sheets":
        save_google_sheet(sheet_name, st.session_state.data[sheet_name])
    st.cache_data.clear()

def clean_num(value):
    try:
        return float(str(value).replace(",", "").replace("₹", "").strip() or 0)
    except Exception:
        return 0.0

def as_date(value):
    try:
        return pd.to_datetime(value, errors="coerce")
    except Exception:
        return pd.NaT

def status_badge(status):
    colors = {"Available":"🟢","Allocated":"🔵","Under Maintenance":"🟠","Retired":"⚫","Damaged":"🔴"}
    return f"{colors.get(str(status), '⚪')} {status}"

# ----------------------------- Sidebar -----------------------------
with st.sidebar:
    st.title("🏫 ChristAsset")
    st.caption("Campus Equipment & Resource Management")
    mode = st.radio("Data source", ["Demo mode", "Google Sheets"], index=0,
                    help="Demo mode uses sample data. Google Sheets requires setup in the README.")
    if mode != st.session_state.get("data_mode"):
        st.session_state.data_mode = mode
        st.session_state.pop("data", None)
    st.session_state.data_mode = mode
    page = st.radio("Navigation", [
        "Overview", "Equipment Inventory", "Maintenance", "Asset Allocation",
        "Reports & Analytics", "Departments & Categories"
    ])
    if st.button("↻ Refresh data", use_container_width=True):
        st.session_state.pop("data", None)
        st.rerun()
    st.divider()
    st.caption("Intermediate Python + Streamlit assignment")
    st.caption("Google Sheets is the persistent data store when configured.")

try:
    data = load_data()
except Exception as e:
    st.error(f"Could not connect to Google Sheets: {e}")
    st.info("Switch to Demo mode, or complete the Google Sheets setup in README.md.")
    st.stop()

assets = data["Equipment Inventory"].copy()
maintenance = data["Maintenance Records"].copy()
allocations = data["Asset Allocation"].copy()
departments = data["Department Details"].copy()
categories = data["Categories"].copy()

st.title(page)
st.caption("Manage campus equipment, allocation, servicing and resource utilization.")

# ----------------------------- Helpers -----------------------------
def sidebar_filters(df, prefix, fields):
    filtered = df.copy()
    with st.sidebar:
        st.subheader(f"{prefix} filters")
        for field, label in fields:
            if field not in filtered.columns:
                continue
            vals = sorted([str(x) for x in filtered[field].dropna().unique() if str(x).strip()])
            selected = st.multiselect(label, vals, key=f"{prefix}_{field}")
            if selected:
                filtered = filtered[filtered[field].astype(str).isin(selected)]
    return filtered

def show_table(df, height=350):
    st.dataframe(df, use_container_width=True, hide_index=True, height=height)

def add_record_form(sheet_name, fields, key_prefix, defaults=None):
    defaults = defaults or {}
    with st.expander("＋ Add new record", expanded=False):
        with st.form(f"{key_prefix}_add_form", clear_on_submit=True):
            vals = {}
            cols = st.columns(2)
            for i, (field, label, kind, options) in enumerate(fields):
                with cols[i % 2]:
                    if kind == "select":
                        vals[field] = st.selectbox(label, options, key=f"{key_prefix}_{field}_new")
                    elif kind == "date":
                        vals[field] = st.date_input(label, value=defaults.get(field, date.today()), key=f"{key_prefix}_{field}_new")
                    elif kind == "number":
                        vals[field] = st.number_input(label, min_value=0.0, value=float(defaults.get(field, 0)), key=f"{key_prefix}_{field}_new")
                    else:
                        vals[field] = st.text_input(label, value=str(defaults.get(field, "")), key=f"{key_prefix}_{field}_new")
            submitted = st.form_submit_button("Save record", type="primary")
            if submitted:
                row = {c: "" for c in SHEETS[sheet_name]}
                row.update({k: str(v) for k, v in vals.items()})
                df = st.session_state.data[sheet_name].copy()
                id_field = SHEETS[sheet_name][0]
                if not row.get(id_field):
                    prefix = {"Equipment Inventory":"CA","Maintenance Records":"MR","Asset Allocation":"AL","Department Details":"DPT","Categories":"CAT"}[sheet_name]
                    row[id_field] = f"{prefix}-{len(df)+1:03d}"
                if id_field in df.columns and row[id_field] in df[id_field].astype(str).values:
                    st.error(f"{id_field} already exists.")
                else:
                    new_df = pd.concat([df, pd.DataFrame([row])], ignore_index=True)
                    persist(sheet_name, new_df)
                    st.success("Record saved.")
                    st.rerun()

# ----------------------------- Pages -----------------------------
if page == "Overview":
    total = len(assets)
    available = int((assets.get("Status", pd.Series(dtype=str)) == "Available").sum())
    allocated = int((assets.get("Status", pd.Series(dtype=str)) == "Allocated").sum())
    repair = int((assets.get("Status", pd.Series(dtype=str)) == "Under Maintenance").sum())
    c1,c2,c3,c4 = st.columns(4)
    c1.metric("Total assets", total)
    c2.metric("Available", available)
    c3.metric("Allocated", allocated)
    c4.metric("Under maintenance", repair)
    st.divider()
    left, right = st.columns(2)
    with left:
        st.subheader("Equipment status")
        if total:
            counts = assets["Status"].fillna("Unknown").value_counts().rename_axis("Status").reset_index(name="Assets")
            st.plotly_chart(px.pie(counts, names="Status", values="Assets", hole=.48), use_container_width=True)
        else: st.info("No equipment records yet.")
    with right:
        st.subheader("Assets by category")
        if total:
            counts = assets["Category"].fillna("Unspecified").value_counts().rename_axis("Category").reset_index(name="Assets")
            st.plotly_chart(px.bar(counts, x="Category", y="Assets", color="Category"), use_container_width=True)
        else: st.info("No equipment records yet.")
    left, right = st.columns(2)
    with left:
        st.subheader("Department-wise equipment")
        if total:
            counts = assets["Department"].fillna("Unassigned").value_counts().rename_axis("Department").reset_index(name="Assets")
            st.plotly_chart(px.bar(counts, x="Assets", y="Department", orientation="h"), use_container_width=True)
    with right:
        st.subheader("Monthly maintenance expenditure")
        if len(maintenance):
            m = maintenance.copy()
            m["Cost"] = m["Maintenance_Cost"].apply(clean_num)
            m["Month"] = pd.to_datetime(m["Maintenance_Date"], errors="coerce").dt.to_period("M").astype(str)
            m = m[m["Month"] != "NaT"].groupby("Month", as_index=False)["Cost"].sum().sort_values("Month")
            if len(m):
                st.plotly_chart(px.line(m, x="Month", y="Cost", markers=True), use_container_width=True)
            else: st.info("Add maintenance dates to display expenditure trends.")
        else: st.info("No maintenance records yet.")
    st.subheader("Recent equipment records")
    show_table(assets.tail(8))

elif page == "Equipment Inventory":
    st.subheader("Equipment register")
    search = st.text_input("Search by asset ID, name, serial number, brand or model")
    filtered = assets.copy()
    if search:
        mask = filtered.astype(str).apply(lambda col: col.str.contains(search, case=False, na=False)).any(axis=1)
        filtered = filtered[mask]
    filtered = sidebar_filters(filtered, "Inventory", [
        ("Category","Category"),("Department","Department"),("Location","Location"),
        ("Status","Status"),("Condition","Condition"),("Brand","Brand")
    ])
    show_table(filtered)
    st.caption(f"Showing {len(filtered)} of {len(assets)} assets")
    st.download_button("Download filtered inventory CSV", filtered.to_csv(index=False).encode("utf-8"), "christasset_inventory.csv", "text/csv")
    add_record_form("Equipment Inventory", [
        ("Asset_ID","Asset ID (leave blank for auto ID)","text",None),
        ("Asset_Name","Equipment name","text",None),
        ("Category","Category","select",["Computers","Laptops","Printers","Projectors","Networking","Furniture","Others"]),
        ("Brand","Brand","text",None),("Model","Model","text",None),
        ("Serial_Number","Serial number","text",None),
        ("Department","Department","text",None),("Location","Location","text",None),
        ("Purchase_Date","Purchase date","date",None),("Purchase_Cost","Purchase cost (₹)","number",None),
        ("Warranty_Expiry","Warranty expiry","date",None),
        ("Condition","Condition","select",["New","Good","Fair","Damaged"]),
        ("Status","Status","select",["Available","Allocated","Under Maintenance","Retired"]),
        ("Assigned_To","Assigned to","text",None),("Last_Updated","Last updated","date",None)
    ], "asset")
    with st.expander("✏️ Update or delete an equipment record"):
        if len(assets):
            chosen = st.selectbox("Select Asset ID", assets["Asset_ID"].astype(str).tolist())
            row_idx = assets.index[assets["Asset_ID"].astype(str) == chosen][0]
            current = assets.loc[row_idx]
            with st.form("asset_edit_form"):
                edit_cols = st.columns(2)
                edited = {}
                for i, field in enumerate(SHEETS["Equipment Inventory"]):
                    with edit_cols[i % 2]:
                        edited[field] = st.text_input(field, value=str(current.get(field, "")))
                a,b = st.columns(2)
                update = a.form_submit_button("Update asset", type="primary")
                delete = b.form_submit_button("Delete asset")
                if update:
                    new_df = assets.copy()
                    for field, value in edited.items(): new_df.at[row_idx, field] = value
                    persist("Equipment Inventory", new_df)
                    st.success("Equipment updated."); st.rerun()
                if delete:
                    persist("Equipment Inventory", assets.drop(index=row_idx))
                    st.success("Equipment deleted."); st.rerun()
        else: st.info("No assets available to edit.")

elif page == "Maintenance":
    st.subheader("Maintenance register")
    filtered = sidebar_filters(maintenance, "Maintenance", [
        ("Maintenance_Type","Maintenance type"),("Maintenance_Status","Maintenance status"),
        ("Technician","Technician"),("Asset_ID","Asset ID")
    ])
    show_table(filtered)
    if len(filtered):
        left,right = st.columns(2)
        with left:
            st.subheader("Requests by status")
            c = filtered["Maintenance_Status"].fillna("Unknown").value_counts().rename_axis("Status").reset_index(name="Records")
            st.plotly_chart(px.pie(c, names="Status", values="Records", hole=.4), use_container_width=True)
        with right:
            st.subheader("Maintenance cost by type")
            tmp = filtered.copy(); tmp["Cost"] = tmp["Maintenance_Cost"].apply(clean_num)
            c = tmp.groupby("Maintenance_Type", as_index=False)["Cost"].sum()
            st.plotly_chart(px.bar(c, x="Maintenance_Type", y="Cost"), use_container_width=True)
    add_record_form("Maintenance Records", [
        ("Maintenance_ID","Maintenance ID (leave blank for auto ID)","text",None),
        ("Asset_ID","Asset ID","text",None),
        ("Maintenance_Type","Maintenance type","select",["Repair","Inspection","Servicing"]),
        ("Issue_Description","Issue description","text",None),
        ("Reported_Date","Reported date","date",None),
        ("Maintenance_Date","Maintenance date","date",None),
        ("Technician","Technician","text",None),
        ("Maintenance_Cost","Maintenance cost (₹)","number",None),
        ("Maintenance_Status","Maintenance status","select",["Pending","In Progress","Completed"]),
        ("Next_Service_Date","Next service date","date",None),
        ("Remarks","Remarks","text",None)
    ], "maintenance")

elif page == "Asset Allocation":
    st.subheader("Asset allocation register")
    filtered = sidebar_filters(allocations, "Allocation", [
        ("Department","Department"),("Allocation_Status","Allocation status"),
        ("Assigned_To","Assigned to"),("Allocation_Location","Location"),("Asset_ID","Asset ID")
    ])
    show_table(filtered)
    if len(filtered):
        left,right = st.columns(2)
        with left:
            st.subheader("Allocation status")
            c = filtered["Allocation_Status"].fillna("Unknown").value_counts().rename_axis("Status").reset_index(name="Records")
            st.plotly_chart(px.pie(c, names="Status", values="Records", hole=.4), use_container_width=True)
        with right:
            st.subheader("Assets allocated by department")
            c = filtered[filtered["Allocation_Status"]=="Active"]["Department"].value_counts().rename_axis("Department").reset_index(name="Assets")
            st.plotly_chart(px.bar(c, x="Department", y="Assets"), use_container_width=True)
    add_record_form("Asset Allocation", [
        ("Allocation_ID","Allocation ID (leave blank for auto ID)","text",None),
        ("Asset_ID","Asset ID","text",None),("Department","Department","text",None),
        ("Assigned_To","Assigned to","text",None),("Allocation_Location","Allocation location","text",None),
        ("Allocation_Date","Allocation date","date",None),("Expected_Return_Date","Expected return date","date",None),
        ("Actual_Return_Date","Actual return date","date",None),
        ("Allocation_Status","Allocation status","select",["Active","Returned","Transferred"]),
        ("Remarks","Remarks","text",None)
    ], "allocation")

elif page == "Reports & Analytics":
    st.subheader("Explore equipment data")
    left,right = st.columns(2)
    with left:
        metric = st.selectbox("Choose comparison", ["Asset count","Purchase expenditure"])
    with right:
        group = st.selectbox("Group results by", ["Department","Category","Brand","Condition","Status","Location"])
    if len(assets):
        work = assets.copy()
        if metric == "Asset count":
            result = work.groupby(group, dropna=False).size().reset_index(name="Value")
            ytitle = "Number of assets"
        else:
            work["Purchase_Cost"] = work["Purchase_Cost"].apply(clean_num)
            result = work.groupby(group, dropna=False)["Purchase_Cost"].sum().reset_index(name="Value")
            ytitle = "Purchase expenditure (₹)"
        result[group] = result[group].fillna("Unspecified")
        st.plotly_chart(px.bar(result.sort_values("Value", ascending=False), x=group, y="Value", color=group, title=f"{metric} by {group}"), use_container_width=True)
        st.subheader("Equipment age distribution")
        dates = pd.to_datetime(assets["Purchase_Date"], errors="coerce")
        ages = ((pd.Timestamp.today() - dates).dt.days / 365.25).dropna()
        if len(ages):
            age_df = pd.DataFrame({"Age (years)":ages})
            st.plotly_chart(px.histogram(age_df, x="Age (years)", nbins=10), use_container_width=True)
        st.subheader("Warranty status")
        expiry = pd.to_datetime(assets["Warranty_Expiry"], errors="coerce")
        today = pd.Timestamp.today().normalize()
        warranty = pd.Series("Active", index=assets.index)
        warranty.loc[expiry < today] = "Expired"
        warranty.loc[(expiry >= today) & (expiry <= today + pd.Timedelta(days=30))] = "Expiring in 30 days"
        warranty_df = warranty.value_counts().rename_axis("Warranty").reset_index(name="Assets")
        st.plotly_chart(px.pie(warranty_df, names="Warranty", values="Assets", hole=.4), use_container_width=True)
        st.download_button("Download asset analytics CSV", result.to_csv(index=False).encode("utf-8"), "christasset_analytics.csv", "text/csv")
    else:
        st.info("Add equipment records to generate analytics.")

elif page == "Departments & Categories":
    tab1, tab2 = st.tabs(["Departments", "Categories"])
    with tab1:
        st.subheader("Department directory")
        show_table(departments)
        add_record_form("Department Details", [
            ("Department_ID","Department ID (leave blank for auto ID)","text",None),
            ("Department_Name","Department name","text",None),("Block","Campus block","text",None),
            ("Floor","Floor","text",None),("Department_Contact","Contact person","text",None),
            ("Contact_Email","Contact email","text",None)
        ], "department")
    with tab2:
        st.subheader("Equipment categories")
        show_table(categories)
        add_record_form("Categories", [
            ("Category_ID","Category ID (leave blank for auto ID)","text",None),
            ("Category_Name","Category name","text",None),("Description","Description","text",None),
            ("Default_Maintenance_Period","Default maintenance period (days)","number",None)
        ], "category")

st.divider()
st.caption("ChristAsset • Academic prototype • Use authorized and verified campus asset data only.")
