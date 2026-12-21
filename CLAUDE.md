# PesaPulse Engineering Specification

## 1. Project Identity & Commercial Purpose

- **Name:** PesaPulse — East African Fintech & Mobile Money Customer Growth & Intelligence Platform.
- **Core Objectives:** (1) Revenue visibility (NRR, GTV, net revenue after 15% Kenya excise duty, revenue leakage); (2) Early churn/dormancy & default detection (LightGBM + SHAP reason codes); (3) Retention budget decision support (interactive What-If ROI simulator).

## 2. Technical Stack & Environment

- **OS / Shell:** Windows 11, PowerShell (`.venv\Scripts\activate`).
- **Database:** DuckDB local file at `data/warehouse/pesapulse.duckdb`.
- **Transformation:** `dbt Core` with `dbt-duckdb` inside `dbt_pesapulse/`.
- **Python:** 3.11+, type-hinted, modular (`polars` or `pandas`, `duckdb`, `lightgbm`, `shap`, `scikit-learn`).
- **Frontend:** Streamlit + Plotly (light-mode executive SaaS aesthetic: clean white background `#FFFFFF`, slate text `#0F172A`, subtle borders `#E2E8F0`, no dark mode defaults, no emojis in data tables).

## 3. Exact Warehouse Schema Contract (Types & Enums)

### `marts.dim_customers`

- `customer_id` (VARCHAR, PK, NOT NULL)
- `signup_date` (DATE, NOT NULL)
- `account_tier` (VARCHAR: `'Individual' | 'SME Merchant'`)
- `kyc_status` (VARCHAR: `'Verified' | 'Pending' | 'Basic'`)
- `county_region` (VARCHAR: `'Nairobi Metro' | 'Mombasa/Coast' | 'Kiambu' | 'Nakuru' | 'Kisumu' | 'Other'`)
- `acquisition_channel` (VARCHAR: `'Agent' | 'App' | 'USSD'`)

### `marts.fct_transactions`

- `txn_id` (VARCHAR, PK, NOT NULL)
- `customer_id` (VARCHAR, FK -> `dim_customers.customer_id`, NOT NULL)
- `timestamp` (TIMESTAMP, NOT NULL — stretched across 12–14 months, Jan 2026–Dec 2026)
- `txn_type` (VARCHAR: `'Cash-In' | 'Cash-Out' | 'P2P Transfer' | 'Bill Pay' | 'Merchant Till'`)
- `amount_kes` (DOUBLE, >= 0)
- `gross_fee_kes` (DOUBLE, >= 0)
- `net_revenue_kes` (DOUBLE, >= 0, computed as `ROUND(gross_fee_kes / 1.15, 2)`)
- `status` (VARCHAR: `'Success' | 'Failed'`)

### `marts.fct_credit_loans`

- `loan_id` (VARCHAR, PK, NOT NULL)
- `customer_id` (VARCHAR, FK -> `dim_customers.customer_id`, NOT NULL)
- `disbursed_date` (DATE)
- `principal_kes` (DOUBLE, > 0)
- `interest_fee_kes` (DOUBLE, >= 0)
- `due_date` (DATE, >= `disbursed_date`)
- `repaid_date` (DATE, nullable)
- `default_flag` (INTEGER: `0 | 1`)

### `marts.fct_support_events`

- `ticket_id` (VARCHAR, PK, NOT NULL)
- `customer_id` (VARCHAR, FK -> `dim_customers.customer_id`, NOT NULL)
- `created_at` (TIMESTAMP)
- `issue_category` (VARCHAR: `'Failed Reversal' | 'PIN Reset' | 'Delayed Settlement'`)
- `resolution_time_hrs` (DOUBLE, >= 0)

## 4. PaySim -> East African Mapping Rules

- `CASH_IN` -> `Cash-In` (0 KES fee)
- `CASH_OUT` -> `Cash-Out` (tiered withdrawal fee)
- `TRANSFER` -> `P2P Transfer` (tiered send-money fee)
- `PAYMENT` (destination starts with `M`) -> `Merchant Till` (0 KES for 1–500; 0.55% above 500, capped at 200 KES)
- `DEBIT` -> `Bill Pay`
- Always avoid flat percentage fees; use versioned tariff bands in `dbt_pesapulse/seeds/mpesa_tariffs_2026.csv`.

## 5. dbt Architecture & Quality Standards

- Schemas: `staging` (`view`), `intermediate` (`view`), `marts` (`table`), `seeds` (`seed`).
- Every raw landing table must have source tests in `models/staging/_sources.yml`.
- Every mart table must have `not_null`, `unique`, `relationships`, and `accepted_values` tests in `models/marts/_marts.yml`.
- Intentional ~0.5% dirty rows (duplicate `txn_id`, negative `gross_fee_kes`, orphan `customer_id`) are injected **only** in the raw landing layer so `dbt test` proves hygiene. Clean staging models deduplicate and filter cleanly before marts.

## 6. Guardrails & Git Hygiene

- Never commit `data/raw/*`, `data/interim/*`, `data/warehouse/*.duckdb`, `.env`, or `.venv/`.
- Never hardcode local absolute paths; always read `DUCKDB_PATH` and `RAW_PAYSIM_PATH` from `.env` with relative fallbacks.
- Do not invent synthetic column names outside the contract above without updating `CLAUDE.md` first.
