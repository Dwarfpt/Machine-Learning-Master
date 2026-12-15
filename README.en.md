# 🎮 Negative Review Guard

**A system for predicting negative customer reviews and automatically selecting measures to prevent them**

[🇷🇺 Русский](README.md) · [🇷🇴 Română](README.ro.md) · 🇬🇧 English

[![tests](https://github.com/Dwarfpt/Machine-Learning-Master/actions/workflows/tests.yml/badge.svg)](https://github.com/Dwarfpt/Machine-Learning-Master/actions/workflows/tests.yml) ![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white) ![LightGBM](https://img.shields.io/badge/model-LightGBM-EB6C2D) ![SHAP](https://img.shields.io/badge/XAI-SHAP-8A2BE2) ![LLM](https://img.shields.io/badge/agent-Qwen2.5%20%C2%B7%20llama--cpp-4B5563) ![n8n](https://img.shields.io/badge/RPA-n8n-EA4B71?logo=n8n&logoColor=white) ![Docker](https://img.shields.io/badge/Docker-Compose%20%2B%20GPU-2496ED?logo=docker&logoColor=white)

An end-to-end ML system: **Data → ML → Prediction → Explanation (SHAP) → AI agent → Action (n8n, Human-in-the-loop)**. **Before release**, a video game publisher estimates the probability that a game will get a negative critic review and sees *why*; the agent then picks preventive measures that pay off and launches them (expensive ones only after manager approval).

## Quick start
The whole stack (API, web app, LLM on GPU, n8n, mail):
```bash
git clone https://github.com/Dwarfpt/Machine-Learning-Master.git
cd Machine-Learning-Master
cp .env.example .env
pip install huggingface_hub && hf download Qwen/Qwen2.5-3B-Instruct-GGUF qwen2.5-3b-instruct-q4_k_m.gguf --local-dir models
docker compose up -d --build
docker compose exec n8n sh /workflows/setup_n8n.sh && docker compose restart n8n
```
Then open http://localhost:8501. Details are in [Run](#run); the defense walkthrough is in [docs/DEMO.md](docs/DEMO.md) (in Russian).

## Screenshots
| | |
|---|---|
| <img src="docs/img/1_dashboard.png" width="420"><br>Dashboard and data quality | <img src="docs/img/2_models.png" width="420"><br>Model comparison and SHAP |
| <img src="docs/img/3_prediction.png" width="420"><br>Prediction, SHAP factors and evaluation of measures | <img src="docs/img/4_agent.png" width="420"><br>AI agent report and created actions |
| <img src="docs/img/5_approvals.png" width="420"><br>Approval queue (Human-in-the-loop) | <img src="docs/img/6_monitoring.png" width="420"><br>Monitoring and data drift |

## Architecture
```mermaid
flowchart LR
    K[(Kaggle: 16 719 games<br/>VGChartz + Metacritic)] --> DB[(SQLite<br/>kaggle_raw / corgis_raw /<br/>games / predictions /<br/>actions / agent_runs)]
    C[(CORGIS: 1 212 games<br/>length, players)] --> DB
    IN[/data/incoming/*.csv<br/>new games/] -->|RPA, daily at 08:00| DB
    DB --> Q[Quality checks<br/>of both sources + EDA]
    DB --> F[Leakage-free features<br/>+ console cycle]
    F --> M[11 models → tuning → ensembles<br/>CV PR-AUC → best<br/>Platt calibration]
    F -.-> AU[AutoML PyCaret<br/>+ regression]
    M --> P[Predicted probability<br/>of a negative review]
    P --> X[SHAP explanation]
    P & X --> D[Decision module<br/>what-if through the model<br/>cost / benefit]
    KB[(RAG knowledge base<br/>playbook, policy,<br/>facts from data, decisions)] --> A
    D --> A{{AI agent<br/>llama-cpp-python, Qwen<br/>7 tools}}
    A -->|submit_action_plan| N[n8n]
    N -->|cheap| T[Team task + Google Sheets]
    N -->|expensive| H[Email to the manager<br/>Approve / Reject] --> API[FastAPI] --> N
    UI[Streamlit: 5 pages, RU/RO/EN] --- P & X & A & H
    M -.-> ML[MLflow]
    P -.-> DR[Data drift PSI]
```

## Requirements mapping
| # | Requirement | Implementation |
|---|---|---|
| 1 | Data & database | **2 sources** (Kaggle + CORGIS) → SQLite: raw source tables + the merged `games` table (`nrg/sources.py`, `nrg/db.py`); 23 data-quality checks across both sources (`nrg/quality.py`); EDA in `notebooks/01_EDA_and_modeling.ipynb` and on the dashboard |
| 2 | ≥2 ML models | **11 models** from 7 families + a baseline → hyperparameter tuning of the top three → ensembles (3-of-5 voting, averaging, stacking); stratified 5-fold CV, selection by PR-AUC, time-based test on 2013–2016 (`nrg/train.py`). Plus score **regression** (`nrg/regression.py`) and **AutoML with PyCaret** (`automl/`, `notebooks/02_AutoML_PyCaret.ipynb`) |
| 3 | Explainable AI | SHAP (Tree/Linear/Permutation) with values summed back to the original features; global importance + beeswarm + a text explanation of every prediction in 3 languages (`nrg/explain.py`) |
| 4 | Web app | Streamlit (`app/streamlit_app.py`): dashboard, models/XAI/regression/AutoML, new-game form, prediction + SHAP + measures + agent, approval queue, monitoring + data refresh. REST API (`api/main.py`, Swagger at `/docs`) |
| 5 | AI agent | `nrg/agent.py`: a local **Qwen2.5 (GGUF) LLM via llama-cpp-python** on GPU, Qwen-format tool calling, **7 tools** (database, ML, SHAP, what-if, **RAG knowledge base**, action). Guardrails + rule-based fallback |
| 6 | RPA / n8n | `n8n/nrg_workflow.json`: (1) action → Google Sheets → manager approval by e-mail (**Human-in-the-loop**) → API → task; (2) the manager's decision; (3) **daily automatic data refresh**: new games → validation → DB → prediction → e-mail about risky games |
| 7 | Bonus | MLflow, Docker Compose + GPU, data drift (PSI), agent quality evaluation, pytest + GitHub Actions |

How the instructor's remarks were addressed (metrics, sampling, models, AI agent vs Agentic AI, RAG, RPA): [docs/METHODOLOGY.md](docs/METHODOLOGY.md) (in Russian).
Defense materials — [docs/report/](docs/report/): slides (7), thesis report, defense prep; PDFs in `pdf/`, extended 15-slide deck in `extra/`, build scripts in `_source/`.

## Data
| Source | Rows | What it provides |
|---|---|---|
| [Kaggle: Video Game Sales with Ratings](https://www.kaggle.com/datasets/rush4ratio/video-game-sales-with-ratings) (VGChartz + Metacritic, 2016) | 16 719 | critic score, genre, publisher, developer, ESRB, regional sales, user scores; 31 platforms, 1980–2016 |
| [CORGIS Video Games](https://corgis-edu.github.io/corgis/csv/video_games/) | 1 212 | game length (HowLongToBeat), number of players; 5 consoles, 2004–2008 |
| **Merged** (`games`) | **16 552** | **8 140 with a critic score**; 1 099 games matched in both sources (mean score difference 0.14: the same Metacritic) |

- Target: **negative review = critic score < 60** (23.3% of games). The Kaggle CSV is downloaded automatically on first run (`nrg/sources.py`); the CORGIS file is in the repository.
- **Data quality and leakage:** 51% of Kaggle rows have no critic score (not used for training); `user_score='tbd'`; 4 games "from the future"; duplicates; 6 constant CORGIS columns (rebuilt from the platform and the title). Sales, user scores and user review counts are only known after release, so they are **excluded from the features**. Publisher and studio track records use past years only. **Seasonality:** the data has no release month, so the market cycle is modeled through platform age (`console_age`) and a year trend.

## Model results

Training: releases up to 2012 (7 149 games, 25% flops) · test: 2013–2016 (991 games, 14%) · selection by CV PR-AUC.

| Stage | Model | CV PR-AUC | Test PR-AUC | Test ROC-AUC |
|---|---|---|---|---|
| — | Baseline | 0.246 | 0.142 | 0.500 |
| 1 | Logistic Regression | 0.467 | 0.311 | 0.714 |
| 1 | K-Nearest Neighbors | 0.470 | 0.322 | 0.729 |
| 1 | SVM (RBF) | 0.503 | 0.342 | 0.760 |
| 1 | Random Forest | 0.539 | 0.306 | 0.738 |
| 1 | XGBoost | 0.540 | 0.316 | 0.746 |
| 1 | LightGBM | 0.550 | 0.291 | 0.743 |
| 2 | **LightGBM (tuned) ✅** | **0.574** | 0.294 | 0.737 |
| 3 | Majority voting (3 of 5) | 0.488 | 0.259 | 0.696 |
| 3 | Probability averaging | 0.574 | 0.311 | 0.736 |
| 3 | Stacking | 0.486 | 0.281 | 0.712 |

The full table (also Naive Bayes, Decision Tree, Extra Trees, AdaBoost, Gradient Boosting) is on the "Models & XAI" page. All models are ≈ 2× better than the baseline. The production model is calibrated (Platt) with an F2-based threshold: on the test set it catches **68% of flops**. Score **regression**: MAE 8.3 points (CV), R² 0.42. **PyCaret** independently chose Random Forest (CV PR-AUC 0.573). Top SHAP drivers: the developer studio's track record, the year trend, studio experience, number of platforms, sequel, platform age.

## Decision module & AI agent

Measure catalog (`nrg/actions.py`); 🔒 = needs manager approval, ⚡ = launched automatically:

| Measure | Type | Cost | Approval |
|---|---|---|---|
| Extend content (+50% story) | simulated (what-if through the model) | 180 k$ | 🔒 |
| Add multiplayer (up to 4) | simulated | 120 k$ | 🔒 |
| Release on one more platform | simulated | 250 k$ | 🔒 |
| Delay release by 3 months | assumption (−25% risk) | 300 k$ | 🔒 always |
| Extended QA | assumption (−15%) | 60 k$ | 🔒 (> 50 k$) |
| Focus-group playtest | assumption (−10%) | 25 k$ | ⚡ auto |
| Critic previews / PR | assumption (−5%) | 15 k$ | ⚡ auto |

`Expected benefit = (p_before − p_after) × revenue at risk`, where revenue at risk is the gap between the median sales of good and negative games on that platform × $40. The plan holds up to 3 measures with a positive net benefit; at low risk, monitoring only.

- **Agent tools:** `get_prediction`, `explain_prediction`, `find_similar_games`, `get_publisher_track_record`, `evaluate_preventive_measures`, `search_knowledge_base` (RAG), `submit_action_plan`.
- **RAG:** the `docs/kb/` knowledge base (measures playbook, company policy, facts computed from the data) + the log of past manager decisions; TF-IDF search over character n-grams (RU/RO/EN); retrieved fragments go into the agent's report (`nrg/rag.py`).
- **LLM (llama-cpp-python):** `Qwen2.5-3B-Instruct-Q4_K_M.gguf` (~2 GB) on GPU (RTX 3060, Docker) by default, 7B can be enabled in `.env`. Tool calling is hand-written in Qwen2.5's native format (`<tools>`, `<tool_call>{...}</tool_call>`, `<tool_response>`); the same code works with the in-process model and with `llama_cpp.server` (Docker).
- **Separation of roles and guardrails:** the LLM *makes the decision* and writes the analyst's comment, while **every figure in the report comes from the tools/DB**, so the model cannot distort it. An `enum` of allowed codes; unknown codes are rejected; the plan is submitted exactly once (otherwise the decision module's plan is used); monitoring only at low risk; a filter for Chinese characters (a Qwen quirk). Without a model, a deterministic rule-based agent runs with the same tools.
- **Human-in-the-loop:** `submit_action_plan` → n8n: cheap measures become a team task + a Google Sheets row; expensive ones go to the manager by e-mail with Approve / Reject links, and the decision returns through FastAPI to n8n.
- **RPA, automatic data refresh** (`nrg/refresh.py`, `POST /data/refresh`, n8n "Every day 08:00"): a CSV of new games in `data/incoming/` → row validation → DB (duplicates are skipped) → prediction for not-yet-released games → RAG facts recomputed → log + Google Sheets → e-mail to the team about risky games. Sample file: `docs/examples/incoming_example.csv`.
- **Agent evaluation** (`python -m nrg.eval_agent --tag 3b`: 30 test games from 2013–2016 in a sandbox, plan compared with the decision module's): with Qwen2.5-3B on an RTX 3060, 30 of 30 runs finished in LLM mode and queried the knowledge base, 15 s per run on average; for medium and high risk the LLM plan reaches 40% of the decision module's optimal benefit (it almost always picks only QA), so the decision module remains the reference and expensive measures are decided by a human ([details in Russian](README.md#оценка-агента)).

## Run
Locally (Windows):
```bash
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m nrg.db
.venv\Scripts\python -m nrg.train
.venv\Scripts\streamlit run app/streamlit_app.py
.venv\Scripts\uvicorn api.main:app --port 8000
```
LLM agent (llama-cpp-python from prebuilt CPU wheels, no compiler needed) and the model (~2 GB) in `models/`; the agent loads it on first run, and another GGUF model (e.g. 7B: better but slower) can be set in `LLM_MODEL_PATH`:
```bash
.venv\Scripts\pip install -r requirements-llm.txt --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu
.venv\Scripts\hf download Qwen/Qwen2.5-3B-Instruct-GGUF qwen2.5-3b-instruct-q4_k_m.gguf --local-dir models
```
MLflow UI, regression, AutoML (PyCaret 3.3, Python ≤ 3.11, separate `.venv-automl`), data refresh and tests (`.venv\Scripts\python -m pytest -q`): [full command list in Russian](README.md#локально-windows).

- **Docker (whole stack):** `docker compose up -d --build` (the model must be in `models/`; the `llm` container runs `llama_cpp.server` on port 8080), then `docker compose exec n8n sh /workflows/setup_n8n.sh` (imports the workflow and the Mailpit SMTP credential and activates it) and `docker compose restart n8n`.
- App: http://localhost:8501 · API: http://localhost:8000/docs · n8n: http://localhost:5678 · test mailbox (Mailpit): http://localhost:8025 · MLflow: `docker compose --profile mlflow up -d` → http://localhost:5000
- Full setup guide in Russian: [n8n](README.md#настройка-n8n) (without n8n, events are written to `data/outbox.jsonl`) · [real e-mail via Gmail](README.md#настоящая-почта-gmail) · [Google Sheets log](README.md#google-sheets-журнал-действий-и-решений) · [remote access over WireGuard / LAN](README.md#удалённый-доступ-wireguard--локальная-сеть) · [NVIDIA GPU for the LLM](README.md#gpu-nvidia-для-llm-агента) (without a GPU: `Dockerfile.llm-cpu`).

## Demo scenario (defense)
A step-by-step script with games, figures and talking points (in Russian): [docs/DEMO.md](docs/DEMO.md).

## Project structure
```
negative-review-guard/
├── nrg/                    # system core
│   ├── sources, db, quality, features          # 2 sources → SQLite, quality checks for both sources, leakage-free features
│   ├── train, ensembles, calibration, regression, export_dataset   # 11 models → tuning → ensembles, Platt, score regression, PyCaret export
│   ├── explain, predict, actions, drift        # SHAP, prediction service, measure catalog + what-if + cost/benefit, PSI drift
│   └── agent, llm, rag, refresh, eval_agent, automation, config, i18n   # AI agent, Qwen tool calling, RAG, RPA, agent evaluation, n8n, settings, RU/RO/EN
├── app/streamlit_app.py    # web app
├── api/main.py             # REST API (FastAPI)
├── n8n/                    # n8n workflow, generator, setup script, Mailpit SMTP
├── models/                 # GGUF model for the agent (not in git)
├── automl/                 # PyCaret AutoML (Python 3.11, .venv-automl)
├── docs/                   # DEMO.md, METHODOLOGY.md, kb/ (knowledge base), examples/, report/ (thesis report and slides)
├── notebooks/              # 01 EDA and modeling, 02 AutoML PyCaret (executed)
├── tests/                  # pytest
├── data/ artifacts/ reports/
├── Dockerfile, Dockerfile.llm, docker-compose.yml, requirements*.txt, .env.example
```

## Limitations
- Pre-release features only → moderate quality (test PR-AUC ≈ 0.29 with a 14% flop rate, i.e. ≈ 2× the baseline); the model is a prioritization tool, not an oracle.
- Game length and number of players are known only for some games (CORGIS); there is no release month, so seasonality is captured only through the console cycle.
- The effect of process measures (QA, playtest, PR) is an explicit assumption, not a model output; the effect of *simulated* measures is a correlational what-if.
- Data up to 2016: real-world use requires retraining on current data (drift monitoring and RPA loading are in place).
