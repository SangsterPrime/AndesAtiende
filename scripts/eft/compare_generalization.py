"""Offline experiment only. No AWS, no model artifacts, no live endpoint changes."""
import argparse
import csv
import json
import re
import unicodedata
from collections import Counter, defaultdict

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, recall_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline, FeatureUnion


def skeleton(text):
    text = unicodedata.normalize("NFKD", text.casefold())
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"\\[nr]", " ", text)
    text = re.sub(r"\[dato_redactado\]", " ", text)
    text = re.sub(r"enviado desde mi (?:iphone|android)", " ", text)
    text = re.sub(r"\d+(?:[.,]\d+)*", " NUM ", text)
    text = re.sub(r"[^a-zA-Z]+", " ", text)
    return " ".join(text.lower().split())


def model(candidate):
    word = TfidfVectorizer(lowercase=True, strip_accents="unicode", ngram_range=(1, 2),
                          min_df=2, max_features=12000, sublinear_tf=True)
    features = word if not candidate else FeatureUnion([
        ("word", word),
        ("char", TfidfVectorizer(analyzer="char_wb", strip_accents="unicode",
                                 ngram_range=(3, 5), min_df=2,
                                 max_features=16000, sublinear_tf=True)),
    ])
    return Pipeline([
        ("features", features),
        ("classifier", LogisticRegression(max_iter=500, class_weight="balanced", random_state=42)),
    ])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_path")
    args = parser.parse_args()
    unique = {}
    rows = 0
    with open(args.csv_path, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            t = (row.get("texto_consulta") or "").strip()
            y = (row.get("categoria") or "").strip()
            if len(t) < 3 or not y:
                continue
            rows += 1
            if t in unique and unique[t] != y:
                raise ValueError("Exact duplicate has inconsistent labels")
            unique[t] = y
    x, y = list(unique), list(unique.values())
    groups = [skeleton(t) or t for t in x]
    by_group = defaultdict(set)
    by_class = defaultdict(set)
    for g, label in zip(groups, y):
        by_group[g].add(label)
        by_class[label].add(g)
    classes = sorted(by_class)
    n_splits = min(3, min(map(len, by_class.values())))
    print(json.dumps({"rows": rows, "unique_texts": len(x), "normalized_groups": len(by_group),
                      "mixed_label_groups": sum(len(v)>1 for v in by_group.values()),
                      "groups_per_class": {k: len(v) for k, v in sorted(by_class.items())},
                      "folds": n_splits}), flush=True)
    if n_splits < 2:
        print("Insufficient independent groups for grouped CV; obtain more labeled templates.")
        return
    splits = list(StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=42).split(x, y, groups))
    for name, candidate in [("word_baseline", False), ("word_plus_char", True)]:
        truth, preds = [], []
        for fold, (train, test) in enumerate(splits, 1):
            assert {groups[i] for i in train}.isdisjoint(groups[i] for i in test)
            train_classes = {y[i] for i in train}
            test_classes = {y[i] for i in test}
            if train_classes != set(classes):
                print(json.dumps({"model": name, "fold": fold, "warning": "missing training classes",
                                  "missing": sorted(set(classes)-train_classes)}))
            pipe = model(candidate)
            pipe.fit([x[i] for i in train], [y[i] for i in train])
            p = list(pipe.predict([x[i] for i in test]))
            actual = [y[i] for i in test]
            truth.extend(actual)
            preds.extend(p)
            print(json.dumps({"model": name, "fold": fold, "n_test": len(test),
                              "test_classes": sorted(test_classes),
                              "accuracy": round(accuracy_score(actual,p),4),
                              "macro_f1": round(f1_score(actual,p,labels=classes,average="macro",zero_division=0),4)}), flush=True)
        print(json.dumps({"model": name, "out_of_fold_n": len(truth),
                          "accuracy": round(accuracy_score(truth,preds),4),
                          "macro_f1": round(f1_score(truth,preds,labels=classes,average="macro",zero_division=0),4),
                          "recall_per_class": dict(zip(classes, map(float, recall_score(truth,preds,labels=classes,average=None,zero_division=0))))}), flush=True)


if __name__ == "__main__":
    main()
