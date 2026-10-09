# AI-Powered Payment Monitoring Automation

A Python automation pipeline that reads payment transactions from PostgreSQL, sends transaction data to an AI API for preliminary risk analysis, validates the response with Pydantic, stores the result in PostgreSQL, and generates a CSV report.

> **Portfolio project:** This application demonstrates backend integration, data processing, structured AI output validation, database persistence, logging, and scheduled execution. AI-generated risk flags are recommendations for human review—not proof of fraud or a replacement for deterministic controls.

## Key Features

- Retrieve payment records from PostgreSQL.
- Build a prompt using transaction data.
- Call an AI API to identify potentially unusual transactions.
- Parse the AI response as JSON and validate its schema with Pydantic.
- Persist each analysis run and its suspicious-transaction results in PostgreSQL.
- Generate a CSV report of flagged transactions.
- Write application logs to a file and the console.
- Support scheduled execution with Linux Cron.

## Architecture

```text
PostgreSQL (payments)
        |
        v
Python automation
        |
        v
Prompt construction
        |
        v
AI API
        |
        v
JSON parsing + Pydantic validation
        |
        +--------------------+
        |                    |
        v                    v
PostgreSQL              CSV report
(ai_payment_analysis)       
        |
        v
Application logs
        |
        v
Cron (scheduled execution)
```

## Technology Stack

- Python 3.12+
- PostgreSQL
- Psycopg 3
- OpenAI Python SDK / AI API
- Pydantic
- python-dotenv
- pytest
- CSV and Python logging
- Linux Cron

## Project Structure

```text
ai-payment-monitoring-automation/
├── app/
│   ├── __init__.py
│   ├── config.py
│   ├── database.py
│   ├── ai_client.py
│   ├── prompt.py
│   ├── validator.py
│   ├── report.py
│   └── main.py
├── sql/
│   ├── 001_create_tables.sql
│   ├── 002_seed_payments.sql
│   └── 003_create_ai_payment_analysis.sql
├── reports/             # Generated CSV reports (not committed)
├── logs/                # Application logs (not committed)
├── tests/
│   └── test_validator.py
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## Prerequisites

- Python 3.12 or a compatible version.
- A running PostgreSQL instance and permission to create/use a database.
- An API key for the configured AI provider.
- Git (optional, for cloning the repository).

## Setup

### 1. Clone the repository

```bash
git clone https://github.com/<YOUR_GITHUB_USERNAME>/ai-payment-monitoring-automation.git
cd ai-payment-monitoring-automation
```

Replace `<YOUR_GITHUB_USERNAME>` with the GitHub account that owns the repository.

### 2. Create and activate a virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Create the database

Create a PostgreSQL database named `basic_automation` if it does not already exist. For a local PostgreSQL installation, an administrator can run:

```bash
sudo -u postgres psql -c "CREATE DATABASE basic_automation;"
```

If the database already exists, PostgreSQL will report that it exists; do not create it again.

### 5. Configure environment variables

```bash
cp .env.example .env
nano .env
```

Configure the values for your local environment. Example:

```dotenv
DB_HOST=localhost
DB_PORT=5432
DB_NAME=basic_automation
DB_USER=postgres
DB_PASSWORD=CHANGE_ME

AI_API_KEY=YOUR_API_KEY
AI_MODEL=YOUR_SUPPORTED_MODEL
```

Use an AI model that is currently available to your API account. Never commit `.env`, paste API keys into issues, or include credentials in logs. Keep `.env.example` limited to placeholder values.

### 6. Create the database tables

Run the SQL files from the project root, in order:

```bash
psql -h localhost -U postgres -d basic_automation -f sql/001_create_tables.sql
psql -h localhost -U postgres -d basic_automation -f sql/002_seed_payments.sql
psql -h localhost -U postgres -d basic_automation -f sql/003_create_ai_payment_analysis.sql
```

Enter the PostgreSQL password when prompted. Adjust the host and user if your local configuration differs. The seed script uses `ON CONFLICT (reference) DO NOTHING`, so rerunning it does not insert duplicate references.

## Run the Application

Run from the project root with the virtual environment active:

```bash
python -m app.main
```

The pipeline is designed to:

1. Retrieve payment records.
2. Build the analysis prompt.
3. Call the configured AI API.
4. Parse and validate the returned JSON.
5. Save the analysis result to `ai_payment_analysis`.
6. Generate a timestamped CSV report under `reports/`.
7. Record progress and errors in `logs/automation.log`.

If the AI API key, model, database connection, or response format is invalid, inspect the terminal output and application log. API calls may incur provider charges; check your provider's pricing and usage limits.

## Verify the Results

Check the saved analyses:

```bash
psql -h localhost -U postgres -d basic_automation -c \
"SELECT id, run_id, summary, total_transactions, suspicious_transactions, created_at
 FROM ai_payment_analysis
 ORDER BY created_at DESC;"
```

List generated reports and logs:

```bash
ls -lh reports/
ls -lh logs/
cat logs/automation.log
```

Open a generated CSV file with a spreadsheet application or inspect it in the terminal:

```bash
cat reports/suspicious_payments_*.csv
```

If no transactions are flagged, the CSV may contain only its header row.

## Run Tests

Activate the virtual environment, then run:

```bash
pytest -v
```

Unit tests should not require a live AI API call. Test coverage depends on the tests included in the repository.

## Schedule with Cron (Optional)

Cron can run the automation on a schedule. First, verify that the manual command works. Then edit the current user's crontab:

```bash
crontab -e
```

Example schedule to run daily at 08:00 (use your machine's local timezone):

```cron
0 8 * * * cd /home/<YOUR_LINUX_USER>/projects/ai-payment-monitoring-automation && /home/<YOUR_LINUX_USER>/projects/ai-payment-monitoring-automation/.venv/bin/python -m app.main >> /home/<YOUR_LINUX_USER>/projects/ai-payment-monitoring-automation/logs/cron.log 2>&1
```

Replace `<YOUR_LINUX_USER>` and the project path with the actual values on your machine. Ensure the Cron user can read `.env` and write to `logs/` and `reports/`. Cron output is appended to `logs/cron.log`; application logs are written to `logs/automation.log`.

Inspect the scheduled job with:

```bash
crontab -l
```

## Data Model

### `payments`

Stores the payment transactions used as input, including the reference, amount, currency, status, customer identifier, and creation timestamp.

### `ai_payment_analysis`

Stores each analysis run, including a run identifier, summary, number of transactions processed, JSONB suspicious-transaction details, and creation timestamp.

## Important Design and Safety Notes

- **AI is probabilistic:** a flagged transaction is a lead for investigation, not proof of fraud.
- **Validate all AI output:** never persist or act on unvalidated model output.
- **Protect secrets:** `.env` must remain untracked; use secret management appropriate to the deployment environment.
- **Control data exposure:** only send the minimum transaction data required to the AI provider, and do not send personal or sensitive data unless approved and appropriately protected.
- **Use deterministic controls too:** production payment monitoring should combine business rules, thresholds, audit trails, and human review with AI-assisted analysis.
- **Retries and duplicate prevention:** before production use, explicitly design retry policies, API rate-limit handling, idempotent persistence, and recovery from partial failures.
- **Operational readiness:** monitor API cost, timeouts, failures, and scheduled-job outcomes.

## Current Scope and Limitations

This project is a learning and portfolio application. It is not a certified fraud-detection system. Results depend on the input data, prompt, and configured model. Before production use, add and test robust retry/backoff handling, structured-output enforcement where supported, stronger idempotency guarantees, data minimization, access controls, monitoring/alerting, and broader automated tests.

## Possible Improvements

- Add deterministic risk rules and compare them with AI findings.
- Add API timeout, rate-limit, and transient-error retry handling.
- Add idempotency and run-status tracking for safe reruns.
- Add tests for malformed JSON, empty responses, database failures, and report generation.
- Add CI using GitHub Actions.
- Add a dashboard and metrics for run status, flagged transactions, and API usage.

## License

Choose and add a license file before distributing this project for reuse. If no license is included, the repository does not automatically grant others permission to reuse the code.
