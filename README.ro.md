# 🎮 Negative Review Guard

**Implementarea unui sistem de prognozare a recenziilor negative ale clienților și de selecție automată a măsurilor de prevenire**

[🇷🇺 Русский](README.md) · 🇷🇴 Română · [🇬🇧 English](README.en.md)

[![tests](https://github.com/Dwarfpt/Machine-Learning-Master/actions/workflows/tests.yml/badge.svg)](https://github.com/Dwarfpt/Machine-Learning-Master/actions/workflows/tests.yml) ![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white) ![LightGBM](https://img.shields.io/badge/model-LightGBM-EB6C2D) ![SHAP](https://img.shields.io/badge/XAI-SHAP-8A2BE2) ![LLM](https://img.shields.io/badge/agent-Qwen2.5%20%C2%B7%20llama--cpp-4B5563) ![n8n](https://img.shields.io/badge/RPA-n8n-EA4B71?logo=n8n&logoColor=white) ![Docker](https://img.shields.io/badge/Docker-Compose%20%2B%20GPU-2496ED?logo=docker&logoColor=white)

Sistem ML end-to-end: **Date → ML → Predicție → Explicație (SHAP) → Agent AI → Acțiune (n8n, Human-in-the-loop)**. Un editor de jocuri video estimează **înainte de lansare** probabilitatea ca jocul să primească o recenzie negativă de la critici, înțelege *de ce*, iar agentul alege măsurile de prevenire rentabile și le lansează (cele costisitoare — după aprobarea managerului).

## Pornire rapidă
Întregul sistem (API, aplicația web, LLM pe GPU, n8n, e-mail):
```bash
git clone https://github.com/Dwarfpt/Machine-Learning-Master.git
cd Machine-Learning-Master
cp .env.example .env
pip install huggingface_hub && hf download Qwen/Qwen2.5-3B-Instruct-GGUF qwen2.5-3b-instruct-q4_k_m.gguf --local-dir models
docker compose up -d --build
docker compose exec n8n sh /workflows/setup_n8n.sh && docker compose restart n8n
```
Apoi deschideți http://localhost:8501. Detalii — în secțiunea [Rulare](#rulare); scenariul pentru susținere — [docs/DEMO.md](docs/DEMO.md) (în limba rusă).

## Capturi de ecran
| | |
|---|---|
| <img src="docs/img/1_dashboard.png" width="420"><br>Dashboard și calitatea datelor | <img src="docs/img/2_models.png" width="420"><br>Compararea modelelor și SHAP |
| <img src="docs/img/3_prediction.png" width="420"><br>Predicție, factori SHAP și evaluarea măsurilor | <img src="docs/img/4_agent.png" width="420"><br>Raportul agentului AI și acțiunile create |
| <img src="docs/img/5_approvals.png" width="420"><br>Coada de aprobare (Human-in-the-loop) | <img src="docs/img/6_monitoring.png" width="420"><br>Monitorizare și data drift |

## Arhitectură
```mermaid
flowchart LR
    K[(Kaggle: 16 719 jocuri<br/>VGChartz + Metacritic)] --> DB[(SQLite<br/>kaggle_raw / corgis_raw /<br/>games / predictions /<br/>actions / agent_runs)]
    C[(CORGIS: 1 212 jocuri<br/>durată, jucători)] --> DB
    IN[/data/incoming/*.csv<br/>jocuri noi/] -->|RPA, zilnic la 08:00| DB
    DB --> Q[Verificarea calității<br/>ambelor surse + EDA]
    DB --> F[Caracteristici fără scurgeri de date<br/>+ ciclul consolei]
    F --> M[11 modele → optimizare → ansambluri<br/>CV PR-AUC → cel mai bun<br/>calibrare Platt]
    F -.-> AU[AutoML PyCaret<br/>+ regresie]
    M --> P[Probabilitatea prezisă<br/>a unei recenzii negative]
    P --> X[Explicație SHAP]
    P & X --> D[Modul de decizie<br/>what-if prin model<br/>cost / beneficiu]
    KB[(Baza de cunoștințe RAG<br/>playbook, politică,<br/>fapte din date, decizii)] --> A
    D --> A{{Agent AI<br/>llama-cpp-python, Qwen<br/>7 instrumente}}
    A -->|submit_action_plan| N[n8n]
    N -->|ieftin| T[Sarcină pentru echipă + Google Sheets]
    N -->|scump| H[E-mail către manager<br/>Approve / Reject] --> API[FastAPI] --> N
    UI[Streamlit: 5 pagini, RU/RO/EN] --- P & X & A & H
    M -.-> ML[MLflow]
    P -.-> DR[Data drift PSI]
```

## Corespondența cu cerințele
| # | Cerință | Implementare |
|---|---|---|
| 1 | Date și bază de date | **2 surse** (Kaggle + CORGIS) → SQLite: tabelele sursă + tabelul unificat `games` (`nrg/sources.py`, `nrg/db.py`); 23 de verificări ale calității pentru ambele surse (`nrg/quality.py`); EDA în `notebooks/01_EDA_and_modeling.ipynb` și în dashboard |
| 2 | Model Machine Learning (≥2) | **11 modele** din 7 familii + baseline → optimizarea hiperparametrilor pentru primele trei → ansambluri (vot 3 din 5, mediere, stacking); CV stratificată 5-fold, selecție după PR-AUC, test temporal pe 2013–2016 (`nrg/train.py`). Plus **regresia** scorului (`nrg/regression.py`) și **AutoML PyCaret** (`automl/`, `notebooks/02_AutoML_PyCaret.ipynb`) |
| 3 | Explainable AI | SHAP (Tree/Linear/Permutation), valorile sunt însumate pe caracteristicile originale; importanța globală + beeswarm + explicația textuală a fiecărei predicții în 3 limbi (`nrg/explain.py`) |
| 4 | Aplicație web | Streamlit (`app/streamlit_app.py`): dashboard, modele/XAI/regresie/AutoML, formular pentru un joc nou, predicție + SHAP + măsuri + agent, coada de aprobare, monitorizare + actualizarea datelor. REST API (`api/main.py`, Swagger la `/docs`) |
| 5 | Agent AI | `nrg/agent.py`: LLM local **Qwen2.5 (GGUF) prin llama-cpp-python** pe GPU, tool calling în formatul Qwen, **7 instrumente** (BD, ML, SHAP, what-if, **RAG — baza de cunoștințe**, acțiune). Guardrails + fallback rule-based |
| 6 | RPA / n8n | `n8n/nrg_workflow.json`: (1) acțiune → Google Sheets → aprobarea managerului prin e-mail (**Human-in-the-loop**) → API → sarcină; (2) decizia managerului; (3) **actualizarea zilnică automată a datelor**: jocuri noi → verificare → BD → predicție → e-mail despre jocurile riscante |
| 7 | Bonus | MLflow, Docker Compose + GPU, data drift (PSI), evaluarea calității agentului, pytest + GitHub Actions |

Analiza observațiilor profesorului (metrici, eșantionare, modele, AI agent vs Agentic AI, RAG, RPA) — [docs/METHODOLOGY.md](docs/METHODOLOGY.md) (în limba rusă).
Materiale pentru susținere — [docs/report/](docs/report/): prezentare (7 diapozitive), raportul tezei, pregătire; PDF în `pdf/`, prezentare extinsă (15) în `extra/`, scripturi în `_source/`.

## Date
| Sursă | Rânduri | Ce oferă |
|---|---|---|
| [Kaggle: Video Game Sales with Ratings](https://www.kaggle.com/datasets/rush4ratio/video-game-sales-with-ratings) (VGChartz + Metacritic, 2016) | 16 719 | scorul criticilor, genul, editorul, dezvoltatorul, ESRB, vânzările pe regiuni, scorurile utilizatorilor; 31 de platforme, 1980–2016 |
| [CORGIS Video Games](https://corgis-edu.github.io/corgis/csv/video_games/) | 1 212 | durata jocului (HowLongToBeat), numărul de jucători; 5 console, 2004–2008 |
| **Unificat** (`games`) | **16 552** | **8 140 cu scorul criticilor**; 1 099 de jocuri găsite în ambele surse (diferența medie a scorurilor 0.14 — același Metacritic) |

- Variabila țintă: **recenzie negativă = scorul criticilor < 60** (23.3 % din jocuri). CSV-ul Kaggle se descarcă automat la prima pornire (`nrg/sources.py`), iar CORGIS se află în depozit.
- **Calitatea datelor și scurgerile de date (leakage):** 51 % din rândurile Kaggle nu au scor (nu intră în antrenare); `user_score='tbd'`; 4 jocuri „din viitor”; duplicate; 6 coloane constante în CORGIS (reconstruite din platformă și titlu). Vânzările, scorurile și numărul de recenzii ale utilizatorilor sunt cunoscute doar după lansare → **excluse din caracteristici**. Istoricul editorului și al studioului se calculează doar pe anii anteriori. **Sezonalitate:** luna lansării lipsește din date, de aceea ciclul pieței este modelat prin vârsta platformei (`console_age`) și tendința pe ani.

## Rezultatele modelelor

Antrenare — lansările până în 2012 (7 149 de jocuri, 25 % eșecuri) · test — 2013–2016 (991 de jocuri, 14 %) · selecție după CV PR-AUC.

| Etapă | Model | CV PR-AUC | Test PR-AUC | Test ROC-AUC |
|---|---|---|---|---|
| — | Baseline | 0.246 | 0.142 | 0.500 |
| 1 | Logistic Regression | 0.467 | 0.311 | 0.714 |
| 1 | K-Nearest Neighbors | 0.470 | 0.322 | 0.729 |
| 1 | SVM (RBF) | 0.503 | 0.342 | 0.760 |
| 1 | Random Forest | 0.539 | 0.306 | 0.738 |
| 1 | XGBoost | 0.540 | 0.316 | 0.746 |
| 1 | LightGBM | 0.550 | 0.291 | 0.743 |
| 2 | **LightGBM (tuned) ✅** | **0.574** | 0.294 | 0.737 |
| 3 | Vot majoritar (3 din 5) | 0.488 | 0.259 | 0.696 |
| 3 | Medierea probabilităților | 0.574 | 0.311 | 0.736 |
| 3 | Stacking | 0.486 | 0.281 | 0.712 |

Tabelul complet (plus Naive Bayes, Decision Tree, Extra Trees, AdaBoost, Gradient Boosting) — pe pagina „Modele și XAI”. Toate modelele sunt ≈ de 2 ori mai bune decât baseline-ul. Modelul de lucru este calibrat (Platt), cu prag ales după F2: pe test găsește **68 % din eșecuri**. **Regresia** scorului: MAE 8.3 puncte (CV), R² 0.42. **PyCaret** a ales independent Random Forest (CV PR-AUC 0.573). Factorii principali (SHAP): istoricul studioului dezvoltator, tendința pe ani, experiența studioului, numărul de platforme, continuarea (sequel), vârsta platformei.

## Modulul de decizie și agentul AI

Catalogul măsurilor (`nrg/actions.py`); 🔒 = necesită aprobarea managerului, ⚡ = se lansează automat:

| Măsură | Tip | Cost | Aprobare |
|---|---|---|---|
| Extinderea conținutului (+50% poveste) | simulated (what-if prin model) | 180 k$ | 🔒 |
| Adăugarea modului multiplayer (până la 4) | simulated | 120 k$ | 🔒 |
| Lansare pe încă o platformă | simulated | 250 k$ | 🔒 |
| Amânarea lansării cu 3 luni | assumption (−25% risc) | 300 k$ | 🔒 mereu |
| Testare QA extinsă | assumption (−15%) | 60 k$ | 🔒 (> 50 k$) |
| Playtest cu focus-grup | assumption (−10%) | 25 k$ | ⚡ automat |
| Preview pentru critici / PR | assumption (−5%) | 15 k$ | ⚡ automat |

`Beneficiu așteptat = (p_înainte − p_după) × venit expus riscului`, unde venitul expus riscului este diferența dintre vânzările mediane ale jocurilor bune și ale celor negative pe platforma respectivă × $40. Planul cuprinde până la 3 măsuri cu beneficiu net pozitiv; la risc scăzut — doar monitorizare.

- **Instrumentele agentului:** `get_prediction`, `explain_prediction`, `find_similar_games`, `get_publisher_track_record`, `evaluate_preventive_measures`, `search_knowledge_base` (RAG), `submit_action_plan`.
- **RAG:** baza de cunoștințe `docs/kb/` (playbook-ul măsurilor, politica companiei, fapte calculate din date) + jurnalul deciziilor anterioare ale managerului; căutare TF-IDF pe n-grame de caractere (RU/RO/EN); fragmentele găsite ajung în raportul agentului (`nrg/rag.py`).
- **LLM (llama-cpp-python):** implicit `Qwen2.5-3B-Instruct-Q4_K_M.gguf` (~2 GB) pe GPU (RTX 3060, Docker), 7B se activează în `.env`. Tool calling-ul este implementat manual în formatul nativ Qwen2.5 (`<tools>`, `<tool_call>{...}</tool_call>`, `<tool_response>`); același cod funcționează atât cu modelul în proces, cât și cu `llama_cpp.server` (Docker).
- **Separarea rolurilor și guardrails:** LLM-ul *ia decizia* și scrie comentariul analistului, iar **toate cifrele din raport provin din instrumente/BD**, deci modelul nu le poate denatura. `enum` de coduri permise; codurile inexistente sunt respinse; planul se fixează exact o dată (altfel se folosește planul modulului de decizie); la risc scăzut — doar monitorizare; filtru pentru caracterele chinezești (o particularitate a Qwen). Fără model funcționează un agent rule-based determinist cu aceleași instrumente.
- **Human-in-the-loop:** `submit_action_plan` → n8n: măsurile ieftine devin o sarcină pentru echipă + un rând în Google Sheets, iar cele scumpe ajung la manager prin e-mail cu linkuri Approve / Reject; decizia revine prin FastAPI în n8n.
- **RPA — actualizarea automată a datelor** (`nrg/refresh.py`, `POST /data/refresh`, n8n „Every day 08:00”): CSV cu jocuri noi în `data/incoming/` → verificarea rândurilor → BD (duplicatele sunt omise) → predicție pentru jocurile încă nelansate → recalcularea faptelor RAG → jurnal + Google Sheets → e-mail către echipă despre jocurile riscante. Fișier-exemplu: `docs/examples/incoming_example.csv`.
- **Evaluarea agentului** (`python -m nrg.eval_agent --tag 3b`: 30 de jocuri de test din 2013–2016 într-un sandbox, planul comparat cu cel al modulului de decizie): cu Qwen2.5-3B pe RTX 3060, 30 din 30 de rulări s-au încheiat în modul LLM și au consultat baza de cunoștințe, în medie 15 s per rulare; pentru risc mediu și ridicat, planul LLM atinge 40 % din beneficiul optim al modulului de decizie (aproape mereu alege doar QA), de aceea modulul de decizie rămâne referința, iar măsurile costisitoare le decide omul ([detalii în limba rusă](README.md#оценка-агента)).

## Rulare
Local (Windows):
```bash
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m nrg.db
.venv\Scripts\python -m nrg.train
.venv\Scripts\streamlit run app/streamlit_app.py
.venv\Scripts\uvicorn api.main:app --port 8000
```
Agentul LLM (llama-cpp-python din wheel-uri CPU precompilate, fără compilator) și modelul (~2 GB) în `models/`; agentul încarcă modelul la prima rulare, iar alt model GGUF (de exemplu, 7B — mai bun, dar mai lent) se poate indica în `LLM_MODEL_PATH`:
```bash
.venv\Scripts\pip install -r requirements-llm.txt --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu
.venv\Scripts\hf download Qwen/Qwen2.5-3B-Instruct-GGUF qwen2.5-3b-instruct-q4_k_m.gguf --local-dir models
```
MLflow UI, regresie, AutoML (PyCaret 3.3, Python ≤ 3.11, mediu separat `.venv-automl`), actualizarea datelor și teste (`.venv\Scripts\python -m pytest -q`): [lista completă de comenzi, în limba rusă](README.md#локально-windows).

- **Docker (tot sistemul):** `docker compose up -d --build` (modelul trebuie să fie în `models/`; containerul `llm` pornește `llama_cpp.server` pe portul 8080), apoi `docker compose exec n8n sh /workflows/setup_n8n.sh` (importă workflow-ul și credențialul SMTP Mailpit și îl activează) și `docker compose restart n8n`.
- Aplicația: http://localhost:8501 · API: http://localhost:8000/docs · n8n: http://localhost:5678 · e-mail de test (Mailpit): http://localhost:8025 · MLflow: `docker compose --profile mlflow up -d` → http://localhost:5000
- Ghidul complet de configurare, în limba rusă: [n8n](README.md#настройка-n8n) (fără n8n, evenimentele se scriu în `data/outbox.jsonl`) · [e-mail real prin Gmail](README.md#настоящая-почта-gmail) · [jurnalul în Google Sheets](README.md#google-sheets-журнал-действий-и-решений) · [acces la distanță prin WireGuard / rețea locală](README.md#удалённый-доступ-wireguard--локальная-сеть) · [GPU NVIDIA pentru LLM](README.md#gpu-nvidia-для-llm-агента) (fără GPU: `Dockerfile.llm-cpu`).

## Scenariul demonstrației (susținere)
Scenariul pas cu pas, cu jocuri, cifre și replici (în limba rusă): [docs/DEMO.md](docs/DEMO.md).

## Structura proiectului
```
negative-review-guard/
├── nrg/                    # nucleul sistemului
│   ├── sources, db, quality, features          # 2 surse → SQLite, verificarea calității ambelor surse, caracteristici fără scurgeri de date
│   ├── train, ensembles, calibration, regression, export_dataset   # 11 modele → optimizare → ansambluri, Platt, regresia scorului, export pentru PyCaret
│   ├── explain, predict, actions, drift        # SHAP, serviciul de predicții, catalogul măsurilor + what-if + cost/beneficiu, PSI drift
│   └── agent, llm, rag, refresh, eval_agent, automation, config, i18n   # agent AI, tool calling Qwen, RAG, RPA, evaluarea agentului, n8n, setări, RU/RO/EN
├── app/streamlit_app.py    # aplicația web
├── api/main.py             # REST API (FastAPI)
├── n8n/                    # workflow n8n, generator, script de configurare, SMTP Mailpit
├── models/                 # modelul GGUF pentru agent (nu este în git)
├── automl/                 # PyCaret AutoML (Python 3.11, .venv-automl)
├── docs/                   # DEMO.md, METHODOLOGY.md, kb/ (baza de cunoștințe), examples/, report/ (raportul și diapozitivele)
├── notebooks/              # 01 EDA și modelare, 02 AutoML PyCaret (executate)
├── tests/                  # pytest
├── data/ artifacts/ reports/
├── Dockerfile, Dockerfile.llm, docker-compose.yml, requirements*.txt, .env.example
```

## Limitări
- Doar caracteristici disponibile înainte de lansare → calitate moderată (test PR-AUC ≈ 0.29 la o pondere a eșecurilor de 14 %, adică ≈ 2× baseline); modelul este un instrument de prioritizare, nu un oracol.
- Durata jocului și numărul de jucători sunt cunoscute doar pentru o parte din jocuri (CORGIS); luna lansării lipsește, deci sezonalitatea este surprinsă doar prin ciclul consolei.
- Efectul măsurilor de proces (QA, playtest, PR) este o ipoteză explicită, nu un rezultat al modelului; efectul măsurilor *simulated* este un what-if corelațional.
- Date până în 2016: pentru utilizarea reală este necesară reantrenarea pe date actuale (există monitorizarea drift-ului și încărcarea prin RPA).
