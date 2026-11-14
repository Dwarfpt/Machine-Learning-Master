"""AutoML with LazyPredict (~30+ sklearn/boosting models) and H2O AutoML (dozens/hundreds of models + ensembles).

Runs in the Python 3.11 AutoML environment (requires Java 21 for H2O):
    .venv-automl\\Scripts\\python automl\\lazy_h2o.py --minutes 15
Input : data/processed/train.csv, test.csv  (from `python -m nrg.export_dataset`)
Output: reports/automl_lazy_classification.csv, reports/automl_lazy_regression.csv,
        reports/automl_h2o_leaderboard.csv, reports/automl_h2o_regression.csv,
        reports/automl_more_summary.json
"""
from __future__ import annotations

import argparse
import json
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, mean_absolute_error, mean_squared_error, r2_score, roc_auc_score
from sklearn.model_selection import KFold, StratifiedKFold, cross_val_score

warnings.filterwarnings("ignore")

ROOT = Path(__file__).resolve().parent.parent
DATA, REPORTS = ROOT / "data" / "processed", ROOT / "reports"
CAT = ["console", "rating", "publisher_main"]
SEED = 42
NEG_THR = 60.0


def pr_auc(y_true, y_pred) -> float:
    """Custom PR-AUC metric for LazyClassifier."""
    return float(average_precision_score(y_true, y_pred))


pr_auc.__name__ = "PR-AUC"


def reg_pr_auc(y_true, y_pred) -> float:
    """Custom PR-AUC metric for LazyRegressor (ranking flops score < 60 by 60 - pred)."""
    flop_true = (np.asarray(y_true, dtype=float) < NEG_THR).astype(int)
    return float(average_precision_score(flop_true, NEG_THR - np.asarray(y_pred, dtype=float)))


reg_pr_auc.__name__ = "PR-AUC"


def _score_pr_auc(pipe, X_te: pd.DataFrame, y_te: np.ndarray, fallback: float) -> float:
    """Compute continuous-score PR-AUC when predict_proba or decision_function is available."""
    try:
        if hasattr(pipe, "predict_proba"):
            proba = pipe.predict_proba(X_te)
            if proba.ndim == 2 and proba.shape[1] >= 2:
                return float(average_precision_score(y_te, proba[:, 1]))
        if hasattr(pipe, "decision_function"):
            dec = pipe.decision_function(X_te)
            return float(average_precision_score(y_te, dec))
    except Exception:
        pass
    return float(fallback)


def run_lazypredict(train: pd.DataFrame, test: pd.DataFrame) -> dict:
    from lazypredict.Supervised import LazyClassifier, LazyRegressor

    REPORTS.mkdir(parents=True, exist_ok=True)
    X_tr = train.drop(columns=["negative", "score"])
    X_te = test.drop(columns=["negative", "score"])
    y_tr = train["negative"].astype(int).values
    y_te = test["negative"].astype(int).values
    s_tr = train["score"].astype(float).values
    s_te = test["score"].astype(float).values

    # a1) LazyClassifier on negative
    print("\n--- LazyPredict: Classification (target = negative) ---")
    clf = LazyClassifier(verbose=0, ignore_warnings=True, custom_metric=pr_auc, random_state=SEED)
    clf_board, _ = clf.fit(X_tr, X_te, y_tr, y_te)
    for name, pipe in clf.models.items():
        if name in clf_board.index:
            clf_board.loc[name, "PR-AUC"] = _score_pr_auc(pipe, X_te, y_te, clf_board.loc[name, "PR-AUC"])
    clf_board = clf_board.sort_values("PR-AUC", ascending=False)

    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
    clf_board["CV PR-AUC"] = np.nan
    for name in list(clf_board.index[:5]):
        pipe = clf.models.get(name)
        if pipe is None:
            continue
        try:
            cv_scores = cross_val_score(pipe, X_tr, y_tr, cv=skf, scoring="average_precision", n_jobs=-1)
            clf_board.loc[name, "CV PR-AUC"] = float(np.mean(cv_scores))
        except Exception:
            pass

    clf_out = clf_board.reset_index()
    clf_out.to_csv(REPORTS / "automl_lazy_classification.csv", index=False)
    print(clf_out[["Model", "Accuracy", "Balanced Accuracy", "ROC AUC", "F1 Score", "PR-AUC", "CV PR-AUC"]].head(15).to_string())

    best_clf_row = clf_out.iloc[0]
    best_clf_name = str(best_clf_row["Model"])
    best_clf_cv = float(best_clf_row["CV PR-AUC"]) if pd.notna(best_clf_row["CV PR-AUC"]) else float(best_clf_row["PR-AUC"])

    # a2) LazyRegressor on score
    print("\n--- LazyPredict: Regression (target = score) ---")
    reg = LazyRegressor(verbose=0, ignore_warnings=True, custom_metric=reg_pr_auc, predictions=True, random_state=SEED)
    reg_board, reg_preds = reg.fit(X_tr, X_te, s_tr, s_te)
    reg_board["MAE"] = [
        float(mean_absolute_error(s_te, reg_preds[m].values)) if m in reg_preds.columns else np.nan
        for m in reg_board.index
    ]
    reg_board = reg_board.sort_values("MAE", ascending=True)

    kf = KFold(n_splits=5, shuffle=True, random_state=SEED)
    reg_board["CV MAE"] = np.nan
    for name in list(reg_board.index[:5]):
        pipe = reg.models.get(name)
        if pipe is None:
            continue
        try:
            cv_scores = cross_val_score(pipe, X_tr, s_tr, cv=kf, scoring="neg_mean_absolute_error", n_jobs=-1)
            reg_board.loc[name, "CV MAE"] = float(-np.mean(cv_scores))
        except Exception:
            pass

    reg_out = reg_board.reset_index()
    reg_out.to_csv(REPORTS / "automl_lazy_regression.csv", index=False)
    print(reg_out[["Model", "MAE", "CV MAE", "RMSE", "R-Squared", "PR-AUC"]].head(15).to_string())

    best_reg_row = reg_out.iloc[0]
    best_reg_name = str(best_reg_row["Model"])
    best_reg_cv_mae = float(best_reg_row["CV MAE"]) if pd.notna(best_reg_row["CV MAE"]) else float(best_reg_row["MAE"])

    return {
        "classification": {
            "n_models": int(len(clf_out)),
            "best_model": best_clf_name,
            "cv_pr_auc": round(best_clf_cv, 4),
            "test_pr_auc": round(float(best_clf_row["PR-AUC"]), 4),
            "test_roc_auc": round(float(best_clf_row["ROC AUC"]), 4),
            "test_f1": round(float(best_clf_row["F1 Score"]), 4),
            "leaderboard_top5": clf_out[["Model", "ROC AUC", "F1 Score", "PR-AUC", "CV PR-AUC"]].head(5).round(4).to_dict(orient="records"),
        },
        "regression": {
            "n_models": int(len(reg_out)),
            "best_model": best_reg_name,
            "cv_mae": round(best_reg_cv_mae, 4),
            "test_mae": round(float(best_reg_row["MAE"]), 4),
            "test_rmse": round(float(best_reg_row["RMSE"]), 4),
            "test_r2": round(float(best_reg_row["R-Squared"]), 4),
            "test_pr_auc": round(float(best_reg_row["PR-AUC"]), 4),
            "leaderboard_top5": reg_out[["Model", "MAE", "CV MAE", "RMSE", "R-Squared", "PR-AUC"]].head(5).round(4).to_dict(orient="records"),
        },
    }


def run_h2o(train: pd.DataFrame, test: pd.DataFrame, minutes: float) -> dict:
    import h2o
    from h2o.automl import H2OAutoML

    REPORTS.mkdir(parents=True, exist_ok=True)
    clf_secs = max(30, int(round(minutes * 60)))
    reg_secs = max(30, int(round(minutes * 30)))

    print(f"\n--- H2O AutoML: init cluster (clf={clf_secs}s, reg={reg_secs}s) ---")
    h2o.init(nthreads=-1, max_mem_size="8G")
    try:
        x_cols = [c for c in train.columns if c not in ("negative", "score")]
        y_te_neg = test["negative"].astype(int).values
        s_te = test["score"].astype(float).values

        # b1) H2O AutoML Classification on negative
        print(f"\n--- H2O AutoML Classification (sort_metric=AUCPR, max_runtime_secs={clf_secs}) ---")
        tr_c = h2o.H2OFrame(train.drop(columns=["score"]))
        te_c = h2o.H2OFrame(test.drop(columns=["score"]))
        tr_c["negative"] = tr_c["negative"].asfactor()
        te_c["negative"] = te_c["negative"].asfactor()
        for c in CAT:
            tr_c[c] = tr_c[c].asfactor()
            te_c[c] = te_c[c].asfactor()

        aml_c = H2OAutoML(
            max_runtime_secs=clf_secs,
            max_models=None,
            seed=SEED,
            nfolds=5,
            balance_classes=True,
            sort_metric="AUCPR",
            verbosity="warn",
        )
        aml_c.train(x=x_cols, y="negative", training_frame=tr_c)

        lb_c = h2o.automl.get_leaderboard(aml_c, extra_columns="ALL").as_data_frame()
        if "algo" not in lb_c.columns:
            lb_c["algo"] = lb_c["model_id"].astype(str).str.split("_").str[0]

        pred_leader_c = aml_c.leader.predict(te_c).as_data_frame()
        p1_col = "p1" if "p1" in pred_leader_c.columns else pred_leader_c.columns[-1]
        leader_p1 = pred_leader_c[p1_col].values
        leader_test_pr_auc = float(average_precision_score(y_te_neg, leader_p1))
        leader_test_roc_auc = float(roc_auc_score(y_te_neg, leader_p1))

        lb_c["test_pr_auc"] = np.nan
        for i in range(min(10, len(lb_c))):
            try:
                m = h2o.get_model(str(lb_c.loc[i, "model_id"]))
                pr = m.predict(te_c).as_data_frame()
                col = "p1" if "p1" in pr.columns else pr.columns[-1]
                lb_c.loc[i, "test_pr_auc"] = float(average_precision_score(y_te_neg, pr[col].values))
            except Exception:
                pass
        if pd.isna(lb_c.loc[0, "test_pr_auc"]):
            lb_c.loc[0, "test_pr_auc"] = leader_test_pr_auc

        lb_c.to_csv(REPORTS / "automl_h2o_leaderboard.csv", index=False)
        cols_c = [c for c in ["model_id", "algo", "aucpr", "auc", "logloss", "test_pr_auc", "training_time_ms"] if c in lb_c.columns]
        print(f"H2O classification models trained: {len(lb_c)} | leader test PR-AUC: {leader_test_pr_auc:.3f}")
        print(lb_c[cols_c].head(15).to_string())

        # b2) H2O AutoML Regression on score (budget / 2)
        print(f"\n--- H2O AutoML Regression (sort_metric=MAE, max_runtime_secs={reg_secs}) ---")
        tr_r = h2o.H2OFrame(train.drop(columns=["negative"]))
        te_r = h2o.H2OFrame(test.drop(columns=["negative"]))
        for c in CAT:
            tr_r[c] = tr_r[c].asfactor()
            te_r[c] = te_r[c].asfactor()

        aml_r = H2OAutoML(
            max_runtime_secs=reg_secs,
            max_models=None,
            seed=SEED,
            nfolds=5,
            sort_metric="MAE",
            verbosity="warn",
        )
        aml_r.train(x=x_cols, y="score", training_frame=tr_r)

        lb_r = h2o.automl.get_leaderboard(aml_r, extra_columns="ALL").as_data_frame()
        if "algo" not in lb_r.columns:
            lb_r["algo"] = lb_r["model_id"].astype(str).str.split("_").str[0]

        pred_leader_r = aml_r.leader.predict(te_r).as_data_frame()["predict"].values
        leader_test_mae = float(mean_absolute_error(s_te, pred_leader_r))
        leader_test_rmse = float(np.sqrt(mean_squared_error(s_te, pred_leader_r)))
        leader_test_r2 = float(r2_score(s_te, pred_leader_r))
        leader_test_flop_pr_auc = float(average_precision_score(y_te_neg, NEG_THR - pred_leader_r))

        lb_r["test_mae"] = np.nan
        for i in range(min(10, len(lb_r))):
            try:
                m = h2o.get_model(str(lb_r.loc[i, "model_id"]))
                pr = m.predict(te_r).as_data_frame()["predict"].values
                lb_r.loc[i, "test_mae"] = float(mean_absolute_error(s_te, pr))
            except Exception:
                pass
        if pd.isna(lb_r.loc[0, "test_mae"]):
            lb_r.loc[0, "test_mae"] = leader_test_mae

        lb_r.to_csv(REPORTS / "automl_h2o_regression.csv", index=False)
        cols_r = [c for c in ["model_id", "algo", "mae", "rmse", "mse", "test_mae", "training_time_ms"] if c in lb_r.columns]
        print(f"H2O regression models trained: {len(lb_r)} | leader test MAE: {leader_test_mae:.2f}")
        print(lb_r[cols_r].head(15).to_string())

        best_c = lb_c.iloc[0]
        best_r = lb_r.iloc[0]
        return {
            "classification": {
                "n_models": int(len(lb_c)),
                "best_model": str(best_c["model_id"]),
                "best_algo": str(best_c["algo"]),
                "cv_pr_auc": round(float(best_c["aucpr"]), 4),
                "cv_roc_auc": round(float(best_c["auc"]), 4),
                "test_pr_auc": round(leader_test_pr_auc, 4),
                "test_roc_auc": round(leader_test_roc_auc, 4),
                "algo_counts": {str(k): int(v) for k, v in lb_c["algo"].value_counts().items()},
                "leaderboard_top5": lb_c[cols_c].head(5).round(4).to_dict(orient="records"),
            },
            "regression": {
                "n_models": int(len(lb_r)),
                "best_model": str(best_r["model_id"]),
                "best_algo": str(best_r["algo"]),
                "cv_mae": round(float(best_r["mae"]), 4),
                "cv_rmse": round(float(best_r["rmse"]), 4),
                "test_mae": round(leader_test_mae, 4),
                "test_rmse": round(leader_test_rmse, 4),
                "test_r2": round(leader_test_r2, 4),
                "test_pr_auc": round(leader_test_flop_pr_auc, 4),
                "algo_counts": {str(k): int(v) for k, v in lb_r["algo"].value_counts().items()},
                "leaderboard_top5": lb_r[cols_r].head(5).round(4).to_dict(orient="records"),
            },
        }
    finally:
        try:
            h2o.cluster().shutdown()
        except Exception:
            pass


def main() -> None:
    parser = argparse.ArgumentParser(description="Run LazyPredict and H2O AutoML on Negative Review Guard dataset.")
    parser.add_argument("--minutes", type=float, default=15.0,
                        help="H2O AutoML runtime budget in minutes for classification (regression uses minutes/2).")
    args = parser.parse_args()

    t0 = time.time()
    train, test = pd.read_csv(DATA / "train.csv"), pd.read_csv(DATA / "test.csv")
    print(f"Loaded train {train.shape}, test {test.shape}")

    lazy_res = run_lazypredict(train, test)
    h2o_res = run_h2o(train, test, minutes=args.minutes)

    total_models = (
        lazy_res["classification"]["n_models"]
        + lazy_res["regression"]["n_models"]
        + h2o_res["classification"]["n_models"]
        + h2o_res["regression"]["n_models"]
    )
    summary = {
        "lazypredict": lazy_res,
        "h2o": h2o_res,
        "total_models_trained": int(total_models),
        "minutes_budget": float(args.minutes),
        "seconds": round(time.time() - t0),
    }
    (REPORTS / "automl_more_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False, default=str), encoding="utf-8"
    )
    print(f"\nDone in {summary['seconds']} s | Total models trained: {total_models} -> reports/automl_more_summary.json")


if __name__ == "__main__":
    main()
