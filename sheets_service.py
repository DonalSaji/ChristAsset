"""Google Sheets data-access and sample-data service for ChristAsset."""

from __future__ import annotations

from datetime import date, timedelta
import re
from typing import Dict, List, Tuple

import gspread
from google.oauth2.service_account import Credentials
import pandas as pd
import streamlit as st

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

SHEETS: Dict[str, List[str]] = {
    "Equipment Inventory": [
        "Asset_ID",
        "Asset_Name",
        "Category",
        "Brand",
        "Model",
        "Serial_Number",
        "Department",
        "Location",
        "Purchase_Date",
        "Purchase_Cost",
        "Warranty_Expiry",
        "Condition",
        "Status",
        "Assigned_To",
        "Last_Updated",
    ],
    "Maintenance Records": [
        "Maintenance_ID",
        "Asset_ID",
        "Maintenance_Type",
        "Issue_Description",
        "Reported_Date",
        "Maintenance_Date",
        "Technician",
        "Maintenance_Cost",
        "Maintenance_Status",
        "Next_Service_Date",
        "Remarks",
    ],
    "Asset Allocation": [
        "Allocation_ID",
        "Asset_ID",
        "Department",
        "Assigned_To",
        "Allocation_Location",
        "Allocation_Date",
        "Expected_Return_Date",
        "Actual_Return_Date",
        "Allocation_Status",
        "Remarks",
    ],
    "Department Details": [
        "Department_ID",
        "Department_Name",
        "Block",
        "Floor",
        "Department_Contact",
        "Contact_Email",
    ],
    "Categories": [
        "Category_ID",
        "Category_Name",
        "Description",
        "Default_Maintenance_Period",
    ],
}

ID_PREFIXES: Dict[str, str] = {
    "Equipment Inventory": "CA",
    "Maintenance Records": "MR",
    "Asset Allocation": "AL",
    "Department Details": "DPT",
    "Categories": "CAT",
}


def build_sample_rows() -> Dict[str, List[List[str]]]:
    """Generate realistic CHRIST University campus sample records relative to today."""
    today = date.today()

    def d(offset_days: int) -> str:
        return (today + timedelta(days=offset_days)).isoformat()

    return {
        "Equipment Inventory": [
            ["CA-001", "Desktop Computer", "Computers", "Dell", "OptiPlex 7010", "CU-DEL-1001", "Computer Science", "Central Block / Lab 1", d(-720), "54000", d(375), "Good", "Allocated", "CS Lab 1", d(-12)],
            ["CA-002", "Laptop", "Laptops", "HP", "ProBook 440 G10", "CU-HP-2002", "Management", "Block II / Room 204", d(-540), "68000", d(555), "Good", "Available", "", d(-10)],
            ["CA-003", "Laser Printer", "Printers", "HP", "LaserJet Pro M404dn", "CU-PRN-3003", "Commerce", "Block B / Office 2", d(-1080), "22500", d(15), "Fair", "Under Maintenance", "", d(-3)],
            ["CA-004", "Smart Projector", "Projectors", "Epson", "EB-X06", "CU-EPS-4004", "Computer Science", "Central Block / Seminar Hall", d(-620), "44000", d(475), "Good", "Allocated", "AV Coordinator", d(-20)],
            ["CA-005", "Managed Network Switch", "Networking", "Cisco", "Catalyst CBS250", "CU-CSC-5005", "Computer Science", "R&D Block / Server Room", d(-1180), "38000", d(-85), "Damaged", "Under Maintenance", "", d(-5)],
            ["CA-006", "Laptop", "Laptops", "Lenovo", "ThinkPad E14", "CU-LEN-6006", "Commerce", "Block B / Room 110", d(-210), "62500", d(885), "New", "Available", "", d(-8)],
            ["CA-007", "Desktop Workstation", "Computers", "Dell", "OptiPlex 7090", "CU-DEL-7007", "Management", "Central Block / Lab 2", d(-890), "58000", d(205), "Fair", "Allocated", "Analytics Lab", d(-14)],
            ["CA-008", "Studio DSLR Camera", "Audio-Visual", "Canon", "EOS 90D", "CU-CAN-8008", "Media Studies", "Block I / Studio 2", d(-450), "94000", d(280), "Good", "Allocated", "Media Lab", d(-6)],
            ["CA-009", "Biometric Attendance Scanner", "Security & IoT", "eSSL", "X990", "CU-ESS-9009", "Psychology", "Central Block / Room 412", d(-960), "16500", d(-25), "Fair", "Available", "", d(-15)],
            ["CA-010", "Interactive Smart Board", "Projectors", "ViewSonic", "ViewBoard IFP65", "CU-VWS-1010", "Computer Science", "R&D Block / Room 302", d(-300), "135000", d(795), "New", "Allocated", "Smart Classroom 302", d(-2)],
            ["CA-011", "UPS Backup Unit", "Networking", "APC", "Smart-UPS 2200VA", "CU-APC-1011", "Library", "Central Block / Ground Floor", d(-1350), "29000", d(-255), "Damaged", "Retired", "", d(-30)],
            ["CA-012", "Multifunction Copier", "Printers", "Canon", "imageRUNNER 2425", "CU-CAN-1012", "Management", "Block II / Staff Room", d(-400), "86000", d(22), "Good", "Allocated", "MBA Office", d(-9)],
        ],
        "Maintenance Records": [
            ["MR-001", "CA-003", "Repair", "Paper feed roller jam during exam print batch", d(-18), d(-14), "Campus Tech Support", "1850", "In Progress", d(12), "Replacement pickup roller ordered"],
            ["MR-002", "CA-005", "Inspection", "Port 8-12 link drop on R&D server rack", d(-12), "", "IT Network Team", "0", "Pending", d(-2), "Overdue inspection; temporary switch active"],
            ["MR-003", "CA-001", "Servicing", "Half-yearly thermal paste & dust servicing", d(-120), d(-118), "Campus Tech Support", "900", "Completed", d(62), "Operating temperatures normal"],
            ["MR-004", "CA-004", "Inspection", "Lamp hours check & lens alignment", d(-85), d(-84), "AV Maintenance Team", "650", "Completed", d(18), "Lamp at 62% life; due for checkup soon"],
            ["MR-005", "CA-012", "Servicing", "Toner drum replacement & calibration", d(-45), d(-44), "Canon Authorized Vendor", "4200", "Completed", d(46), "Print quality verified"],
            ["MR-006", "CA-007", "Repair", "SSD health warning and OS re-imaging", d(-60), d(-58), "Campus Tech Support", "3400", "Completed", d(122), "Upgraded to 512GB NVMe SSD"],
            ["MR-007", "CA-011", "Inspection", "Battery cell swelling & inverter fault", d(-35), d(-32), "Electrical Team", "500", "Completed", "", "Marked for decommission / e-waste disposal"],
        ],
        "Asset Allocation": [
            ["AL-001", "CA-001", "Computer Science", "CS Lab 1", "Central Block / Lab 1", d(-320), d(180), "", "Active", "Assigned for MCA programming lab"],
            ["AL-002", "CA-004", "Computer Science", "AV Coordinator", "Central Block / Seminar Hall", d(-240), d(120), "", "Active", "Installed for departmental seminars"],
            ["AL-003", "CA-007", "Management", "Analytics Lab", "Central Block / Lab 2", d(-190), d(-10), "", "Active", "Semester extension requested (overdue return)"],
            ["AL-004", "CA-008", "Media Studies", "Media Lab", "Block I / Studio 2", d(-90), d(90), "", "Active", "Issued for documentary workshop"],
            ["AL-005", "CA-010", "Computer Science", "Smart Classroom 302", "R&D Block / Room 302", d(-150), d(215), "", "Active", "Mounted interactive panel"],
            ["AL-006", "CA-012", "Management", "MBA Office", "Block II / Staff Room", d(-280), d(85), "", "Active", "Shared departmental copier"],
            ["AL-007", "CA-002", "Management", "Dr. Menon", "Block II / Room 204", d(-160), d(-30), d(-28), "Returned", "Returned after accreditation audit"],
        ],
        "Department Details": [
            ["DPT-01", "Computer Science", "Central Block", "2nd Floor", "Lab Coordinator", "cs@christuniversity.in"],
            ["DPT-02", "Management", "Block II", "1st Floor", "Department Office", "management@christuniversity.in"],
            ["DPT-03", "Commerce", "Block B", "1st Floor", "Department Office", "commerce@christuniversity.in"],
            ["DPT-04", "Media Studies", "Block I", "2nd Floor", "Studio In-Charge", "media@christuniversity.in"],
            ["DPT-05", "Psychology", "Central Block", "4th Floor", "Lab Assistant", "psychology@christuniversity.in"],
            ["DPT-06", "Library", "Central Block", "Ground Floor", "Chief Librarian", "library@christuniversity.in"],
        ],
        "Categories": [
            ["CAT-01", "Computers", "Desktop computers and lab workstations", "180"],
            ["CAT-02", "Laptops", "Portable faculty and lab laptops", "180"],
            ["CAT-03", "Printers", "Laser printers, scanners and copiers", "90"],
            ["CAT-04", "Projectors", "Classroom projectors and smart boards", "180"],
            ["CAT-05", "Networking", "Switches, routers, access points and UPS", "180"],
            ["CAT-06", "Audio-Visual", "Cameras, microphones and studio gear", "120"],
            ["CAT-07", "Security & IoT", "Biometric devices and campus sensors", "180"],
            ["CAT-08", "Others", "Miscellaneous campus equipment", "180"],
        ],
    }


def demo_data() -> Dict[str, pd.DataFrame]:
    """Return a fresh dictionary of sample DataFrames for Demo mode."""
    sample = build_sample_rows()
    return {name: pd.DataFrame(rows, columns=SHEETS[name]) for name, rows in sample.items()}


def has_gsheet_secrets() -> bool:
    """Return True if Google Sheets service account secrets are configured."""
    try:
        return "gcp_service_account" in st.secrets and "spreadsheet_id" in st.secrets
    except Exception:
        return False


def get_gsheet_client() -> gspread.Client:
    """Authorize and return a gspread client from Streamlit secrets."""
    if not has_gsheet_secrets():
        raise RuntimeError(
            "Google Sheets credentials are not configured in .streamlit/secrets.toml."
        )
    info = dict(st.secrets["gcp_service_account"])
    creds = Credentials.from_service_account_info(info, scopes=SCOPES)
    return gspread.authorize(creds)


def get_spreadsheet() -> gspread.Spreadsheet:
    """Open the configured Google Spreadsheet."""
    client = get_gsheet_client()
    return client.open_by_key(st.secrets["spreadsheet_id"])


def get_spreadsheet_meta() -> Tuple[str, str]:
    """Return (spreadsheet_title, spreadsheet_url)."""
    ss = get_spreadsheet()
    return ss.title, ss.url


def _ensure_worksheet(ss: gspread.Spreadsheet, name: str, columns: List[str]) -> gspread.Worksheet:
    """Fetch a worksheet or create it with headers; write headers if row 1 is empty."""
    try:
        ws = ss.worksheet(name)
    except gspread.WorksheetNotFound:
        ws = ss.add_worksheet(title=name, rows=1000, cols=max(20, len(columns)))
        ws.update(values=[columns], range_name="A1", value_input_option="USER_ENTERED")
        return ws

    existing = ws.get_all_values()
    if not existing or not any(str(cell).strip() for cell in existing[0]):
        ws.update(values=[columns], range_name="A1", value_input_option="USER_ENTERED")
    return ws


def _records_to_df(rows: List[List[str]], columns: List[str]) -> pd.DataFrame:
    """Convert raw worksheet rows (including header row) into a normalized DataFrame."""
    if not rows or len(rows) <= 1:
        return pd.DataFrame(columns=columns)

    raw_headers = [str(h).strip() for h in rows[0]]
    body = rows[1:]
    # Pad or trim each row to match header length
    header_len = len(raw_headers)
    normalized_body = []
    for r in body:
        if not any(str(cell).strip() for cell in r):
            continue
        padded = list(r) + [""] * max(0, header_len - len(r))
        normalized_body.append(padded[:header_len])

    if not normalized_body:
        return pd.DataFrame(columns=columns)

    df = pd.DataFrame(normalized_body, columns=raw_headers)
    for col in columns:
        if col not in df.columns:
            df[col] = ""
    return df[columns].fillna("").astype(str)


def load_google_sheets() -> Tuple[Dict[str, pd.DataFrame], str, str]:
    """Load all 5 worksheets from Google Sheets, ensuring headers exist."""
    ss = get_spreadsheet()
    data: Dict[str, pd.DataFrame] = {}
    for name, columns in SHEETS.items():
        ws = _ensure_worksheet(ss, name, columns)
        raw_rows = ws.get_all_values()
        data[name] = _records_to_df(raw_rows, columns)
    return data, ss.title, ss.url


def save_google_sheet(sheet_name: str, df: pd.DataFrame) -> None:
    """Overwrite a worksheet with the given DataFrame's headers and rows."""
    columns = SHEETS[sheet_name]
    ss = get_spreadsheet()
    ws = _ensure_worksheet(ss, sheet_name, columns)

    clean_df = df.copy()
    for col in columns:
        if col not in clean_df.columns:
            clean_df[col] = ""
    clean_df = clean_df[columns].fillna("").astype(str)

    values = [columns] + clean_df.values.tolist()
    ws.clear()
    ws.update(values=values, range_name="A1", value_input_option="USER_ENTERED")


def seed_google_sheets(overwrite: bool = False) -> Dict[str, int]:
    """Populate Google Sheets tabs with sample CHRIST University data.

    By default, only empty tabs (0 data rows) are populated so existing live
    data is never accidentally overwritten.
    """
    ss = get_spreadsheet()
    sample = build_sample_rows()
    seeded_counts: Dict[str, int] = {}

    for name, columns in SHEETS.items():
        ws = _ensure_worksheet(ss, name, columns)
        raw_rows = ws.get_all_values()
        current_df = _records_to_df(raw_rows, columns)
        if overwrite or current_df.empty:
            rows = sample[name]
            values = [columns] + rows
            ws.clear()
            ws.update(values=values, range_name="A1", value_input_option="USER_ENTERED")
            seeded_counts[name] = len(rows)
        else:
            seeded_counts[name] = 0
    return seeded_counts


def next_id(df: pd.DataFrame, sheet_name: str) -> str:
    """Generate the next sequential ID (e.g. CA-013) without colliding after deletions."""
    prefix = ID_PREFIXES[sheet_name]
    id_col = SHEETS[sheet_name][0]
    max_num = 0
    if id_col in df.columns and not df.empty:
        pattern = re.compile(rf"^{re.escape(prefix)}-(\d+)$")
        for val in df[id_col].astype(str):
            match = pattern.match(val.strip())
            if match:
                max_num = max(max_num, int(match.group(1)))
    pad = 2 if prefix in {"DPT", "CAT"} else 3
    return f"{prefix}-{max_num + 1:0{pad}d}"
