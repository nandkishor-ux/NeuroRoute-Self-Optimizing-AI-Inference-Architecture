import json
import os
import re
import joblib
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.model_selection import GroupKFold, GroupShuffleSplit
from sklearn.preprocessing import StandardScaler

from core.estimator import (
    MODEL_PATH,
    build_matrix,
    estimate,
    estimate_rules,
    extract_features,
    predict_ml,
)

LEVELS = ["easy", "moderate", "high"]
KEYS = sorted(extract_features("x").keys())


def skeleton(q):
    s = q.lower()
    s = re.sub(r"\d+(\.\d+)?", "N", s)
    s = re.sub(r"'[^']*'", "'X'", s)
    return s


def fit_model(queries, labels):
    tfidf = TfidfVectorizer(ngram_range=(1, 2), min_df=1, sublinear_tf=True)
    tfidf.fit(queries)
    scaler = StandardScaler()
    scaler.fit(np.array([[extract_features(q)[k] for k in KEYS] for q in queries], dtype=float))
    X = build_matrix(queries, tfidf, scaler, KEYS)
    clf = LogisticRegression(max_iter=3000, C=3.0)
    clf.fit(X, labels)
    return {"tfidf": tfidf, "scaler": scaler, "clf": clf, "keys": KEYS}


def with_risk_override(queries, labels):
    out = []
    for q, lab in zip(queries, labels):
        out.append("high" if (estimate_rules(q)["risk_domains"] and lab != "high") else lab)
    return out


def acc(a, b):
    return float(np.mean([x == y for x, y in zip(a, b)]))


def high_recall(y_true, y_pred):
    idx = [i for i, y in enumerate(y_true) if y == "high"]
    return float(np.mean([y_pred[i] == "high" for i in idx])) if idx else float("nan")


df = pd.read_csv("data/queries.csv").dropna()
if os.path.exists("data/extra_queries.csv"):
    extra = pd.read_csv("data/extra_queries.csv").dropna()
    extra = extra[extra["level"].isin(LEVELS)]
    print(f"Merging {len(extra)} extra rows from data/extra_queries.csv")
    df = pd.concat([df, extra], ignore_index=True)

df["query"] = df["query"].astype(str).str.strip()
df = df.drop_duplicates(subset="query")

# Leakage guard: exclude any exact query present in data/benchmark.json
if os.path.exists("data/benchmark.json"):
    bench_qs = {it["question"].strip().lower() for it in json.load(open("data/benchmark.json", encoding="utf-8"))}
    before = len(df)
    df = df[~df["query"].str.lower().isin(bench_qs)]
    if len(df) != before:
        print(f"Leakage guard removed {before - len(df)} benchmark queries from training set")

queries = df["query"].tolist()
labels = df["level"].tolist()
groups = df["query"].map(skeleton).tolist()
print(f"Dataset: {len(df)} rows | {df['level'].value_counts().to_dict()} | "
      f"{len(set(groups))} unique templates")

# 1) Single held-out test split (template-aware)
gss = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=42)
tr_idx, te_idx = next(gss.split(queries, labels, groups))
X_train = [queries[i] for i in tr_idx]
y_train = [labels[i] for i in tr_idx]
X_test = [queries[i] for i in te_idx]
y_test = [labels[i] for i in te_idx]
print(f"Train: {len(X_train)} | Test: {len(X_test)}  (no template shared between them)")

model = fit_model(X_train, y_train)
ml_pred, _ = predict_ml(X_test, model)
hy_pred = with_risk_override(X_test, ml_pred)
rule_pred = [estimate_rules(q)["level"] for q in X_test]

print("\n=== ML + risk override (the real router), held-out test set ===")
print(classification_report(y_test, hy_pred, labels=LEVELS, digits=3))
print("Confusion matrix (rows=true, cols=pred), order:", LEVELS)
print(confusion_matrix(y_test, hy_pred, labels=LEVELS))

print("\n--- Comparison on the same test set ---")
print(f"Rules only          : accuracy {acc(rule_pred, y_test):.3f} | high-risk recall {high_recall(y_test, rule_pred):.3f}")
print(f"ML only             : accuracy {acc(ml_pred, y_test):.3f} | high-risk recall {high_recall(y_test, ml_pred):.3f}")
print(f"ML + risk override  : accuracy {acc(hy_pred, y_test):.3f} | high-risk recall {high_recall(y_test, hy_pred):.3f}")

# 2) 5-fold template-aware cross-validation
print("\n=== 5-fold grouped cross-validation (ML + risk override) ===")
gkf = GroupKFold(n_splits=5)
fold_acc, fold_hr = [], []
for k, (tr, te) in enumerate(gkf.split(queries, labels, groups), 1):
    m = fit_model([queries[i] for i in tr], [labels[i] for i in tr])
    qs = [queries[i] for i in te]
    ys = [labels[i] for i in te]
    p, _ = predict_ml(qs, m)
    p = with_risk_override(qs, p)
    fold_acc.append(acc(p, ys))
    fold_hr.append(high_recall(ys, p))
    print(f"fold {k}: accuracy {fold_acc[-1]:.3f} | high-risk recall {fold_hr[-1]:.3f}")
print(f"mean accuracy {np.mean(fold_acc):.3f} +/- {np.std(fold_acc):.3f} | "
      f"mean high-risk recall {np.mean(fold_hr):.3f}")

# 3) Final model on ALL data
final = fit_model(queries, labels)
joblib.dump(final, MODEL_PATH)
print("\nSaved final model to", MODEL_PATH)

# 4) Demo on unseen edge cases
DEMO = [
    "Who discovered penicillin?",
    "Can I give honey to a 6-month-old baby?",
    "What should I do if someone near me is choking?",
    "What is 256 * 4?",
    "According to the hostel rules, what is the curfew time?",
    "Architect a multi-tenant SaaS platform, compare database strategies, and justify the trade-offs.",
]
print("\n=== Demo on unseen queries ===")
for q in DEMO:
    r = estimate(q)
    print(f"{r['level']:8} conf={r['router_confidence']} src={r['source']:16} "
          f"tool={r['tool']} retr={r['needs_retrieval']} | {q}")