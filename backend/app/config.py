import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
UPLOAD_DIR = BASE_DIR / "uploads"
OUTPUT_DIR = BASE_DIR / "outputs"
CACHE_DIR = BASE_DIR / "cache"

UPLOAD_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)
CACHE_DIR.mkdir(exist_ok=True)

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o")

MAX_AI_CALLS = 3
MAX_SAMPLE_ROWS = 20
TRANSFORM_TIMEOUT_SECONDS = 10

SALESFORCE_OBJECTS = ["Account", "Contact", "Lead", "Opportunity"]

SALESFORCE_SCHEMAS = {
    "Account": {
        "required": ["Name"],
        "optional": ["Industry", "Phone", "Website", "BillingStreet", "BillingCity",
                      "BillingState", "BillingPostalCode", "BillingCountry",
                      "AnnualRevenue", "NumberOfEmployees", "Description", "Type"],
    },
    "Contact": {
        "required": ["LastName"],
        "optional": ["FirstName", "Email", "Phone", "Title", "Department",
                      "MailingStreet", "MailingCity", "MailingState",
                      "MailingPostalCode", "MailingCountry", "AccountId"],
    },
    "Lead": {
        "required": ["LastName", "Company"],
        "optional": ["FirstName", "Email", "Phone", "Title", "Status",
                      "LeadSource", "Industry", "Street", "City", "State",
                      "PostalCode", "Country", "Description"],
    },
    "Opportunity": {
        "required": ["Name", "StageName", "CloseDate"],
        "optional": ["Amount", "Probability", "Type", "LeadSource",
                      "Description", "AccountId", "NextStep", "ForecastCategory"],
    },
}

VALID_STAGES = [
    "Prospecting", "Qualification", "Needs Analysis", "Value Proposition",
    "Id. Decision Makers", "Perception Analysis", "Proposal/Price Quote",
    "Negotiation/Review", "Closed Won", "Closed Lost",
]

LEAD_STATUSES = [
    "Open - Not Contacted", "Working - Contacted",
    "Closed - Converted", "Closed - Not Converted",
]
