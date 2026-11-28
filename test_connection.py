"""Quick CLI verification script for Google Sheets connectivity and worksheet counts."""

from sheets_service import SHEETS, load_google_sheets


def main() -> None:
    try:
        data, title, url = load_google_sheets()
        print("Google Sheets connected successfully!")
        print(f"Spreadsheet: {title}")
        print(f"URL: {url}")
        for name in SHEETS:
            print(f"  - {name}: {len(data[name])} records")
    except Exception as exc:
        print("Connection failed:", exc)


if __name__ == "__main__":
    main()
