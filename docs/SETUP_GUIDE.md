# Quick Setup Guide

This is a condensed setup guide. For detailed instructions, see [README.md](README.md).

## Quick Start Checklist

- [ ] Python 3.9+ and Conda installed
- [ ] ngrok installed and account created
- [ ] Google Cloud project created
- [ ] Vapi account created

## 5-Minute Setup

### 1. Environment Setup
```bash
conda create -n call python=3.9
conda activate call
pip install -r requirements.txt
```

### 2. Google Cloud Credentials

**OAuth2 for Sheets:**
1. GCP Console → APIs & Services → Credentials
2. Create OAuth client ID → Desktop app
3. Download → Save as `credentials.json`

**Service Account for Calendar:**
1. GCP Console → APIs & Services → Credentials
2. Create Service Account → Create Key (JSON)
3. Download → Save as `service-account.json`
4. Share your calendar with the service account email

### 3. Environment Variables
```bash
cp examples/.env.example .env
# Edit .env with your actual values
```

**Required values:**
- `VAPI_API_KEY` - From Vapi dashboard
- `VAPI_ASSISTANT_ID` - From Vapi assistant
- `VAPI_PHONE_NUMBER_ID` - From Vapi phone number
- `LEADS_SPREADSHEET_ID` - From Google Sheets URL
- `DELEGATED_USER_EMAIL` - Your Google email

### 4. Google Sheets Setup

Create a spreadsheet with headers:
```
| Customer ID | Name | Phone | Email |
```

Copy the spreadsheet ID from the URL and add to `.env`

### 5. Run
```bash
./run.sh
```

## What Gets Started

1. MCP server on port 8000
2. ngrok tunnel (copy the URL for Vapi)
3. Lead calling agent

## Troubleshooting

**"VAPI_API_KEY not found"**
→ Copy `examples/.env.example` to `.env` and fill in values

**Calendar access denied**
→ Share calendar with service account email

**Import errors**
→ `conda activate call && pip install -r requirements.txt`

## Next Steps

1. Configure your Vapi assistant with the ngrok URL
2. Update lead data in `src/realtor-agent.py`
3. Test with a single lead first
4. Scale up to batch processing

For detailed documentation, see [README.md](README.md)
