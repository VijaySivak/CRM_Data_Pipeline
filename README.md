# CRM ETL Pipeline — AI-Assisted Salesforce Migration

An enterprise-grade rapid-build demo that uses AI agents to convert acquired CRM datasets into Salesforce-compatible schemas during M&A integrations.

## Architecture

- **Backend**: FastAPI (Python) — file classification, AI-driven mapping/code generation, sandboxed ETL execution
- **Frontend**: Next.js 14 (TypeScript) — dark theme, animated pipeline visualization, results dashboard

## Quick Start

### Prerequisites
- Python 3.11+
- Node.js 20+
- OpenAI API key

### Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # Add your OPENAI_API_KEY
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:3000

### Docker

```bash
OPENAI_API_KEY=sk-your-key docker compose up
```

## Features

- **Multi-file & unified CSV upload** with drag-and-drop
- **3-step file classification**: filename heuristic → column detection → data sampling
- **AI-generated schema mappings** (source → Salesforce)
- **AI-generated transformation code** with AST-based safety guardrails
- **Sandboxed execution** with timeout enforcement
- **Data quality & verification reports**
- **Exception review** with approve/reject workflow
- **Full audit log** of all AI decisions and pipeline actions
- **PII masking** toggle (demo mode)

## Salesforce Objects

| Object | Purpose |
|--------|---------|
| Account | Company |
| Contact | Person linked to Account |
| Lead | Prospect |
| Opportunity | Deal |

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /upload | Upload CSV(s) |
| GET | /classify | Classify files |
| GET | /profile | Profile data |
| POST | /map | Generate mappings |
| POST | /generate-code | Generate transformation code |
| POST | /transform | Execute ETL |
| GET | /results | Fetch outputs |
| POST | /resolve | Resolve exceptions |
| GET | /audit | Get audit log |

## Output Artifacts

- `sf_accounts.csv`, `sf_contacts.csv`, `sf_leads.csv`, `sf_opportunities.csv`
- `mapping_spec.json`, `transformation_code.py`
- `dq_report.json`, `verification_report.json`
- `file_classification.json`, `exceptions.csv`, `audit_log.jsonl`

## Sample Data

Test files are in `backend/sample_data/`:
- `legacy_crm_export.csv` — unified single-file mode
- `accounts.csv`, `contacts.csv`, `leads.csv`, `opportunities.csv` — multi-file mode

## Guardrails

- AST-based static analysis blocks unsafe code (no file I/O, no network, no eval/exec)
- Sandboxed execution with restricted builtins and timeout
- Fallback to rule-based transformations if AI code fails safety checks
- All AI outputs validated as JSON with strict schema checks
