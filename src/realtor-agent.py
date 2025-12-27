import os
import uuid
import requests

from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

from dotenv import load_dotenv
load_dotenv()

# ---------- CONFIG ----------

# VAPI Configuration
VAPI_API_KEY = os.getenv("VAPI_API_KEY")
if not VAPI_API_KEY:
    raise ValueError("VAPI_API_KEY environment variable is required")

VAPI_ASSISTANT_ID = os.getenv("VAPI_ASSISTANT_ID")
if not VAPI_ASSISTANT_ID:
    raise ValueError("VAPI_ASSISTANT_ID environment variable is required")

VAPI_PHONE_NUMBER_ID = os.getenv("VAPI_PHONE_NUMBER_ID")
if not VAPI_PHONE_NUMBER_ID:
    raise ValueError("VAPI_PHONE_NUMBER_ID environment variable is required")

VAPI_CALL_URL = "https://api.vapi.ai/call"

# Google Sheets config
LEADS_SPREADSHEET_ID = os.getenv("LEADS_SPREADSHEET_ID")
if not LEADS_SPREADSHEET_ID:
    raise ValueError("LEADS_SPREADSHEET_ID environment variable is required")

LEADS_SHEET_NAME = os.getenv("LEADS_SHEET_NAME", "Sheet1")

# OAuth2 files
CREDENTIALS_FILE = os.getenv("CREDENTIALS_FILE", "credentials.json")
TOKEN_FILE = os.getenv("TOKEN_FILE", "token.json")

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]


# ---------- GOOGLE SHEETS HELPERS ----------

def get_sheets_service():
    """
    Create a Sheets API client using OAuth2 (no service account keys).
    On first run, this will open a browser window to authorize access and
    create token.json. On subsequent runs, it will reuse token.json.
    """
    creds = None

    # Try to load existing token (user already authorized before)
    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)

    # If no valid credentials, run the OAuth flow
    if not creds or not creds.valid:
        flow = InstalledAppFlow.from_client_secrets_file(
            CREDENTIALS_FILE,
            SCOPES
        )
        creds = flow.run_local_server(port=0)

        # Save the credentials for the next run
        with open(TOKEN_FILE, "w") as token:
            token.write(creds.to_json())

    service = build("sheets", "v4", credentials=creds)
    return service


def get_or_create_lead(name: str, phone: str, email: str) -> str:
    """
    Looks for a lead by phone in the Leads sheet.
    If found, returns existing customer_id.
    If not found, creates a new lead and returns the new customer_id.

    Expected Leads sheet columns:
    A: Customer ID
    B: Name
    C: Phone
    D: Email
    """
    service = get_sheets_service()

    # Range to read from
    range_name = f"{LEADS_SHEET_NAME}!A2:D"

    # Get all leads
    result = service.spreadsheets().values().get(
        spreadsheetId=LEADS_SPREADSHEET_ID,
        range=range_name,
    ).execute()

    rows = result.get("values", [])

    for row in rows:
        # Expected format: [customer_id, name, phone, email]
        if len(row) < 4:
            continue

        existing_customer_id = row[0]
        existing_name = row[1]
        existing_phone = row[2]
        existing_email = row[3]

        # Normalize phone format (optional future improvement)
        if existing_phone == phone:
            # 👍 MATCH FOUND — REUSE customer ID
            print(f"Found existing lead {existing_name} with ID {existing_customer_id}")
            return existing_customer_id
        
        if existing_email == email:
            # 👍 MATCH FOUND — REUSE customer ID
            print(f"Found existing lead {existing_name} with ID {existing_customer_id}")
            return existing_customer_id

    # ❌ NOT FOUND — CREATE NEW LEAD
    customer_id = str(uuid.uuid4())
    print(f"No existing lead found. Creating new lead with ID {customer_id}")

    return customer_id


# ---------- VAPI CALL HELPER ----------

def start_vapi_call(name: str, phone: str, customer_id: str):
    """
    Start an outbound Vapi call for this lead, including customer_id and
    other dynamic variables for the assistant.
    """
    headers = {
        "Authorization": f"Bearer {VAPI_API_KEY}",
        "Content-Type": "application/json",
    }

    payload = {
        "customer": {
            "number": phone,
            "numberE164CheckEnabled": True,
            "name": name,
        },
        "assistantId": VAPI_ASSISTANT_ID,
        "phoneNumberId": VAPI_PHONE_NUMBER_ID,
        "name": f"Outbound call for {name or phone}",

        # ✅ This is for *your* tracking / webhooks / Sheets:
        "metadata": {
            "customer_id": customer_id
        },

        # ✅ This is what powers {{customer_id}}, {{name}}, {{phone}} in the prompt:
        "assistantOverrides": {
            "variableValues": {
                "customer_id": customer_id,
                "name": name,
                "phone": phone,
            }
        },
    }

    response = requests.post(VAPI_CALL_URL, json=payload, headers=headers)
    print("Status code:", response.status_code)

    try:
        print("Response JSON:", response.json())
    except Exception:
        print("Raw response text:", response.text)


# ---------- MAIN FLOW (example) ----------

if __name__ == "__main__":
    # Example lead - replace with your actual lead data
    # You can modify this to read from a CSV, API, or other data source
    lead_name = "John Doe"
    lead_phone = "+1234567890"
    lead_email = "john.doe@example.com"

    # 1) Get or create lead in Google Sheet & get customer_id
    customer_id = get_or_create_lead(
        name=lead_name,
        phone=lead_phone,
        email=lead_email,
    )

    # 2) Start Vapi call for this lead with customer_id in metadata
    start_vapi_call(
        name=lead_name,
        phone=lead_phone,
        customer_id=customer_id,
    )
