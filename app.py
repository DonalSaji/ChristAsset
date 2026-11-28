"""ChristAsset – Smart Campus Equipment & Resource Management Dashboard."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Dict, List, Optional

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import plotly.express as px
import streamlit as st

from sheets_service import (
    SHEETS,
    demo_data,
    has_gsheet_secrets,
    load_google_sheets,
    next_id,
    save_google_sheet,
    seed_google_sheets,
)

st.set_page_config(
    page_title="ChristAsset | Campus Equipment & Resource Management",
    page_icon="🏫",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ----------------------------- Custom Styling -----------------------------
st.markdown(
    """
    <style>
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2rem;
    }
    .hero-banner {
        background: linear-gradient(120deg, #0f2a4a 0%, #1d4ed8 65%, #2563eb 100%);
        color: #ffffff;
        padding: 1.15rem 1.4rem;
        border-radius: 12px;
        margin-bottom: 1.1rem;
        box-shadow: 0 4px 14px rgba(15, 42, 74, 0.14);
    }
    .hero-banner h1 {
        margin: 0;
        font-size: 1.55rem;
        font-weight: 700;
        letter-spacing: -0.01em;
    }
    .hero-banner p {
        margin: 0.3rem 0 0 0;
        font-size: 0.92rem;
        color: #e2e8f0;
    }
    .status-pill-ok {
        background: #ecfdf5;
        border: 1px solid #10b981;
        color: #065f46;
        padding: 0.5rem 0.75rem;
        border-radius: 8px;
        font-size: 0.85rem;
        margin-bottom: 0.5rem;
    }
    .status-pill-demo {
        background: #fffbeb;
        border: 1px solid #f59e0b;
        color: #92400e;
        padding: 0.5rem 0.75rem;
        border-radius: 8px;
        font-size: 0.85rem;
        margin-bottom: 0.5rem;
    }
    div[data-testid="stMetric"] {
        background-color: #f8fafc;
        border: 1px solid #e2e8f0;
        padding: 0.85rem 1rem;
        border-radius: 10px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# ----------------------------- Utility Helpers -----------------------------
def clean_num(value: object) -> float:
    """Parse currency or numeric string safely into float."""
    try:
        cleaned = str(value).replace(",", "").replace("₹", "").strip()
        return float(cleaned) if cleaned else 0.0
    except Exception:
        return 0.0


def format_inr(value: float) -> str:
    """Format a numeric amount in compact INR notation."""
    return f"₹{value:,.0f}"


def parse_date_safe(value: object, fallback: Optional[date] = None) -> date:
    """Parse a date string safely into a Python date object."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    parsed = pd.to_datetime(value, errors="coerce")
    if pd.notna(parsed):
        return parsed.date()
    return fallback if fallback is not None else date.today()


def status_label(status: str) -> str:
    """Attach a visual status indicator to an asset status."""
    icons = {
        "Available": "🟢",
        "Allocated": "🔵",
        "Under Maintenance": "🟠",
        "Retired": "⚫",
        "Damaged": "🔴",
    }
    return f"{icons.get(str(status).strip(), '⚪')} {status}"


def load_data(force: bool = False) -> Dict[str, pd.DataFrame]:
    """Load dataset from Google Sheets or Demo mode into session_state."""
    mode = st.session_state.get("data_mode", "Demo mode")
    if "data" in st.session_state and not force:
        return st.session_state.data

    if mode == "Google Sheets":
        data, title, url = load_google_sheets()
        st.session_state.sheet_title = title
        st.session_state.sheet_url = url
        st.session_state.last_synced = datetime.now().strftime("%d %b %Y, %I:%M:%S %p")
    else:
        data = demo_data()
        st.session_state.sheet_title = "Demo Dataset (In-Memory)"
        st.session_state.sheet_url = ""
        st.session_state.last_synced = datetime.now().strftime("%d %b %Y, %I:%M:%S %p")

    st.session_state.data = data
    return data


def persist(sheet_name: str, df: pd.DataFrame) -> None:
    """Persist updated DataFrame to session_state and Google Sheets if active."""
    clean_df = df.reset_index(drop=True).fillna("").astype(str)
    st.session_state.data[sheet_name] = clean_df
    if st.session_state.get("data_mode") == "Google Sheets":
        save_google_sheet(sheet_name, clean_df)
        st.session_state.last_synced = datetime.now().strftime("%d %b %Y, %I:%M:%S %p")


def sidebar_filters(df: pd.DataFrame, prefix: str, fields: List[tuple]) -> pd.DataFrame:
    """Render reusable multi-select filters in the sidebar and return filtered DataFrame."""
    filtered = df.copy()
    with st.sidebar:
        st.subheader(f"{prefix} Filters")
        for field, label in fields:
            if field not in filtered.columns:
                continue
            vals = sorted(
                {str(x).strip() for x in filtered[field].dropna() if str(x).strip()}
            )
            selected = st.multiselect(label, vals, key=f"{prefix}_{field}")
            if selected:
                filtered = filtered[filtered[field].astype(str).isin(selected)]
    return filtered


def show_table(df: pd.DataFrame, height: int = 360) -> None:
    """Display a DataFrame consistently across pages."""
    if df.empty:
        st.info("No matching records found.")
    else:
        st.dataframe(df, width="stretch", hide_index=True, height=height)


def get_category_list(categories_df: pd.DataFrame, assets_df: pd.DataFrame) -> List[str]:
    """Build dynamic category list from Categories sheet and existing assets."""
    cats = set()
    if "Category_Name" in categories_df.columns:
        cats.update(str(x).strip() for x in categories_df["Category_Name"] if str(x).strip())
    if "Category" in assets_df.columns:
        cats.update(str(x).strip() for x in assets_df["Category"] if str(x).strip())
    return sorted(cats)


def get_department_list(departments_df: pd.DataFrame, assets_df: pd.DataFrame) -> List[str]:
    """Build dynamic department list from Department Details sheet and existing assets."""
    depts = set()
    if "Department_Name" in departments_df.columns:
        depts.update(str(x).strip() for x in departments_df["Department_Name"] if str(x).strip())
    if "Department" in assets_df.columns:
        depts.update(str(x).strip() for x in assets_df["Department"] if str(x).strip())
    return sorted(depts)


def get_asset_choices(assets_df: pd.DataFrame) -> List[str]:
    """Return formatted asset dropdown choices: 'CA-001 — Desktop Computer (Computer Science)'."""
    choices = []
    for _, row in assets_df.iterrows():
        aid = str(row.get("Asset_ID", "")).strip()
        name = str(row.get("Asset_Name", "")).strip()
        dept = str(row.get("Department", "")).strip()
        if aid:
            choices.append(f"{aid} — {name} ({dept})")
    return choices


def extract_asset_id(choice: str) -> str:
    """Extract Asset_ID from formatted choice string."""
    return choice.split(" — ", 1)[0].strip() if " — " in choice else choice.strip()


def sync_asset_from_maintenance(asset_id: str, maint_status: str) -> None:
    """Synchronize Equipment Inventory status when maintenance status changes."""
    assets_df = st.session_state.data["Equipment Inventory"].copy()
    alloc_df = st.session_state.data["Asset Allocation"].copy()
    mask = assets_df["Asset_ID"].astype(str) == asset_id
    if not mask.any():
        return

    idx = assets_df.index[mask][0]
    if maint_status in {"Pending", "In Progress"}:
        assets_df.at[idx, "Status"] = "Under Maintenance"
    elif maint_status == "Completed":
        has_active_alloc = (
            (alloc_df["Asset_ID"].astype(str) == asset_id)
            & (alloc_df["Allocation_Status"].astype(str) == "Active")
        ).any()
        assets_df.at[idx, "Status"] = "Allocated" if has_active_alloc else "Available"
    assets_df.at[idx, "Last_Updated"] = date.today().isoformat()
    persist("Equipment Inventory", assets_df)


def sync_asset_from_allocation(
    asset_id: str,
    alloc_status: str,
    department: str,
    assigned_to: str,
    location: str,
) -> None:
    """Synchronize Equipment Inventory status and assignee on allocation changes."""
    assets_df = st.session_state.data["Equipment Inventory"].copy()
    mask = assets_df["Asset_ID"].astype(str) == asset_id
    if not mask.any():
        return

    idx = assets_df.index[mask][0]
    if alloc_status == "Active":
        assets_df.at[idx, "Status"] = "Allocated"
        if department:
            assets_df.at[idx, "Department"] = department
        if assigned_to:
            assets_df.at[idx, "Assigned_To"] = assigned_to
        if location:
            assets_df.at[idx, "Location"] = location
    elif alloc_status == "Returned":
        assets_df.at[idx, "Status"] = "Available"
        assets_df.at[idx, "Assigned_To"] = ""
    assets_df.at[idx, "Last_Updated"] = date.today().isoformat()
    persist("Equipment Inventory", assets_df)


def compute_reminders_and_alerts(
    assets_df: pd.DataFrame,
    maint_df: pd.DataFrame,
    alloc_df: pd.DataFrame,
) -> Dict[str, pd.DataFrame]:
    """Compute actionable reminders for servicing, damaged equipment, warranties, and returns."""
    today = pd.Timestamp.today().normalize()
    horizon = today + pd.Timedelta(days=30)

    # 1. Maintenance reminders (overdue or due within 30 days, plus active pending/in-progress)
    maint_alerts = pd.DataFrame()
    if not maint_df.empty:
        m = maint_df.copy()
        m["_next_dt"] = pd.to_datetime(m["Next_Service_Date"], errors="coerce")
        m["_days_left"] = (m["_next_dt"] - today).dt.days
        cond_due = m["_next_dt"].notna() & (m["_next_dt"] <= horizon)
        cond_open = m["Maintenance_Status"].astype(str).isin(["Pending", "In Progress"])
        maint_alerts = m[cond_due | cond_open].copy()
        if not maint_alerts.empty:
            def classify_due(row: pd.Series) -> str:
                if pd.notna(row["_days_left"]):
                    d = int(row["_days_left"])
                    if d < 0:
                        return f"Overdue ({abs(d)}d)"
                    if d == 0:
                        return "Due Today"
                    return f"Due in {d}d"
                return str(row["Maintenance_Status"])

            maint_alerts["Alert_State"] = maint_alerts.apply(classify_due, axis=1)
            maint_alerts = maint_alerts.sort_values(by="_next_dt", na_position="last")
            maint_alerts = maint_alerts[
                [
                    "Maintenance_ID",
                    "Asset_ID",
                    "Maintenance_Type",
                    "Maintenance_Status",
                    "Next_Service_Date",
                    "Alert_State",
                    "Technician",
                    "Issue_Description",
                ]
            ]

    # 2. Damaged or unavailable equipment
    unavailable = pd.DataFrame()
    if not assets_df.empty:
        mask = (assets_df["Condition"].astype(str) == "Damaged") | (
            assets_df["Status"].astype(str).isin(["Under Maintenance", "Retired"])
        )
        unavailable = assets_df[mask][
            ["Asset_ID", "Asset_Name", "Category", "Department", "Location", "Condition", "Status", "Last_Updated"]
        ].copy()

    # 3. Warranty alerts (expired or expiring within 30 days)
    warranty_alerts = pd.DataFrame()
    if not assets_df.empty:
        w = assets_df.copy()
        w["_exp"] = pd.to_datetime(w["Warranty_Expiry"], errors="coerce")
        w["_days"] = (w["_exp"] - today).dt.days
        w_mask = w["_exp"].notna() & (w["_exp"] <= horizon) & (w["Status"].astype(str) != "Retired")
        warranty_alerts = w[w_mask].copy()
        if not warranty_alerts.empty:
            warranty_alerts["Warranty_State"] = warranty_alerts["_days"].apply(
                lambda d: f"Expired ({abs(int(d))}d ago)" if d < 0 else f"Expiring in {int(d)}d"
            )
            warranty_alerts = warranty_alerts.sort_values(by="_exp")[
                ["Asset_ID", "Asset_Name", "Department", "Warranty_Expiry", "Warranty_State", "Status"]
            ]

    # 4. Overdue asset returns
    overdue_returns = pd.DataFrame()
    if not alloc_df.empty:
        al = alloc_df.copy()
        al["_ret"] = pd.to_datetime(al["Expected_Return_Date"], errors="coerce")
        al_mask = (
            (al["Allocation_Status"].astype(str) == "Active")
            & al["_ret"].notna()
            & (al["_ret"] < today)
        )
        overdue_returns = al[al_mask].copy()
        if not overdue_returns.empty:
            overdue_returns["Days_Overdue"] = (today - overdue_returns["_ret"]).dt.days.astype(int)
            overdue_returns = overdue_returns[
                ["Allocation_ID", "Asset_ID", "Department", "Assigned_To", "Expected_Return_Date", "Days_Overdue"]
            ]

    return {
        "maintenance": maint_alerts,
        "unavailable": unavailable,
        "warranty": warranty_alerts,
        "overdue_returns": overdue_returns,
    }


# ----------------------------- Sidebar & Data Load -----------------------------
secrets_ready = has_gsheet_secrets()
if "data_mode" not in st.session_state:
    st.session_state.data_mode = "Google Sheets" if secrets_ready else "Demo mode"

with st.sidebar:
    st.title("🏫 ChristAsset")
    st.caption("CHRIST University • Smart Resource Hub")

    mode_options = ["Google Sheets", "Demo mode"]
    default_idx = 0 if st.session_state.data_mode == "Google Sheets" else 1
    mode = st.radio(
        "Data source",
        mode_options,
        index=default_idx,
        help="Google Sheets provides real-time cloud persistence. Demo mode uses offline sample data.",
    )
    if mode != st.session_state.get("data_mode"):
        st.session_state.data_mode = mode
        st.session_state.pop("data", None)

    page = st.radio(
        "Navigation",
        [
            "Overview",
            "Equipment Inventory",
            "Maintenance & Reminders",
            "Asset Allocation",
            "Reports & Analytics",
            "Departments & Categories",
        ],
    )

    if st.button("↻ Sync / Refresh Data", width="stretch"):
        st.session_state.pop("data", None)
        st.rerun()

try:
    data = load_data()
except Exception as exc:
    st.error(f"Could not connect to Google Sheets: {exc}")
    st.info(
        "Switch to **Demo mode** in the sidebar for offline exploration, or verify `.streamlit/secrets.toml` and Google Sheet sharing permissions."
    )
    st.stop()

with st.sidebar:
    if st.session_state.data_mode == "Google Sheets":
        title = st.session_state.get("sheet_title", "Google Sheets")
        url = st.session_state.get("sheet_url", "")
        synced = st.session_state.get("last_synced", "")
        st.markdown(
            f"<div class='status-pill-ok'><b>🟢 Connected:</b> {title}<br/><small>Synced: {synced}</small></div>",
            unsafe_allow_html=True,
        )
        if url:
            st.link_button("Open Google Sheet ↗", url, width="stretch")

        any_empty = any(df.empty for df in data.values())
        if any_empty:
            if st.button("📥 Seed Empty Tabs with Sample Data", width="stretch"):
                with st.spinner("Populating empty worksheets in Google Sheets..."):
                    counts = seed_google_sheets(overwrite=False)
                st.session_state.pop("data", None)
                st.success(f"Seeded rows: {counts}")
                st.rerun()
    else:
        st.markdown(
            "<div class='status-pill-demo'><b>🟡 Demo Mode</b><br/><small>In-memory CHRIST University sample data</small></div>",
            unsafe_allow_html=True,
        )
    st.divider()
    st.caption("MCA411-2 • Smart Campus Dashboard")
    st.caption("Libraries: Streamlit, Pandas, Plotly, Matplotlib, gspread")

assets = data["Equipment Inventory"].copy()
maintenance = data["Maintenance Records"].copy()
allocations = data["Asset Allocation"].copy()
departments = data["Department Details"].copy()
categories = data["Categories"].copy()

alerts = compute_reminders_and_alerts(assets, maintenance, allocations)
total_alert_count = (
    len(alerts["maintenance"])
    + len(alerts["unavailable"])
    + len(alerts["overdue_returns"])
)

st.markdown(
    f"""
    <div class="hero-banner">
        <h1>ChristAsset — {page}</h1>
        <p>Real-time campus equipment tracking, departmental allocation, maintenance reminders & resource analytics across CHRIST University.</p>
    </div>
    """,
    unsafe_allow_html=True,
)


# ----------------------------- Page 1: Overview -----------------------------
if page == "Overview":
    total = len(assets)
    available = int((assets["Status"].astype(str) == "Available").sum()) if total else 0
    allocated = int((assets["Status"].astype(str) == "Allocated").sum()) if total else 0
    unavailable_cnt = (
        int(assets["Status"].astype(str).isin(["Under Maintenance", "Retired"]).sum())
        if total
        else 0
    )
    total_value = float(assets["Purchase_Cost"].apply(clean_num).sum()) if total else 0.0

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Total Assets", total)
    c2.metric("Available", available)
    c3.metric("Allocated", allocated)
    c4.metric("Maintenance / Retired", unavailable_cnt)
    c5.metric("Total Asset Value", format_inr(total_value))

    st.subheader("🔔 Smart Maintenance Reminders & Equipment Alerts")
    a1, a2, a3, a4 = st.columns(4)
    a1.metric("Service Due / Open", len(alerts["maintenance"]))
    a2.metric("Damaged / Unavailable", len(alerts["unavailable"]))
    a3.metric("Warranty Alerts (≤30d)", len(alerts["warranty"]))
    a4.metric("Overdue Returns", len(alerts["overdue_returns"]))

    t_rem, t_unavail, t_war, t_ret = st.tabs(
        [
            f"🛠️ Maintenance Reminders ({len(alerts['maintenance'])})",
            f"⚠️ Damaged / Unavailable ({len(alerts['unavailable'])})",
            f"🛡️ Warranty Alerts ({len(alerts['warranty'])})",
            f"⏳ Overdue Returns ({len(alerts['overdue_returns'])})",
        ]
    )
    with t_rem:
        show_table(alerts["maintenance"], height=230)
    with t_unavail:
        show_table(alerts["unavailable"], height=230)
    with t_war:
        show_table(alerts["warranty"], height=230)
    with t_ret:
        show_table(alerts["overdue_returns"], height=230)

    st.divider()

    left, right = st.columns(2)
    with left:
        st.subheader("Equipment Status Distribution")
        if total:
            counts = (
                assets["Status"]
                .replace("", "Unknown")
                .value_counts()
                .rename_axis("Status")
                .reset_index(name="Assets")
            )
            fig_pie = px.pie(
                counts,
                names="Status",
                values="Assets",
                hole=0.5,
                color="Status",
                color_discrete_map={
                    "Available": "#10b981",
                    "Allocated": "#2563eb",
                    "Under Maintenance": "#f59e0b",
                    "Retired": "#64748b",
                },
            )
            fig_pie.update_layout(margin=dict(t=20, b=20, l=10, r=10))
            st.plotly_chart(fig_pie, width="stretch")
        else:
            st.info("No equipment records yet.")

    with right:
        st.subheader("Assets by Category")
        if total:
            counts = (
                assets["Category"]
                .replace("", "Unspecified")
                .value_counts()
                .rename_axis("Category")
                .reset_index(name="Assets")
            )
            fig_cat = px.bar(counts, x="Category", y="Assets", color="Category", text_auto=True)
            fig_cat.update_layout(showlegend=False, margin=dict(t=20, b=20, l=10, r=10))
            st.plotly_chart(fig_cat, width="stretch")
        else:
            st.info("No equipment records yet.")

    left2, right2 = st.columns(2)
    with left2:
        st.subheader("Department-wise Equipment Allocation")
        if total:
            counts = (
                assets["Department"]
                .replace("", "Unassigned")
                .value_counts()
                .rename_axis("Department")
                .reset_index(name="Assets")
                .sort_values("Assets", ascending=True)
            )
            fig_dept = px.bar(
                counts, x="Assets", y="Department", orientation="h", text_auto=True, color_discrete_sequence=["#1d4ed8"]
            )
            fig_dept.update_layout(margin=dict(t=20, b=20, l=10, r=10))
            st.plotly_chart(fig_dept, width="stretch")
        else:
            st.info("No equipment records yet.")

    with right2:
        st.subheader("Monthly Maintenance Expenditure (₹)")
        if not maintenance.empty:
            m = maintenance.copy()
            m["Cost"] = m["Maintenance_Cost"].apply(clean_num)
            m["Month"] = pd.to_datetime(m["Maintenance_Date"], errors="coerce").dt.to_period("M").astype(str)
            m = m[m["Month"] != "NaT"].groupby("Month", as_index=False)["Cost"].sum().sort_values("Month")
            if not m.empty:
                fig_line = px.line(m, x="Month", y="Cost", markers=True)
                fig_line.update_traces(line_color="#d97706", marker_size=8)
                fig_line.update_layout(margin=dict(t=20, b=20, l=10, r=10), yaxis_title="Spend (₹)")
                st.plotly_chart(fig_line, width="stretch")
            else:
                st.info("Add maintenance dates to display expenditure trends.")
        else:
            st.info("No maintenance records yet.")

    st.subheader("Recent Equipment Register Snapshot")
    if total:
        preview = assets.tail(8).copy()
        preview["Status"] = preview["Status"].apply(status_label)
        show_table(preview, height=300)
    else:
        st.info("No equipment records available.")


# ----------------------------- Page 2: Equipment Inventory -----------------------------
elif page == "Equipment Inventory":
    st.subheader("Campus Equipment Register")
    search = st.text_input("🔍 Search by Asset ID, name, serial number, brand, model, department or assignee")
    filtered = assets.copy()
    if search:
        mask = (
            filtered.astype(str)
            .apply(lambda col: col.str.contains(search, case=False, na=False))
            .any(axis=1)
        )
        filtered = filtered[mask]

    filtered = sidebar_filters(
        filtered,
        "Inventory",
        [
            ("Category", "Category"),
            ("Department", "Department"),
            ("Location", "Location"),
            ("Status", "Status"),
            ("Condition", "Condition"),
            ("Brand", "Brand"),
        ],
    )

    disp = filtered.copy()
    if not disp.empty:
        disp["Status"] = disp["Status"].apply(status_label)

    m1, m2, m3 = st.columns(3)
    m1.metric("Matching Assets", len(filtered))
    m2.metric("Filtered Value", format_inr(filtered["Purchase_Cost"].apply(clean_num).sum()) if not filtered.empty else "₹0")
    m3.metric("Damaged in Selection", int((filtered["Condition"].astype(str) == "Damaged").sum()) if not filtered.empty else 0)

    show_table(disp)
    st.download_button(
        "⬇️ Download Filtered Inventory CSV",
        filtered.to_csv(index=False).encode("utf-8"),
        "christasset_inventory.csv",
        "text/csv",
    )

    cat_choices = ["Select Category"] + get_category_list(categories, assets)
    dept_choices = ["Select Department"] + get_department_list(departments, assets)

    with st.expander("➕ Register New Campus Equipment", expanded=False):
        with st.form("asset_add_form", clear_on_submit=True):
            c1, c2 = st.columns(2)
            with c1:
                asset_id_in = st.text_input("Asset ID (leave blank for auto ID)", placeholder="e.g. CA-013")
                asset_name = st.text_input("Equipment Name *", placeholder="e.g. Lab Workstation")
                category = st.selectbox("Category *", cat_choices)
                brand = st.text_input("Brand", placeholder="e.g. Dell")
                model = st.text_input("Model", placeholder="e.g. OptiPlex 7010")
                serial_no = st.text_input("Serial Number", placeholder="e.g. CU-DEL-1013")
                department = st.selectbox("Department *", dept_choices)
            with c2:
                location = st.text_input("Campus Location *", placeholder="e.g. Central Block / Lab 1")
                purchase_date = st.date_input("Purchase Date", value=date.today())
                purchase_cost = st.number_input("Purchase Cost (₹)", min_value=0.0, step=500.0, value=0.0)
                warranty_expiry = st.date_input("Warranty Expiry", value=date.today() + timedelta(days=365 * 3))
                condition = st.selectbox("Condition *", ["Select Condition", "New", "Good", "Fair", "Damaged"])
                status = st.selectbox("Status *", ["Select Status", "Available", "Allocated", "Under Maintenance", "Retired"])
                assigned_to = st.text_input("Assigned To (optional)", placeholder="Lab / Faculty name")

            submitted = st.form_submit_button("Save Equipment", type="primary")
            if submitted:
                errors = []
                if not asset_name.strip():
                    errors.append("Equipment Name is required.")
                if category == "Select Category":
                    errors.append("Please select a valid Category.")
                if department == "Select Department":
                    errors.append("Please select a valid Department.")
                if not location.strip():
                    errors.append("Campus Location is required.")
                if condition == "Select Condition":
                    errors.append("Please select a valid Condition.")
                if status == "Select Status":
                    errors.append("Please select a valid Status.")

                final_id = asset_id_in.strip() or next_id(assets, "Equipment Inventory")
                if not assets.empty and final_id in assets["Asset_ID"].astype(str).values:
                    errors.append(f"Asset ID '{final_id}' already exists.")

                if errors:
                    for err in errors:
                        st.error(err)
                else:
                    row = {
                        "Asset_ID": final_id,
                        "Asset_Name": asset_name.strip(),
                        "Category": category,
                        "Brand": brand.strip(),
                        "Model": model.strip(),
                        "Serial_Number": serial_no.strip(),
                        "Department": department,
                        "Location": location.strip(),
                        "Purchase_Date": purchase_date.isoformat(),
                        "Purchase_Cost": f"{purchase_cost:.0f}" if purchase_cost.is_integer() else f"{purchase_cost:.2f}",
                        "Warranty_Expiry": warranty_expiry.isoformat(),
                        "Condition": condition,
                        "Status": status,
                        "Assigned_To": assigned_to.strip(),
                        "Last_Updated": date.today().isoformat(),
                    }
                    new_df = pd.concat([assets, pd.DataFrame([row])], ignore_index=True)
                    persist("Equipment Inventory", new_df)
                    st.success(f"Equipment '{final_id}' saved and synced!")
                    st.rerun()

    with st.expander("✏️ Update or Delete Equipment Record", expanded=False):
        if not assets.empty:
            edit_choices = get_asset_choices(assets)
            chosen_label = st.selectbox("Select Asset to Edit", edit_choices, key="edit_asset_select")
            chosen_id = extract_asset_id(chosen_label)
            row_idx = assets.index[assets["Asset_ID"].astype(str) == chosen_id][0]
            cur = assets.loc[row_idx]

            edit_cats = sorted(set(get_category_list(categories, assets) + [str(cur.get("Category", "")).strip()]))
            edit_cats = [c for c in edit_cats if c]
            edit_depts = sorted(set(get_department_list(departments, assets) + [str(cur.get("Department", "")).strip()]))
            edit_depts = [d for d in edit_depts if d]
            cond_opts = ["New", "Good", "Fair", "Damaged"]
            stat_opts = ["Available", "Allocated", "Under Maintenance", "Retired"]

            with st.form("asset_edit_form"):
                ec1, ec2 = st.columns(2)
                with ec1:
                    st.text_input("Asset ID (locked)", value=str(cur["Asset_ID"]), disabled=True)
                    e_name = st.text_input("Equipment Name", value=str(cur.get("Asset_Name", "")))
                    cur_cat = str(cur.get("Category", ""))
                    e_cat = st.selectbox("Category", edit_cats, index=edit_cats.index(cur_cat) if cur_cat in edit_cats else 0)
                    e_brand = st.text_input("Brand", value=str(cur.get("Brand", "")))
                    e_model = st.text_input("Model", value=str(cur.get("Model", "")))
                    e_serial = st.text_input("Serial Number", value=str(cur.get("Serial_Number", "")))
                    cur_dept = str(cur.get("Department", ""))
                    e_dept = st.selectbox("Department", edit_depts, index=edit_depts.index(cur_dept) if cur_dept in edit_depts else 0)
                with ec2:
                    e_loc = st.text_input("Location", value=str(cur.get("Location", "")))
                    e_pdate = st.date_input("Purchase Date", value=parse_date_safe(cur.get("Purchase_Date")))
                    e_cost = st.number_input("Purchase Cost (₹)", min_value=0.0, value=clean_num(cur.get("Purchase_Cost")), step=500.0)
                    e_war = st.date_input("Warranty Expiry", value=parse_date_safe(cur.get("Warranty_Expiry")))
                    cur_cond = str(cur.get("Condition", "Good"))
                    e_cond = st.selectbox("Condition", cond_opts, index=cond_opts.index(cur_cond) if cur_cond in cond_opts else 1)
                    cur_stat = str(cur.get("Status", "Available"))
                    e_stat = st.selectbox("Status", stat_opts, index=stat_opts.index(cur_stat) if cur_stat in stat_opts else 0)
                    e_assign = st.text_input("Assigned To", value=str(cur.get("Assigned_To", "")))

                b1, b2 = st.columns(2)
                do_update = b1.form_submit_button("Update Equipment", type="primary")
                do_delete = b2.form_submit_button("Delete Equipment")

                if do_update:
                    if not e_name.strip() or not e_loc.strip():
                        st.error("Equipment Name and Location cannot be empty.")
                    else:
                        new_df = assets.copy()
                        updates = {
                            "Asset_Name": e_name.strip(),
                            "Category": e_cat,
                            "Brand": e_brand.strip(),
                            "Model": e_model.strip(),
                            "Serial_Number": e_serial.strip(),
                            "Department": e_dept,
                            "Location": e_loc.strip(),
                            "Purchase_Date": e_pdate.isoformat(),
                            "Purchase_Cost": f"{e_cost:.0f}" if e_cost.is_integer() else f"{e_cost:.2f}",
                            "Warranty_Expiry": e_war.isoformat(),
                            "Condition": e_cond,
                            "Status": e_stat,
                            "Assigned_To": e_assign.strip(),
                            "Last_Updated": date.today().isoformat(),
                        }
                        for field, value in updates.items():
                            new_df.at[row_idx, field] = value
                        persist("Equipment Inventory", new_df)
                        st.success(f"Equipment '{chosen_id}' updated!")
                        st.rerun()

                if do_delete:
                    persist("Equipment Inventory", assets.drop(index=row_idx))
                    st.success(f"Equipment '{chosen_id}' deleted.")
                    st.rerun()
        else:
            st.info("No assets available to edit.")


# ----------------------------- Page 3: Maintenance & Reminders -----------------------------
elif page == "Maintenance & Reminders":
    st.subheader("Maintenance Operations & Smart Reminders")

    open_cnt = int(maintenance["Maintenance_Status"].astype(str).isin(["Pending", "In Progress"]).sum()) if not maintenance.empty else 0
    done_cnt = int((maintenance["Maintenance_Status"].astype(str) == "Completed").sum()) if not maintenance.empty else 0
    total_spend = float(maintenance["Maintenance_Cost"].apply(clean_num).sum()) if not maintenance.empty else 0.0

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Total Logs", len(maintenance))
    k2.metric("Pending / In Progress", open_cnt)
    k3.metric("Completed", done_cnt)
    k4.metric("Total Maintenance Spend", format_inr(total_spend))

    if not alerts["maintenance"].empty:
        with st.expander(f"⏰ Upcoming & Overdue Maintenance Reminders ({len(alerts['maintenance'])})", expanded=True):
            show_table(alerts["maintenance"], height=220)

    filtered = sidebar_filters(
        maintenance,
        "Maintenance",
        [
            ("Maintenance_Type", "Maintenance Type"),
            ("Maintenance_Status", "Maintenance Status"),
            ("Technician", "Technician"),
            ("Asset_ID", "Asset ID"),
        ],
    )
    show_table(filtered)
    st.download_button(
        "⬇️ Download Maintenance CSV",
        filtered.to_csv(index=False).encode("utf-8"),
        "christasset_maintenance.csv",
        "text/csv",
    )

    if not filtered.empty:
        left, right = st.columns(2)
        with left:
            st.subheader("Requests by Status")
            c = filtered["Maintenance_Status"].replace("", "Unknown").value_counts().rename_axis("Status").reset_index(name="Records")
            st.plotly_chart(px.pie(c, names="Status", values="Records", hole=0.45), width="stretch")
        with right:
            st.subheader("Maintenance Cost by Type (₹)")
            tmp = filtered.copy()
            tmp["Cost"] = tmp["Maintenance_Cost"].apply(clean_num)
            c = tmp.groupby("Maintenance_Type", as_index=False)["Cost"].sum()
            st.plotly_chart(px.bar(c, x="Maintenance_Type", y="Cost", color="Maintenance_Type", text_auto=True), width="stretch")

    with st.expander("➕ Log New Maintenance Activity", expanded=False):
        asset_opts = ["Select Asset"] + get_asset_choices(assets)
        with st.form("maint_add_form", clear_on_submit=True):
            c1, c2 = st.columns(2)
            with c1:
                m_id_in = st.text_input("Maintenance ID (leave blank for auto ID)", placeholder="e.g. MR-008")
                m_asset_choice = st.selectbox("Equipment Asset *", asset_opts)
                m_type = st.selectbox("Maintenance Type *", ["Select Type", "Repair", "Inspection", "Servicing"])
                m_issue = st.text_input("Issue / Work Description *", placeholder="e.g. Cooling fan noise")
                m_rep_date = st.date_input("Reported Date", value=date.today())
            with c2:
                m_date = st.date_input("Maintenance Date", value=date.today())
                m_tech = st.text_input("Technician / Team *", placeholder="e.g. Campus Tech Support")
                m_cost = st.number_input("Maintenance Cost (₹)", min_value=0.0, step=100.0, value=0.0)
                m_status = st.selectbox("Maintenance Status *", ["Select Status", "Pending", "In Progress", "Completed"])
                m_next = st.date_input("Next Service Reminder Date", value=date.today() + timedelta(days=180))
                m_remarks = st.text_input("Remarks", placeholder="Parts replaced or follow-up notes")
            auto_sync_maint = st.checkbox("Auto-sync Equipment Status in Inventory", value=True)

            if st.form_submit_button("Save Maintenance Record", type="primary"):
                errs = []
                if m_asset_choice == "Select Asset":
                    errs.append("Please select an Asset.")
                if m_type == "Select Type":
                    errs.append("Please select a Maintenance Type.")
                if not m_issue.strip():
                    errs.append("Issue description is required.")
                if not m_tech.strip():
                    errs.append("Technician / Team is required.")
                if m_status == "Select Status":
                    errs.append("Please select a Maintenance Status.")

                final_mid = m_id_in.strip() or next_id(maintenance, "Maintenance Records")
                if not maintenance.empty and final_mid in maintenance["Maintenance_ID"].astype(str).values:
                    errs.append(f"Maintenance ID '{final_mid}' already exists.")

                if errs:
                    for e in errs:
                        st.error(e)
                else:
                    aid = extract_asset_id(m_asset_choice)
                    row = {
                        "Maintenance_ID": final_mid,
                        "Asset_ID": aid,
                        "Maintenance_Type": m_type,
                        "Issue_Description": m_issue.strip(),
                        "Reported_Date": m_rep_date.isoformat(),
                        "Maintenance_Date": "" if m_status == "Pending" else m_date.isoformat(),
                        "Technician": m_tech.strip(),
                        "Maintenance_Cost": f"{m_cost:.0f}" if m_cost.is_integer() else f"{m_cost:.2f}",
                        "Maintenance_Status": m_status,
                        "Next_Service_Date": m_next.isoformat(),
                        "Remarks": m_remarks.strip(),
                    }
                    new_df = pd.concat([maintenance, pd.DataFrame([row])], ignore_index=True)
                    persist("Maintenance Records", new_df)
                    if auto_sync_maint:
                        sync_asset_from_maintenance(aid, m_status)
                    st.success(f"Maintenance record '{final_mid}' saved!")
                    st.rerun()

    with st.expander("✏️ Update or Delete Maintenance Record", expanded=False):
        if not maintenance.empty:
            m_labels = [
                f"{r['Maintenance_ID']} — {r['Asset_ID']} ({r['Maintenance_Status']})"
                for _, r in maintenance.iterrows()
            ]
            chosen_m = st.selectbox("Select Maintenance Record", m_labels, key="edit_maint_sel")
            chosen_mid = chosen_m.split(" — ", 1)[0].strip()
            m_idx = maintenance.index[maintenance["Maintenance_ID"].astype(str) == chosen_mid][0]
            cur_m = maintenance.loc[m_idx]

            with st.form("maint_edit_form"):
                ec1, ec2 = st.columns(2)
                with ec1:
                    st.text_input("Maintenance ID", value=str(cur_m["Maintenance_ID"]), disabled=True)
                    st.text_input("Asset ID", value=str(cur_m["Asset_ID"]), disabled=True)
                    t_opts = ["Repair", "Inspection", "Servicing"]
                    em_type = st.selectbox("Maintenance Type", t_opts, index=t_opts.index(cur_m["Maintenance_Type"]) if cur_m["Maintenance_Type"] in t_opts else 0)
                    em_issue = st.text_input("Issue Description", value=str(cur_m["Issue_Description"]))
                    em_tech = st.text_input("Technician", value=str(cur_m["Technician"]))
                with ec2:
                    em_date = st.date_input("Maintenance Date", value=parse_date_safe(cur_m["Maintenance_Date"]))
                    em_cost = st.number_input("Maintenance Cost (₹)", min_value=0.0, value=clean_num(cur_m["Maintenance_Cost"]), step=100.0)
                    s_opts = ["Pending", "In Progress", "Completed"]
                    em_status = st.selectbox("Maintenance Status", s_opts, index=s_opts.index(cur_m["Maintenance_Status"]) if cur_m["Maintenance_Status"] in s_opts else 0)
                    em_next = st.date_input("Next Service Date", value=parse_date_safe(cur_m["Next_Service_Date"], date.today() + timedelta(days=180)))
                    em_remarks = st.text_input("Remarks", value=str(cur_m["Remarks"]))
                auto_sync_edit = st.checkbox("Auto-sync Equipment Status in Inventory", value=True, key="edit_maint_sync")

                b1, b2 = st.columns(2)
                if b1.form_submit_button("Update Maintenance", type="primary"):
                    new_df = maintenance.copy()
                    new_df.at[m_idx, "Maintenance_Type"] = em_type
                    new_df.at[m_idx, "Issue_Description"] = em_issue.strip()
                    new_df.at[m_idx, "Technician"] = em_tech.strip()
                    new_df.at[m_idx, "Maintenance_Date"] = em_date.isoformat()
                    new_df.at[m_idx, "Maintenance_Cost"] = f"{em_cost:.0f}" if em_cost.is_integer() else f"{em_cost:.2f}"
                    new_df.at[m_idx, "Maintenance_Status"] = em_status
                    new_df.at[m_idx, "Next_Service_Date"] = em_next.isoformat()
                    new_df.at[m_idx, "Remarks"] = em_remarks.strip()
                    persist("Maintenance Records", new_df)
                    if auto_sync_edit:
                        sync_asset_from_maintenance(str(cur_m["Asset_ID"]), em_status)
                    st.success(f"Maintenance record '{chosen_mid}' updated!")
                    st.rerun()

                if b2.form_submit_button("Delete Record"):
                    persist("Maintenance Records", maintenance.drop(index=m_idx))
                    st.success(f"Maintenance record '{chosen_mid}' deleted.")
                    st.rerun()
        else:
            st.info("No maintenance records to edit.")


# ----------------------------- Page 4: Asset Allocation -----------------------------
elif page == "Asset Allocation":
    st.subheader("Departmental Asset Allocation Register")

    active_cnt = int((allocations["Allocation_Status"].astype(str) == "Active").sum()) if not allocations.empty else 0
    returned_cnt = int((allocations["Allocation_Status"].astype(str) == "Returned").sum()) if not allocations.empty else 0
    transferred_cnt = int((allocations["Allocation_Status"].astype(str) == "Transferred").sum()) if not allocations.empty else 0

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Total Allocations", len(allocations))
    k2.metric("Active", active_cnt)
    k3.metric("Returned", returned_cnt)
    k4.metric("Overdue Returns", len(alerts["overdue_returns"]))

    if not alerts["overdue_returns"].empty:
        with st.expander(f"⏳ Overdue Equipment Returns ({len(alerts['overdue_returns'])})", expanded=True):
            show_table(alerts["overdue_returns"], height=200)

    filtered = sidebar_filters(
        allocations,
        "Allocation",
        [
            ("Department", "Department"),
            ("Allocation_Status", "Allocation Status"),
            ("Assigned_To", "Assigned To"),
            ("Allocation_Location", "Location"),
            ("Asset_ID", "Asset ID"),
        ],
    )
    show_table(filtered)
    st.download_button(
        "⬇️ Download Allocation CSV",
        filtered.to_csv(index=False).encode("utf-8"),
        "christasset_allocations.csv",
        "text/csv",
    )

    if not filtered.empty:
        left, right = st.columns(2)
        with left:
            st.subheader("Allocation Status Breakdown")
            c = filtered["Allocation_Status"].replace("", "Unknown").value_counts().rename_axis("Status").reset_index(name="Records")
            st.plotly_chart(px.pie(c, names="Status", values="Records", hole=0.45), width="stretch")
        with right:
            st.subheader("Active Allocations by Department")
            active_df = filtered[filtered["Allocation_Status"].astype(str) == "Active"]
            if not active_df.empty:
                c = active_df["Department"].value_counts().rename_axis("Department").reset_index(name="Assets")
                st.plotly_chart(px.bar(c, x="Department", y="Assets", color="Department", text_auto=True), width="stretch")
            else:
                st.info("No active allocations in the current filter.")

    dept_opts = ["Select Department"] + get_department_list(departments, assets)
    asset_opts = ["Select Asset"] + get_asset_choices(assets)

    with st.expander("➕ Allocate Equipment to Department / Lab", expanded=False):
        with st.form("alloc_add_form", clear_on_submit=True):
            c1, c2 = st.columns(2)
            with c1:
                al_id_in = st.text_input("Allocation ID (leave blank for auto ID)", placeholder="e.g. AL-008")
                al_asset_choice = st.selectbox("Equipment Asset *", asset_opts)
                al_dept = st.selectbox("Department *", dept_opts)
                al_assigned = st.text_input("Assigned To (Lab / Faculty / Office) *", placeholder="e.g. CS Lab 2")
                al_loc = st.text_input("Allocation Location *", placeholder="e.g. Central Block / Room 210")
            with c2:
                al_date = st.date_input("Allocation Date", value=date.today())
                al_exp_ret = st.date_input("Expected Return Date", value=date.today() + timedelta(days=180))
                al_status = st.selectbox("Allocation Status *", ["Select Status", "Active", "Transferred", "Returned"])
                al_remarks = st.text_input("Remarks", placeholder="Purpose or semester details")
            auto_sync_al = st.checkbox("Auto-sync Equipment Inventory status & assignee", value=True)

            if st.form_submit_button("Save Allocation", type="primary"):
                errs = []
                if al_asset_choice == "Select Asset":
                    errs.append("Please select an Asset.")
                if al_dept == "Select Department":
                    errs.append("Please select a Department.")
                if not al_assigned.strip():
                    errs.append("Assigned To is required.")
                if not al_loc.strip():
                    errs.append("Allocation Location is required.")
                if al_status == "Select Status":
                    errs.append("Please select an Allocation Status.")

                final_alid = al_id_in.strip() or next_id(allocations, "Asset Allocation")
                if not allocations.empty and final_alid in allocations["Allocation_ID"].astype(str).values:
                    errs.append(f"Allocation ID '{final_alid}' already exists.")

                if errs:
                    for e in errs:
                        st.error(e)
                else:
                    aid = extract_asset_id(al_asset_choice)
                    row = {
                        "Allocation_ID": final_alid,
                        "Asset_ID": aid,
                        "Department": al_dept,
                        "Assigned_To": al_assigned.strip(),
                        "Allocation_Location": al_loc.strip(),
                        "Allocation_Date": al_date.isoformat(),
                        "Expected_Return_Date": al_exp_ret.isoformat(),
                        "Actual_Return_Date": date.today().isoformat() if al_status == "Returned" else "",
                        "Allocation_Status": al_status,
                        "Remarks": al_remarks.strip(),
                    }
                    new_df = pd.concat([allocations, pd.DataFrame([row])], ignore_index=True)
                    persist("Asset Allocation", new_df)
                    if auto_sync_al:
                        sync_asset_from_allocation(aid, al_status, al_dept, al_assigned.strip(), al_loc.strip())
                    st.success(f"Allocation '{final_alid}' saved!")
                    st.rerun()

    with st.expander("✏️ Update / Return / Delete Allocation", expanded=False):
        if not allocations.empty:
            al_labels = [
                f"{r['Allocation_ID']} — {r['Asset_ID']} → {r['Assigned_To']} ({r['Allocation_Status']})"
                for _, r in allocations.iterrows()
            ]
            chosen_al = st.selectbox("Select Allocation Record", al_labels, key="edit_alloc_sel")
            chosen_alid = chosen_al.split(" — ", 1)[0].strip()
            al_idx = allocations.index[allocations["Allocation_ID"].astype(str) == chosen_alid][0]
            cur_al = allocations.loc[al_idx]

            edit_depts = sorted(set(get_department_list(departments, assets) + [str(cur_al.get("Department", "")).strip()]))
            edit_depts = [d for d in edit_depts if d]

            with st.form("alloc_edit_form"):
                ec1, ec2 = st.columns(2)
                with ec1:
                    st.text_input("Allocation ID", value=str(cur_al["Allocation_ID"]), disabled=True)
                    st.text_input("Asset ID", value=str(cur_al["Asset_ID"]), disabled=True)
                    cur_d = str(cur_al.get("Department", ""))
                    ea_dept = st.selectbox("Department", edit_depts, index=edit_depts.index(cur_d) if cur_d in edit_depts else 0)
                    ea_assign = st.text_input("Assigned To", value=str(cur_al["Assigned_To"]))
                    ea_loc = st.text_input("Allocation Location", value=str(cur_al["Allocation_Location"]))
                with ec2:
                    ea_exp = st.date_input("Expected Return Date", value=parse_date_safe(cur_al["Expected_Return_Date"]))
                    ea_act = st.date_input("Actual Return Date", value=parse_date_safe(cur_al["Actual_Return_Date"]))
                    al_s_opts = ["Active", "Returned", "Transferred"]
                    ea_stat = st.selectbox("Allocation Status", al_s_opts, index=al_s_opts.index(cur_al["Allocation_Status"]) if cur_al["Allocation_Status"] in al_s_opts else 0)
                    ea_rem = st.text_input("Remarks", value=str(cur_al["Remarks"]))
                auto_sync_al_edit = st.checkbox("Auto-sync Equipment Inventory status", value=True, key="edit_al_sync")

                b1, b2 = st.columns(2)
                if b1.form_submit_button("Update Allocation", type="primary"):
                    new_df = allocations.copy()
                    new_df.at[al_idx, "Department"] = ea_dept
                    new_df.at[al_idx, "Assigned_To"] = ea_assign.strip()
                    new_df.at[al_idx, "Allocation_Location"] = ea_loc.strip()
                    new_df.at[al_idx, "Expected_Return_Date"] = ea_exp.isoformat()
                    new_df.at[al_idx, "Actual_Return_Date"] = ea_act.isoformat() if ea_stat == "Returned" else str(cur_al.get("Actual_Return_Date", ""))
                    new_df.at[al_idx, "Allocation_Status"] = ea_stat
                    new_df.at[al_idx, "Remarks"] = ea_rem.strip()
                    persist("Asset Allocation", new_df)
                    if auto_sync_al_edit:
                        sync_asset_from_allocation(str(cur_al["Asset_ID"]), ea_stat, ea_dept, ea_assign.strip(), ea_loc.strip())
                    st.success(f"Allocation '{chosen_alid}' updated!")
                    st.rerun()

                if b2.form_submit_button("Delete Allocation"):
                    persist("Asset Allocation", allocations.drop(index=al_idx))
                    st.success(f"Allocation '{chosen_alid}' deleted.")
                    st.rerun()
        else:
            st.info("No allocation records to edit.")


# ----------------------------- Page 5: Reports & Analytics -----------------------------
elif page == "Reports & Analytics":
    st.subheader("Interactive Resource Analytics (Plotly + Matplotlib)")

    if assets.empty:
        st.info("Add equipment records to generate analytics.")
    else:
        left, right = st.columns(2)
        with left:
            metric = st.selectbox("Choose Metric", ["Asset count", "Purchase expenditure (₹)"])
        with right:
            group = st.selectbox("Group Results By", ["Department", "Category", "Brand", "Condition", "Status", "Location"])

        work = assets.copy()
        work[group] = work[group].replace("", "Unspecified")
        if metric == "Asset count":
            result = work.groupby(group, dropna=False).size().reset_index(name="Value")
        else:
            work["Purchase_Cost"] = work["Purchase_Cost"].apply(clean_num)
            result = work.groupby(group, dropna=False)["Purchase_Cost"].sum().reset_index(name="Value")

        result = result.sort_values("Value", ascending=False)
        st.plotly_chart(
            px.bar(result, x=group, y="Value", color=group, text_auto=True, title=f"{metric} by {group}"),
            width="stretch",
        )

        p1, p2 = st.columns(2)
        with p1:
            st.subheader("Equipment Age Distribution")
            dates = pd.to_datetime(assets["Purchase_Date"], errors="coerce")
            ages = ((pd.Timestamp.today() - dates).dt.days / 365.25).dropna()
            if not ages.empty:
                age_df = pd.DataFrame({"Age (years)": ages.round(2)})
                st.plotly_chart(px.histogram(age_df, x="Age (years)", nbins=10, color_discrete_sequence=["#2563eb"]), width="stretch")
            else:
                st.info("No valid purchase dates available.")

        with p2:
            st.subheader("Warranty Coverage Status")
            expiry = pd.to_datetime(assets["Warranty_Expiry"], errors="coerce")
            today_ts = pd.Timestamp.today().normalize()
            warranty = pd.Series("Active", index=assets.index)
            warranty.loc[expiry.isna()] = "Unknown"
            warranty.loc[expiry < today_ts] = "Expired"
            warranty.loc[(expiry >= today_ts) & (expiry <= today_ts + pd.Timedelta(days=30))] = "Expiring in 30 days"
            warranty_df = warranty.value_counts().rename_axis("Warranty").reset_index(name="Assets")
            st.plotly_chart(
                px.pie(
                    warranty_df,
                    names="Warranty",
                    values="Assets",
                    hole=0.45,
                    color="Warranty",
                    color_discrete_map={
                        "Active": "#10b981",
                        "Expiring in 30 days": "#f59e0b",
                        "Expired": "#ef4444",
                        "Unknown": "#94a3b8",
                    },
                ),
                width="stretch",
            )

        st.divider()
        st.subheader("📊 Matplotlib Executive Visual Summary")
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 4.8), dpi=140)
        fig.patch.set_facecolor("#ffffff")

        # Left subplot: Stacked bar of Equipment Status by Department
        status_ct = pd.crosstab(
            assets["Department"].replace("", "Unassigned"),
            assets["Status"].replace("", "Unknown"),
        )
        palette = {
            "Available": "#10b981",
            "Allocated": "#2563eb",
            "Under Maintenance": "#f59e0b",
            "Retired": "#64748b",
            "Unknown": "#cbd5e1",
        }
        bar_colors = [palette.get(col, "#94a3b8") for col in status_ct.columns]
        status_ct.plot(kind="bar", stacked=True, ax=ax1, color=bar_colors, edgecolor="white")
        ax1.set_title("Equipment Status by Department", fontsize=11, fontweight="bold", color="#0f2a4a")
        ax1.set_xlabel("")
        ax1.set_ylabel("Number of Assets")
        ax1.tick_params(axis="x", rotation=25)
        ax1.grid(axis="y", linestyle="--", alpha=0.35)
        ax1.spines["top"].set_visible(False)
        ax1.spines["right"].set_visible(False)
        ax1.legend(title="Status", fontsize=8, title_fontsize=8)

        # Right subplot: Capital Value vs Maintenance Cost by Category
        cap_df = assets.copy()
        cap_df["Cap"] = cap_df["Purchase_Cost"].apply(clean_num) / 1000.0
        cat_cap = cap_df.groupby(cap_df["Category"].replace("", "Unspecified"))["Cap"].sum()

        if not maintenance.empty:
            m_join = maintenance.merge(assets[["Asset_ID", "Category"]], on="Asset_ID", how="left")
            m_join["Maint"] = m_join["Maintenance_Cost"].apply(clean_num) / 1000.0
            cat_maint = m_join.groupby(m_join["Category"].fillna("Unspecified"))["Maint"].sum()
        else:
            cat_maint = pd.Series(dtype=float)

        combined = pd.DataFrame({"Purchase Value (₹k)": cat_cap, "Maintenance Spend (₹k)": cat_maint}).fillna(0.0)
        combined = combined.sort_values("Purchase Value (₹k)", ascending=True)
        combined.plot(kind="barh", ax=ax2, color=["#1d4ed8", "#d97706"], edgecolor="white")
        ax2.set_title("Capital Value vs. Maintenance Spend by Category", fontsize=11, fontweight="bold", color="#0f2a4a")
        ax2.set_xlabel("Amount (₹ Thousands)")
        ax2.set_ylabel("")
        ax2.grid(axis="x", linestyle="--", alpha=0.35)
        ax2.spines["top"].set_visible(False)
        ax2.spines["right"].set_visible(False)
        ax2.legend(fontsize=8)

        plt.tight_layout()
        st.pyplot(fig, width="stretch")
        plt.close(fig)

        st.download_button(
            "⬇️ Download Grouped Analytics CSV",
            result.to_csv(index=False).encode("utf-8"),
            "christasset_analytics.csv",
            "text/csv",
        )


# ----------------------------- Page 6: Departments & Categories -----------------------------
elif page == "Departments & Categories":
    tab1, tab2 = st.tabs(["🏛️ Departments", "🗂️ Equipment Categories"])

    with tab1:
        st.subheader("Campus Department Directory")
        show_table(departments, height=300)

        with st.expander("➕ Add Department", expanded=False):
            with st.form("dept_add_form", clear_on_submit=True):
                c1, c2 = st.columns(2)
                with c1:
                    d_id_in = st.text_input("Department ID (leave blank for auto ID)", placeholder="e.g. DPT-07")
                    d_name = st.text_input("Department Name *")
                    d_block = st.text_input("Campus Block *", placeholder="e.g. Central Block")
                with c2:
                    d_floor = st.text_input("Floor", placeholder="e.g. 2nd Floor")
                    d_contact = st.text_input("Contact Person / Role")
                    d_email = st.text_input("Contact Email", placeholder="dept@christuniversity.in")

                if st.form_submit_button("Save Department", type="primary"):
                    final_did = d_id_in.strip() or next_id(departments, "Department Details")
                    if not d_name.strip() or not d_block.strip():
                        st.error("Department Name and Campus Block are required.")
                    elif not departments.empty and final_did in departments["Department_ID"].astype(str).values:
                        st.error(f"Department ID '{final_did}' already exists.")
                    else:
                        row = {
                            "Department_ID": final_did,
                            "Department_Name": d_name.strip(),
                            "Block": d_block.strip(),
                            "Floor": d_floor.strip(),
                            "Department_Contact": d_contact.strip(),
                            "Contact_Email": d_email.strip(),
                        }
                        persist("Department Details", pd.concat([departments, pd.DataFrame([row])], ignore_index=True))
                        st.success(f"Department '{d_name.strip()}' saved!")
                        st.rerun()

        with st.expander("✏️ Update or Delete Department", expanded=False):
            if not departments.empty:
                d_opts = [f"{r['Department_ID']} — {r['Department_Name']}" for _, r in departments.iterrows()]
                chosen_d = st.selectbox("Select Department", d_opts, key="edit_dept_sel")
                chosen_did = chosen_d.split(" — ", 1)[0].strip()
                d_idx = departments.index[departments["Department_ID"].astype(str) == chosen_did][0]
                cur_d = departments.loc[d_idx]

                with st.form("dept_edit_form"):
                    c1, c2 = st.columns(2)
                    with c1:
                        st.text_input("Department ID", value=str(cur_d["Department_ID"]), disabled=True)
                        ed_name = st.text_input("Department Name", value=str(cur_d["Department_Name"]))
                        ed_block = st.text_input("Campus Block", value=str(cur_d["Block"]))
                    with c2:
                        ed_floor = st.text_input("Floor", value=str(cur_d["Floor"]))
                        ed_contact = st.text_input("Contact Person", value=str(cur_d["Department_Contact"]))
                        ed_email = st.text_input("Contact Email", value=str(cur_d["Contact_Email"]))
                    b1, b2 = st.columns(2)
                    if b1.form_submit_button("Update Department", type="primary"):
                        if not ed_name.strip() or not ed_block.strip():
                            st.error("Department Name and Block are required.")
                        else:
                            new_df = departments.copy()
                            new_df.at[d_idx, "Department_Name"] = ed_name.strip()
                            new_df.at[d_idx, "Block"] = ed_block.strip()
                            new_df.at[d_idx, "Floor"] = ed_floor.strip()
                            new_df.at[d_idx, "Department_Contact"] = ed_contact.strip()
                            new_df.at[d_idx, "Contact_Email"] = ed_email.strip()
                            persist("Department Details", new_df)
                            st.success(f"Department '{chosen_did}' updated!")
                            st.rerun()
                    if b2.form_submit_button("Delete Department"):
                        persist("Department Details", departments.drop(index=d_idx))
                        st.success(f"Department '{chosen_did}' deleted.")
                        st.rerun()

    with tab2:
        st.subheader("Equipment Categories")
        show_table(categories, height=300)

        with st.expander("➕ Add Category", expanded=False):
            with st.form("cat_add_form", clear_on_submit=True):
                c1, c2 = st.columns(2)
                with c1:
                    c_id_in = st.text_input("Category ID (leave blank for auto ID)", placeholder="e.g. CAT-09")
                    c_name = st.text_input("Category Name *")
                with c2:
                    c_desc = st.text_input("Description")
                    c_period = st.number_input("Default Maintenance Period (days)", min_value=30, max_value=730, value=180, step=30)

                if st.form_submit_button("Save Category", type="primary"):
                    final_cid = c_id_in.strip() or next_id(categories, "Categories")
                    if not c_name.strip():
                        st.error("Category Name is required.")
                    elif not categories.empty and final_cid in categories["Category_ID"].astype(str).values:
                        st.error(f"Category ID '{final_cid}' already exists.")
                    else:
                        row = {
                            "Category_ID": final_cid,
                            "Category_Name": c_name.strip(),
                            "Description": c_desc.strip(),
                            "Default_Maintenance_Period": str(int(c_period)),
                        }
                        persist("Categories", pd.concat([categories, pd.DataFrame([row])], ignore_index=True))
                        st.success(f"Category '{c_name.strip()}' saved!")
                        st.rerun()

        with st.expander("✏️ Update or Delete Category", expanded=False):
            if not categories.empty:
                c_opts = [f"{r['Category_ID']} — {r['Category_Name']}" for _, r in categories.iterrows()]
                chosen_c = st.selectbox("Select Category", c_opts, key="edit_cat_sel")
                chosen_cid = chosen_c.split(" — ", 1)[0].strip()
                c_idx = categories.index[categories["Category_ID"].astype(str) == chosen_cid][0]
                cur_c = categories.loc[c_idx]

                with st.form("cat_edit_form"):
                    c1, c2 = st.columns(2)
                    with c1:
                        st.text_input("Category ID", value=str(cur_c["Category_ID"]), disabled=True)
                        ec_name = st.text_input("Category Name", value=str(cur_c["Category_Name"]))
                    with c2:
                        ec_desc = st.text_input("Description", value=str(cur_c["Description"]))
                        ec_period = st.number_input(
                            "Default Maintenance Period (days)",
                            min_value=30,
                            max_value=730,
                            value=max(30, int(clean_num(cur_c["Default_Maintenance_Period"]) or 180)),
                            step=30,
                        )
                    b1, b2 = st.columns(2)
                    if b1.form_submit_button("Update Category", type="primary"):
                        if not ec_name.strip():
                            st.error("Category Name is required.")
                        else:
                            new_df = categories.copy()
                            new_df.at[c_idx, "Category_Name"] = ec_name.strip()
                            new_df.at[c_idx, "Description"] = ec_desc.strip()
                            new_df.at[c_idx, "Default_Maintenance_Period"] = str(int(ec_period))
                            persist("Categories", new_df)
                            st.success(f"Category '{chosen_cid}' updated!")
                            st.rerun()
                    if b2.form_submit_button("Delete Category"):
                        persist("Categories", categories.drop(index=c_idx))
                        st.success(f"Category '{chosen_cid}' deleted.")
                        st.rerun()

st.divider()
st.caption("ChristAsset • CHRIST University Smart Campus Equipment & Resource Management Dashboard • Powered by Python, Streamlit & Google Sheets.")
