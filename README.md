# CondenseAI

How much water can an air conditioner recover, and how large should the storage tank be? CondenseAI connects a Python and FastAPI simulation to a React and Vite dashboard for comparing tank sizes, release strategies and lifecycle costs.

The prototype uses synthetic inputs. Treat the results as scenario comparisons. Field measurements would be needed to validate a site-specific forecast.

![CondenseAI simulation inputs and decision dashboard](docs/dashboard.jpg)

## First experiment

Start the backend and frontend as described below. Use the default scenario, then change the demand setting while keeping the tank size fixed. Compare the recovered water and costs under the two assumptions. The browser calls the FastAPI service on port 8000. Use port 5173 for the frontend so the local API accepts its requests.

## Simulation inputs
The handoff archive contained `condensate_model.py`, a 5,000-row synthetic `condensate_dataset.csv`, formula/model reports, and a revised proposal. **It did not contain timestamped Dubai/NASA POWER weather data or an existing React application.** The CSV has 5,000 randomly generated independent rows and 17 columns (`T_out`, `RH_out`, `T_in`, `RH_in`, `f_out`, `airflow_m3h`, `T_coil`, `contact`, `run_share`, `efficiency`, `capacity_kw`, `T_mix`, `T_dew`, `condensing`, `dW_kg_per_kg`, `latent_kw`, `litres_day`); it has no timestamp/date column, so it is not a weather time series. The prototype therefore generates a deterministic *synthetic Dubai-like hourly profile* and uses the supplied psychrometric model. This is explicitly labelled in API responses and UI. The irrigation profile is an assumed low/moderate/high demand scenario, not validated ET0. Cost defaults are configurable assumptions, not verified supplier quotes or tariffs.

## Structure
- `backend/condensate_model.py`: copy of the supplied physics model; preserved.
- `backend/condensate_dataset.csv`: supplied synthetic training/validation dataset; preserved.
- `backend/simulation.py`: hourly tank water balance, three strategies, economic model, candidate tank search.
- `backend/main.py`: FastAPI API (`/api/health`, `/api/simulate`).
- `tests/test_simulation.py`: automated physical/economic/optimization checks.
- `frontend/`: React/Vite dashboard with configuration, live API call, charts, recommendation, economics, and assumptions.
- `formula_summary.pdf`, `condensate_model_report.pdf`: supplied reference documents.

## Run locally
Use two terminals. Python 3.10+ and Node.js 18+ are recommended.

### 1) Backend
```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

### 2) Frontend
```bash
cd frontend
npm install
npm run dev
```
Open the Vite URL shown in the terminal (normally http://localhost:5173). The dashboard calls `http://127.0.0.1:8000/api/simulate`.

### 3) Tests
From the project root:
```bash
cd backend
pip install -r requirements.txt
cd ..
python -m pytest -q
```
Frontend production build check:
```bash
cd frontend
npm run build
```

## Implemented engineering logic
- Hourly balance order: beginning storage + current inflow → cap to tank size and record overflow → release against current irrigation demand (and pump/flow constraints) → compute unmet demand and end storage. This ordering permits same-hour inflow to be used in the same hour. Each hour satisfies `beginning storage + inflow = release + overflow + end storage`.
- Strategy A: no recovery; all condensate is discharged and irrigation is assumed supplied by potable water (no unmet irrigation).
- Strategy B: recover and release only to current demand, with no future demand information.
- Strategy C: simulated forecast-aware policy uses a reproducibly noisy demand forecast and reserves water for near-term forecast demand during low-demand hours. It is a heuristic, not a mathematical global optimum; performance can be similar or worse than B.
- Tank search evaluates configured capacity candidates and both recovery policies. The primary objective is discounted lifecycle NPV (avoided potable-water spend minus pumping, treatment, maintenance and capital costs); optional unmet-demand penalty is configurable. The recommendation is the highest objective score in the candidate set, including zero capacity.
- Economics annualize the selected synthetic evaluation period to 365 days, then discount the annual net operating benefit over the configured project horizon. Because the profile is synthetic, these lifecycle outputs are scenario calculations, not a forecast of actual building performance. Payback is `None` when annual net benefit is non-positive.
- Pump energy is hydraulic energy estimated from released volume, pump head and efficiency, constrained by configured pump power. Electricity tariff, water tariff, treatment, maintenance, capital and horizon are configurable.

## Known limitations / next engineering steps
1. Replace synthetic weather with timestamped Dubai observations (T2M, RH2M and pressure if available); document source, timezone, gaps, units and timestep.
2. Replace assumed demand with reference-ET/landscape-demand calculations using radiation, wind, humidity, vegetation coefficient, irrigated area and irrigation efficiency; these inputs are not in the handoff archive.
3. Calibrate/validate the condensate model against measured condensate and HVAC operating data. Preserve the supplied model but note it differs in some details from the attached report's central scenario assumptions.
4. Forecast strategy is a transparent heuristic and noise scenario; no trained forecast exists. Test several error levels and forecast bias/correlation, and compare robustly to Strategy B.
5. Add treatment-water-quality constraints and maximum storage residence time before presenting as an operational design.
6. The report PDFs describe assumptions but no detailed tank/pump/piping quote framework was present in the supplied files; all cost inputs here are exposed as assumptions.

This is an engineering demonstration prototype, not a validated design recommendation.
