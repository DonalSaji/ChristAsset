
import streamlit as st
import gspread
from google.oauth2.service_account import Credentials

def get_gsheet_client():

    info = dict(st.secrets["gcp_service_account"])

    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive"
    ]

    creds = Credentials.from_service_account_info(
        info,
        scopes=scopes
    )

    return gspread.authorize(creds)


try:
    client = get_gsheet_client()

    spreadsheet = client.open_by_key(
        st.secrets["spreadsheet_id"]
    )

    print("Google Sheets connected successfully!")
    print("Spreadsheet:", spreadsheet.title)

    worksheet = spreadsheet.worksheet("Equipment Inventory")

    records = worksheet.get_all_records()

    print("Total equipment records:", len(records))

except Exception as e:
    print("Connection failed:", e)
