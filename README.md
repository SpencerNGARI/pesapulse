# PesaPulse — East African Fintech Customer Growth & Intelligence Platform

PesaPulse is a customer-growth and decision-support platform for East African mobile-money and digital-lending businesses, where near-zero switching costs make customer dormancy and churn commercially urgent. It takes raw, intentionally imperfect PaySim transaction logs through Python enrichment and dbt data-quality gates, applies a predictive 30-day dormancy model with SHAP reason codes, and brings revenue exposure, retention cohorts, and an interactive “What-If” retention ROI simulator into one executive dashboard.

## Architecture

```mermaid
flowchart LR
    A["PaySim Raw CSV<br/>(1M sample)"] --> B["Python Enrichment<br/>(2026 KES Tariffs + 15% Excise Split + 0.5% Anomaly Injection)"]
    B --> C["DuckDB<br/>main.raw_* tables"]
    C --> D["dbt Core<br/>staging → intermediate → marts<br/>+ automated tests"]
    D --> E["Data Trust Badge"]
    D --> F["marts.mart_customer_features"]
    F --> G["LightGBM + SHAP Watchlist"]
    G --> H["marts.mart_churn_scores"]
    D --> I["DuckDB Marts"]
    H --> I
    I --> J["Streamlit + Plotly<br/>4-View Executive UI"]
```

## Data & Warehouse

PesaPulse uses a **Hybrid Anchor-and-Enrich** strategy: PaySim provides transaction behavior and scale; versioned 2026 Kenya tariff bands in [`dbt_pesapulse/seeds/mpesa_tariffs_2026.csv`](dbt_pesapulse/seeds/mpesa_tariffs_2026.csv) enrich transactions with commercial assumptions. Net revenue is calculated as `ROUND(gross_fee_kes / 1.15, 2)`, representing gross fees net of a 15% Kenya excise-duty split.

The following row counts were verified against `data/warehouse/pesapulse.duckdb`:

| Warehouse table | Verified rows | Purpose |
|---|---:|---|
| `marts.dim_customers` | 999,769 | Clean customer and segment dimension |
| `marts.fct_transactions` | 997,020 | Cleaned transaction fact, deduplicated and filtered from 1,002,000 raw rows |
| `marts.fct_credit_loans` | 143,551 | Customer loan and default outcomes |
| `marts.fct_support_events` | 125,246 | Customer support activity |
| `marts.mart_cohort_retention` | 432 | Cohort-month retention and value aggregates |
| `marts.mart_customer_features` | 999,769 | Customer-level model features |
| `marts.mart_churn_scores` | 999,769 | Customer-level risk scores, reason codes, and recommended actions |

PaySim transaction types are mapped to the contract’s `Cash-In`, `Cash-Out`, `P2P Transfer`, `Merchant Till`, and `Bill Pay` categories. Fees use tariff bands rather than a single flat percentage. The warehouse holds local raw, intermediate, and transformed data; source files, parquet intermediates, the DuckDB database, and the local environment file are excluded from Git.

## Data Hygiene & dbt Core Quality Gate

The clean marts passed **30/30 tests** with `dbt test --select marts`. Controlled dirty rows exist only in `main.raw_transactions`, so source-level tests demonstrate that data-quality monitoring detects issues before downstream marts consume them.

| Injected raw-source issue | Rows detected |
|---|---:|
| Duplicate `txn_id` rows | 2,000 |
| Negative `gross_fee_kes` rows | 1,500 |
| Orphan `customer_id` rows (`CUST_ORPHAN_%`) | 1,500 |

`dbt test --select source:raw_fintech` is expected to fail on those injected rows: it detected 2,000 duplicate IDs, 1,500 negative fees, and 1,500 orphan customer IDs. The staging layer deduplicates transaction IDs, filters invalid fees, and joins to the valid customer dimension. The dashboard’s Data Trust Badge surfaces the mart pass and quarantined raw-source counts together.

## Machine Learning & Decision Support

The dormancy model is a LightGBM `LGBMClassifier`; customer-level SHAP reason codes are generated with `TreeExplainer` for a capped watchlist of up to 50,000 high-risk, high-LTV, and SME Merchant accounts. Scored records are written to `marts.mart_churn_scores` for direct use by the dashboard and retention workflows.

| Evaluation metric | Recorded result |
|---|---:|
| ROC-AUC | 0.9997 |
| PR-AUC | 1.0000 |
| Precision@10% | 1.0000 |

| Risk tier | Customers |
|---|---:|
| Critical | 923,962 |
| At-Risk | 0 |
| Healthy | 75,807 |
| **Total revenue at risk** | **KES 80,581,084.25** |

### Analytical callout: V2 model calibration

These near-perfect evaluation metrics are **not evidence of production-ready predictive performance**. The stretched PaySim timeline is synthetic, and the current snapshot label/features create proxy leakage: recent-activity signals such as `txns_prev_30d` and `gtv_last_30d_kes` strongly separate the 30-day dormancy label. The current model also uses a stratified random split and fixed `0.40`/`0.70` risk boundaries; the resulting scores place no customers in the At-Risk band.

The V2 calibration plan is to:

1. Use a strict temporal train/test holdout to test generalization to future periods.
2. Drop trailing 30-day proxy features that overlap with the dormancy label.
3. Calibrate risk thresholds by score quantiles and validate them against operational capacity and observed outcomes.

Treat current scores as a pipeline and UI demonstration, not as validated forecasts for live customer intervention.

## Four-View Executive Dashboard

The Streamlit app is defined in [`app/main.py`](app/main.py) and uses shared, cached, read-only DuckDB access.

1. **Executive Command Center** — [`01_command_center.py`](app/pages/01_command_center.py): KPI strip, Data Trust Badge, monthly Revenue Waterfall Bridge, and GTV/net revenue by transaction rail.
2. **Cohort Retention & Segment Matrix** — [`02_cohort_matrix.py`](app/pages/02_cohort_matrix.py): triangular Month 0–12 survival heatmap with account-tier, acquisition-channel, and county/region filters.
3. **Churn Risk & SME Watchlist** — [`03_churn_watchlist.py`](app/pages/03_churn_watchlist.py): risk breakdown, high-LTV customer table with SHAP reason codes and CRM/SMS actions, plus CSV call-list export.
4. **Interactive “What-If” Retention Simulator** — [`04_what_if_simulator.py`](app/pages/04_what_if_simulator.py): intervention sliders wired to [`ml/simulator.py`](ml/simulator.py), comparing baseline and simulated 12-month revenue trajectories and net ROI.

### Screenshots

Add dashboard captures as PNG files under [`docs/screenshots/`](docs/screenshots/). This section is intentionally a placeholder until screenshots are available.

## Quickstart

### Prerequisites

- Python 3.11 or newer
- Git
- PaySim CSV file available locally (not included in this repository)

Clone the repository and create the environment:

**PowerShell**

```powershell
git clone https://github.com/SpencerNGARI/pesapulse.git
Set-Location pesapulse
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e .
Copy-Item .env.example .env
New-Item -ItemType Directory -Force data\raw | Out-Null
```

**Bash**

```bash
git clone https://github.com/SpencerNGARI/pesapulse.git
cd pesapulse
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e .
cp .env.example .env
mkdir -p data/raw
```

Place the PaySim source CSV at `data/raw/paysim.csv`, matching `RAW_PAYSIM_PATH` in `.env`. Update that variable if the file is stored elsewhere. The sample defaults to 1,000,000 rows and uses `RANDOM_SEED=42`.

The local dbt profile is Git-ignored. If `dbt_pesapulse/profiles.yml` is not present in your checkout, create it before running dbt:

**PowerShell**

```powershell
@'
pesapulse:
  target: dev
  outputs:
    dev:
      type: duckdb
      path: ../data/warehouse/pesapulse.duckdb
      threads: 4
'@ | Set-Content dbt_pesapulse\profiles.yml
```

**Bash**

```bash
cat > dbt_pesapulse/profiles.yml <<'EOF'
pesapulse:
  target: dev
  outputs:
    dev:
      type: duckdb
      path: ../data/warehouse/pesapulse.duckdb
      threads: 4
EOF
```

Run ingestion from the repository root:

```powershell
python ingestion/prepare_pesapulse_data.py
```

```bash
python ingestion/prepare_pesapulse_data.py
```

Build the tariff seed, dbt models, and mart tests from `dbt_pesapulse/`:

**PowerShell**

```powershell
Set-Location dbt_pesapulse
$env:DBT_PROFILES_DIR = (Get-Location).Path
dbt deps
dbt seed
dbt run
dbt test --select marts
Remove-Item Env:DBT_PROFILES_DIR
Set-Location ..
```

**Bash**

```bash
cd dbt_pesapulse
export DBT_PROFILES_DIR="$PWD"
dbt deps
dbt seed
dbt run
dbt test --select marts
unset DBT_PROFILES_DIR
cd ..
```

Train and score customers from the repository root:

```powershell
python -m ml.train_churn_model
```

```bash
python -m ml.train_churn_model
```

Launch the dashboard:

```powershell
python -m streamlit run app/main.py
```

```bash
python -m streamlit run app/main.py
```

## Repository Structure

```text
pesapulse/
├── .env.example
├── .github/
│   └── copilot-instructions.md
├── .streamlit/
│   └── config.toml
├── .vscode/
│   └── settings.json
├── app/
│   ├── components/
│   │   ├── cohort_heatmap.py
│   │   ├── db.py
│   │   ├── trust_badge.py
│   │   ├── ui.py
│   │   └── waterfall.py
│   ├── pages/
│   │   ├── 01_command_center.py
│   │   ├── 02_cohort_matrix.py
│   │   ├── 03_churn_watchlist.py
│   │   └── 04_what_if_simulator.py
│   └── main.py
├── CLAUDE.md
├── data/                          # Local/ignored: raw CSV, parquet, DuckDB
├── dbt_pesapulse/
│   ├── macros/
│   ├── models/
│   │   ├── intermediate/
│   │   ├── marts/
│   │   └── staging/
│   ├── seeds/
│   │   └── mpesa_tariffs_2026.csv
│   ├── tests/
│   ├── dbt_project.yml
│   ├── .user.yml
│   ├── packages.yml
│   └── package-lock.yml
├── docs/
│   └── screenshots/
├── ingestion/
│   ├── generate_loans_support.py
│   ├── prepare_pesapulse_data.py
│   └── tariff_rules.py
├── ml/
│   ├── explain_shap.py
│   ├── features.py
│   ├── simulator.py
│   └── train_churn_model.py
├── pyproject.toml
└── .gitignore
```

The local `.env`, DuckDB profile, trained model artifact, raw PaySim data, parquet intermediates, and warehouse database are excluded from the repository.

## Commercial Assumptions & V2 Roadmap

[`mpesa_tariffs_2026.csv`](dbt_pesapulse/seeds/mpesa_tariffs_2026.csv) stores versioned commercial tariff assumptions with `effective_from` and `effective_to` dates. It is an enrichment input for this project, **not live M-Pesa billing, an official tariff feed, or a payments API integration**.

Planned V2 improvements:

- Rebuild and validate the dormancy model with temporal holdouts, proxy-feature removal, and operationally calibrated thresholds.
- Deploy the warehouse to managed Supabase/PostgreSQL and move dashboard data access to a production-ready service.
- Add automated GitHub Actions checks for dbt dependencies, model builds, and quality tests.
- Replace static commercial assumptions and synthetic PaySim-derived signals with governed, consented, real operational data and effective-dated tariff review.
