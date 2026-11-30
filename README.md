# AI-Powered Payment Monitoring Automation

A Python automation pipeline that reads daily payment transactions from PostgreSQL, detects anomalies with deterministic rules, sends only flagged transactions to an AI API for explanations, validates structured output with Pydantic, stores results, and generates a CSV report.

> **Portfolio project:** This application demonstrates backend integration, data processing, structured AI output validation, database persistence, logging, and scheduled execution. AI-generated risk flags are recommendations for human review—not proof of fraud or a replacement for deterministic controls.

## Key Features

- Retrieve payment records from PostgreSQL.
- Detect anomalies locally; send only rule-flagged transactions and minimal fields to the AI API. Customer identifiers and normal transactions are not included in the prompt.
- Use the OpenAI Responses API with Pydantic structured output instead of manually parsing JSON.
- Persist each analysis run and its suspicious-transaction results in PostgreSQL.
- Detect unusually large, repeated, and high-frequency transactions with deterministic rules.
- Store failed-today / high-risk metrics and create persistent alerts for high-risk transactions.
- Generate a CSV report with AI explanations and deterministic anomaly findings.
- Process each payment at most once per configured local date; repeated runs skip completed payments, while newly arrived same-day payments are processed incrementally.
- Use a configured timezone consistently for date windows, transaction timestamps, and daily metrics.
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
Rule-based anomaly detection
        |
        v
Prompt construction + AI explanation
        |
        v
AI API
        |
        v
Structured output + Pydantic validation
        |
        +--------------------+-------------------+
        |                    |                   |
        v                    v                   v
PostgreSQL              Alert log            CSV report
(analysis + alerts)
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
│   ├── monitoring.py
│   ├── ai_client.py
│   ├── prompt.py
│   ├── validator.py
│   ├── report.py
│   ├── main.py
│   └── evaluation.py
├── sql/
│   ├── 001_create_tables.sql
│   ├── 002_seed_payments.sql
│   ├── 003_create_ai_payment_analysis.sql
│   ├── 004_create_payment_alerts.sql
│   └── 005_create_payment_analysis_items.sql
├── reports/             # Generated CSV reports (not committed)
├── logs/                # Application logs (not committed)
├── tests/
│   ├── fixtures/
│   │   └── explanation_evaluation.json
│   ├── test_ai_client.py
│   ├── test_database.py
│   ├── test_monitoring.py
│   ├── test_monitoring_evaluation.py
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
APP_TIMEZONE=UTC
```

Use an AI model that is currently available to your API account. Never commit `.env`, paste API keys into issues, or include credentials in logs. Keep `.env.example` limited to placeholder values.
`APP_TIMEZONE` must be a valid IANA timezone. Existing `payments.created_at` values use PostgreSQL `TIMESTAMP` without timezone, so set this to the timezone those stored values represent. Configure PostgreSQL/seed sessions to use the same timezone; application-created timestamps and daily boundaries use this setting.

### 6. Create the database tables

Run the SQL files from the project root, in order:

```bash
psql -h localhost -U postgres -d basic_automation -f sql/001_create_tables.sql
psql -h localhost -U postgres -d basic_automation -f sql/002_seed_payments.sql
psql -h localhost -U postgres -d basic_automation -f sql/003_create_ai_payment_analysis.sql
psql -h localhost -U postgres -d basic_automation -f sql/004_create_payment_alerts.sql
psql -h localhost -U postgres -d basic_automation -f sql/005_create_payment_analysis_items.sql
```

Enter the PostgreSQL password when prompted. Adjust the host and user if your local configuration differs. The seed script uses `ON CONFLICT (reference) DO NOTHING`, so rerunning it does not insert duplicate references.

## Run the Application

Run from the project root with the virtual environment active:

```bash
python -m app.main
```

The pipeline is designed to:

1. Select payments created during the current `APP_TIMEZONE` date and compare them against the per-day processing ledger.
2. Detect amounts above three times the currency's median (with a minimum threshold of 1,000,000), same-customer/same-amount repeats, and high transaction frequency.
3. If any new transaction is rule-flagged, send only those transactions with reference, amount, currency, status, timestamp, and rule evidence. Customer IDs are excluded. If there are no findings, no AI request is made.
4. Parse the response through the API's Pydantic structured-output mode and merge rule findings without concatenating duplicate explanation text.
5. In one database transaction, save the analysis, alerts, and processed-payment ledger entries. A failed AI/database run leaves the batch eligible for retry.
6. Generate a timestamped CSV report under `reports/` and log each high-risk alert.
7. Record progress and sanitized errors in `logs/automation.log`.

Rerunning on the same date does not re-send completed payments to the model. New same-day payments are detected on the next run. Payment ledger uniqueness also prevents duplicate persistence if overlapping runs race.

If the AI API key, model, database connection, or response format is invalid, inspect the terminal output and application log. API calls may incur provider charges; check your provider's pricing and usage limits.

## Verify the Results

Check the saved analyses:

```bash
psql -h localhost -U postgres -d basic_automation -c \
"SELECT id, run_id, summary, total_transactions, suspicious_transactions, created_at
 FROM ai_payment_analysis
 ORDER BY created_at DESC;"
```

Inspect recent open high-risk alerts:

```bash
psql -h localhost -U postgres -d basic_automation -c \
"SELECT payment_reference, explanation, recommendation, created_at
 FROM payment_alerts
 WHERE status = 'OPEN'
 ORDER BY created_at DESC;"
```

`ai_payment_analysis.metrics` contains daily transaction totals, failed-payment
count, high-risk count, and payment-status counts in `APP_TIMEZONE`.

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

Unit tests do not require a live AI API call. The offline evaluation corpus in
`tests/fixtures/explanation_evaluation.json` includes normal, anomalous, and
boundary cases. Tests measure detector precision/recall and explanation
coverage, risk accuracy, and evidence grounding using reference outputs. Use
`app.evaluation.evaluate_explanation_quality()` to score captured model outputs
against the same labels; live model quality and provider behavior are not
validated by the offline suite.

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

Stores each analysis run, including a run identifier, summary, transaction count,
JSONB suspicious-transaction details, metrics, deterministic anomaly findings,
and creation timestamp.

### `payment_alerts`

Stores one alert per high-risk payment per run. Alerts start with `OPEN` status
and can be marked `REVIEWED` or `DISMISSED`; this application does not block or
reverse payments automatically.

### `payment_analysis_items`

Records each payment completed for a local analysis date, including its risk
level. The `(analysis_date, payment_reference)` primary key is the idempotency
guard. The migration backfills prior high-risk alerts where possible.

### Anomaly rule defaults

- **Unusually large amount:** greater than three times the median amount for its
  currency, with a minimum threshold of 1,000,000 currency units.
- **Repeated payment:** at least three payments with the same customer, amount,
  and currency in a rolling 10-minute window.
- **High frequency:** at least five payments for the same customer in a rolling
  10-minute window.

Repeated and high-frequency signals raise the risk to `HIGH`; an amount-only
signal raises at least `MEDIUM`. These are review heuristics, not fraud verdicts.

## Important Design and Safety Notes

- **AI is probabilistic:** a flagged transaction is a lead for investigation, not proof of fraud.
- **Validate all AI output:** never persist or act on unvalidated model output.
- **Protect secrets:** `.env` must remain untracked; use secret management appropriate to the deployment environment.
- **Control data exposure:** only rule-flagged transactions are sent to the AI provider, with customer identifiers excluded.
- **Use deterministic controls too:** production payment monitoring should combine business rules, thresholds, audit trails, and human review with AI-assisted analysis.
- **Retries and duplicate prevention:** failed runs can be retried; the daily ledger prevents completed payment references from being reprocessed.
- **Operational readiness:** monitor API cost, timeouts, failures, and scheduled-job outcomes.

## Current Scope and Limitations

This project is a learning and portfolio application. It is not a certified fraud-detection system. Results depend on the input data, deterministic rules, prompt, and configured model. The offline evaluation suite is a regression check, not a substitute for periodic review of real model outputs. Before production use, add access controls, monitoring/alerting, provider-specific live evaluations, and operationally tested retry/backoff policies.

## Possible Improvements

- Add API timeout, rate-limit, and transient-error retry handling.
- Add CI using GitHub Actions.
- Add a dashboard and metrics for run status, flagged transactions, and API usage.
- Add delivery integrations for alerts (for example, email or a messaging platform).

## License

Choose and add a license file before distributing this project for reuse. If no license is included, the repository does not automatically grant others permission to reuse the code.
