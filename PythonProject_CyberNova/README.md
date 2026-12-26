# CyberNova Analytics Dashboard

A role-based business intelligence dashboard built for CyberNova Ltd, a **fictional** cybersecurity company operating across the SADC region (Botswana, South Africa, Namibia, Zimbabwe, Angola, Zambia, Malawi, Mozambique, Lesotho and Eswatini). The project generates simulated web-server traffic, cleans and analyses it, runs four machine learning models, and presents the results in a Streamlit dashboard with authenticated, role-based access.

Built with the CRISP-DM methodology as part of a Business Intelligence and Data Analytics portfolio project. **All data is synthetic.**

## Features
- **Synthetic web log generation** (`web_server_log.py`): 5,000 requests across 10 SADC countries. Country weights are assumed market shares chosen for the demo, not measured internet-penetration figures.
- **Data cleaning and preprocessing** (`data_cleaning_and_preprocessing.py`): structure, missing values, duplicates, date parsing and validation checks.
- **Machine learning pipeline** (`ml_analysis.py`): traffic forecasting, anomaly detection, market clustering and conversion prediction (results below).
- **Streamlit dashboard** (`dashboard.py`):
  - Login with bcrypt-hashed passwords and a 15-minute session timeout
  - Role-based access control: Viewer, Analyst, Administrator
  - Six views: Strategic Market Identification, Tactical Engagement Trends, Business Value and AI Predictions, Operational Reporting, System Governance and Audit, and a User Manual
  - Report export as CSV, Excel or PDF
- **Static charts** (`data_analysis.py`): 12 branded matplotlib charts saved to `charts/`.

## Model results
| Model | Method | Result | Notes |
|---|---|---|---|
| Traffic forecasting | Random Forest regressor on the previous day's request count | MAPE 11.6% on the last 24 days (88.4% "reliability" in the dashboard) | A constant forecast of the training-set mean scores **8.9% MAPE**, so the model does **not** beat a simple baseline. Daily traffic in the synthetic data has no trend or seasonality. |
| Anomaly detection | Isolation Forest on bytes and status code, contamination 5% | Flags 5% of requests | The contamination setting fixes the share flagged, so "95% normal" is not an accuracy. There are no labelled anomalies to score against. |
| Market segmentation | K-Means (k = 3) on mean bytes and total conversions per country | Silhouette score 0.71 | Only 10 countries are clustered. |
| Conversion prediction | Balanced Random Forest classifier on country, hour and bytes | Test accuracy 90.6%. 5-fold cross-validation: accuracy 91.1%, balanced accuracy 0.895, F1 0.786, ROC-AUC 0.952 | The majority-class baseline is 81.2% accuracy. In the generator, conversions come mostly from business users in South Africa and Botswana during office hours, so the model recovers that rule. `Bytes` is random noise. |

## Tech stack
| Purpose | Library |
|---|---|
| Data manipulation | pandas, numpy |
| Visualisation | matplotlib, plotly |
| Dashboard framework | streamlit |
| Machine learning | scikit-learn |
| Authentication | bcrypt |
| Reporting and export | fpdf2, xlsxwriter |

## Project structure
```
PythonProject_CyberNova/
├── dashboard.py                        # Streamlit app (login, roles, views, exports)
├── data_analysis.py                    # Generates static branded charts
├── data_cleaning_and_preprocessing.py  # Data inspection and cleaning checks
├── ml_analysis.py                      # Forecasting, anomaly detection, clustering, conversion prediction
├── web_server_log.py                   # Synthetic web log generator
├── charts/                             # Output folder for generated PNG charts
├── CyberNova_Web_Logs.csv              # Simulated web server log dataset
├── requirements.txt                    # Python dependencies
└── README.md
```

## Getting started
1. Clone the repository and open this folder
   ```bash
   git clone https://github.com/michellenkwe49/Projects.git
   cd Projects/PythonProject_CyberNova
   ```
2. Create and activate a virtual environment
   ```bash
   python -m venv .venv
   .venv\Scripts\activate        # Windows
   source .venv/bin/activate     # macOS / Linux
   ```
3. Install dependencies: `pip install -r requirements.txt`
4. Generate the dataset (if not already present): `python web_server_log.py`
5. Run the dashboard: `streamlit run dashboard.py` (opens at http://localhost:8501)

Optional standalone scripts:
```bash
python data_analysis.py                    # static charts
python ml_analysis.py                      # print model results
python data_cleaning_and_preprocessing.py  # cleaning report
```

## Roles and access
| Role | Access |
|---|---|
| Viewer | Strategic Market Identification, Tactical Engagement Trends, Business Value and AI Predictions, User Manual |
| Analyst | All Viewer pages plus Operational Reporting |
| Administrator | Full access, including System Governance and Audit |

Passwords are stored only as bcrypt hashes (see `USER_DB` in `dashboard.py`). No plaintext passwords are included.

## Limitations
- All data is synthetic, so model results describe the data generator, not real user behaviour.
- The traffic forecast does not beat a mean-forecast baseline, and the anomaly detector has no labelled data to be scored against.
- The generated IP addresses are fake. A real deployment would need IP masking or hashing before storing visitor data.
- The audit trail is kept in the Streamlit session, so it resets when the app restarts.

## Author
Michelle Onneile Nkwe
