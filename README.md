# Realtor Lead Management Agent

An automated system for managing real estate leads through Vapi voice calls with Google Calendar scheduling and Google Sheets CRM integration.

## Overview

This project provides a complete solution for realtors to automate lead outreach and appointment scheduling. It integrates:

- **Vapi AI Voice Calls**: Automated outbound calls to leads
- **Google Calendar**: Intelligent appointment scheduling with business hours and buffer management
- **Google Sheets**: Simple CRM for lead tracking and management
- **MCP Server**: Model Context Protocol server providing calendar and meeting tools to AI assistants

## Features

- Automated outbound calling to leads via Vapi
- Intelligent calendar availability checking with timezone support
- Business hours enforcement (default 9 AM - 5 PM)
- Buffer time management around existing appointments
- Lead deduplication (matches by phone or email)
- OAuth2-based Google Calendar and Sheets integration
- Real-time meeting booking with conflict prevention

## Repository Structure

```
realtor-lead-management-agent/
├── src/                          # Source code
│   ├── realtor-agent.py         # Main lead management script
│   └── vapi-mcp.py              # MCP server for calendar tools
├── examples/                     # Example configuration files
│   ├── .env.example             # Environment variables template
│   ├── credentials.json.example # OAuth2 credentials template
│   └── service-account.json.example # Service account template
├── docs/                         # Documentation
│   └── SETUP_GUIDE.md           # Quick setup guide
├── run.sh                        # Startup script
├── requirements.txt              # Python dependencies
└── README.md                     # This file
```

## Architecture

- **src/realtor-agent.py**: Main script that manages leads and initiates Vapi calls
- **src/vapi-mcp.py**: MCP server providing calendar tools to AI assistants via Vapi
- **run.sh**: Startup script that launches all services and ngrok tunnel

## Prerequisites

- Python 3.9 or higher
- [Conda](https://docs.conda.io/en/latest/) (for environment management)
- [ngrok](https://ngrok.com/) account (for exposing MCP server)
- Google Cloud Platform account with:
  - Calendar API enabled
  - Sheets API enabled
- [Vapi](https://vapi.ai/) account

## Setup Instructions

### 1. Clone the Repository

```bash
git clone <your-repo-url>
cd realtor-lead-management-agent
```

### 2. Create Conda Environment

```bash
conda create -n call python=3.9
conda activate call
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

Or install manually:
```bash
pip install google-auth-oauthlib google-auth google-api-python-client python-dotenv requests fastmcp python-dateutil
```

For Python < 3.9, also install:
```bash
pip install backports.zoneinfo
```

### 4. Google Cloud Setup

#### A. Create a Google Cloud Project

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project or select existing one
3. Enable the Google Calendar API and Google Sheets API

#### B. Create OAuth2 Credentials (for Sheets access)

1. Go to APIs & Services > Credentials
2. Click "Create Credentials" > "OAuth client ID"
3. Choose "Desktop app" as application type
4. Download the credentials JSON file
5. Save it as `credentials.json` in the project root

#### C. Create Service Account (for Calendar access)

1. Go to APIs & Services > Credentials
2. Click "Create Credentials" > "Service Account"
3. Fill in service account details and create
4. Click on the created service account
5. Go to "Keys" tab > "Add Key" > "Create new key" > JSON
6. Download and save as `service-account.json`
7. **Important**: Enable domain-wide delegation for the service account
8. Share your Google Calendar with the service account email

Alternatively, copy the example templates and fill in your values:
```bash
cp examples/credentials.json.example credentials.json
cp examples/service-account.json.example service-account.json
# Edit both files with your actual credentials
```

### 5. Configure Environment Variables

Copy the example environment file and configure it:

```bash
cp examples/.env.example .env
```

Edit `.env` and fill in your values:

```bash
# Vapi Configuration
VAPI_API_KEY=your_vapi_api_key_here
VAPI_ASSISTANT_ID=your_assistant_id_here
VAPI_PHONE_NUMBER_ID=your_phone_number_id_here

# Google Sheets Configuration
LEADS_SPREADSHEET_ID=your_spreadsheet_id_here
LEADS_SHEET_NAME=Sheet1

# Google Calendar Configuration
DELEGATED_USER_EMAIL=your-email@example.com
DEFAULT_CALENDAR_ID=primary
DEFAULT_TIMEZONE=America/Chicago

# Business Hours (HH:MM format)
BUSINESS_START=09:00
BUSINESS_END=17:00

# Realtor Contact Information
REALTOR_PHONE_NUMBER=+1234567890
```

### 6. Set Up Google Sheets

Create a Google Sheets spreadsheet with the following structure:

| Customer ID | Name | Phone | Email |
|-------------|------|-------|-------|
| (UUID) | John Doe | +1234567890 | john@example.com |

- Row 1: Headers
- Column A: Customer ID (auto-generated UUID)
- Column B: Name
- Column C: Phone (E.164 format recommended)
- Column D: Email

Share this spreadsheet with the email from your `credentials.json` OAuth client.

### 7. Vapi Configuration

1. Create a Vapi account at [vapi.ai](https://vapi.ai/)
2. Create an assistant and note the Assistant ID
3. Get a phone number and note the Phone Number ID
4. Get your API key from the dashboard
5. Configure your Vapi assistant to use the MCP server URL (provided by ngrok)

## Running the Application

### Start All Services

The `run.sh` script starts all required services:

```bash
./run.sh
```

This will:
1. Activate the conda environment
2. Start the MCP server on port 8000
3. Start ngrok tunnel to expose the MCP server
4. Run the realtor agent script

### Running Components Individually

**MCP Server only:**
```bash
python src/vapi-mcp.py
```

**Lead agent only:**
```bash
python src/realtor-agent.py
```

## Configuration Options

### Business Hours

Adjust business hours in `.env`:
```bash
BUSINESS_START=09:00  # 9 AM
BUSINESS_END=17:00    # 5 PM
```

### Timezone

Change the timezone in `.env`:
```bash
DEFAULT_TIMEZONE=America/New_York
```

See [IANA timezone database](https://en.wikipedia.org/wiki/List_of_tz_database_time_zones) for valid timezone names.

### Buffer Time

The default buffer around appointments is 15 minutes. This can be adjusted when calling the tools:
```python
check_availability(..., buffer_minutes=30)
```

## MCP Tools

The MCP server provides the following tools to AI assistants:

### 1. check_availability

Checks if a time slot is available on the calendar.

**Parameters:**
- `start_iso`: Start time (ISO 8601 format)
- `end_iso`: End time (ISO 8601 format)
- `calendar_id`: Calendar to check (default: "primary")
- `timezone_name`: Timezone for business hours (default: "America/Chicago")
- `business_start`: Business open time (default: "09:00")
- `business_end`: Business close time (default: "17:00")
- `buffer_minutes`: Buffer around events (default: 15)

### 2. book_meeting_if_available

Books a meeting only if the time slot is available.

**Parameters:**
- Same as `check_availability`, plus:
- `summary`: Event title
- `description`: Event description
- `attendee_email`: Email to invite

## How It Works

1. **Lead Processing**: The `realtor-agent.py` script reads lead information (name, phone, email)
2. **Lead Management**: Checks Google Sheets for existing leads by phone/email
3. **UUID Assignment**: Creates or retrieves a unique customer ID for the lead
4. **Vapi Call Initiation**: Starts an outbound call via Vapi with customer metadata
5. **AI Interaction**: The Vapi assistant uses MCP tools to check availability and book meetings
6. **Calendar Integration**: Meetings are automatically created in Google Calendar with proper timezone handling

## Customization

### Modifying Lead Source

Edit `src/realtor-agent.py` to read leads from your preferred source:

```python
# Example: Read from CSV
import csv
with open('leads.csv', 'r') as f:
    reader = csv.DictReader(f)
    for row in reader:
        customer_id = get_or_create_lead(
            name=row['name'],
            phone=row['phone'],
            email=row['email']
        )
        start_vapi_call(row['name'], row['phone'], customer_id)
```

### Customizing Call Behavior

Modify the Vapi assistant configuration in your Vapi dashboard to change:
- Call scripts and conversation flow
- Voice and personality
- Tool usage and automation rules

## Troubleshooting

### OAuth2 Authentication Issues

If you see authentication errors:
1. Delete `token.json`
2. Run the script again
3. Complete the OAuth flow in your browser

### Calendar Access Issues

If the service account can't access the calendar:
1. Verify the calendar is shared with the service account email
2. Check that domain-wide delegation is enabled
3. Ensure Calendar API is enabled in Google Cloud Console

### Vapi Connection Issues

If Vapi can't reach the MCP server:
1. Check that ngrok is running
2. Update the Vapi assistant with the correct ngrok URL
3. Verify the MCP server is running on port 8000

## Security Notes

- Never commit `credentials.json`, `service-account.json`, `token.json`, or `.env` to version control
- Rotate API keys regularly
- Use environment variables for all sensitive data
- Restrict API key permissions to only what's needed
- Keep your ngrok tunnel URL private

## License

MIT License - feel free to use and modify for your needs.

## Contributing

Contributions are welcome! Please feel free to submit issues or pull requests.

## Support

For issues or questions, please open an issue on the GitHub repository.
