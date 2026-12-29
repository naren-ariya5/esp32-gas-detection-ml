"""
Train and evaluate gas-classification models on data/gas_dataset.csv.

Trains a Decision Tree (original approach) and a Random Forest (used by the
dashboard), reporting honest held-out accuracy with an 80/20 stratified
train/test split, per-class precision/recall, and a confusion matrix.

Usage:
    python tools/train_model.py
"""

import os

import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATASET = os.environ.get(
    "GAS_DATASET", os.path.join(BASE_DIR, "..", "data", "gas_dataset.csv")
)


def evaluate(name, model, X_train, X_test, y_train, y_test):
    model.fit(X_train, y_train)
    predictions = model.predict(X_test)
    accuracy = accuracy_score(y_test, predictions)
    print(f"\n=== {name} ===")
    print(f"Held-out test accuracy: {accuracy:.2%} "
          f"({len(y_test)} test samples)")
    print(classification_report(y_test, predictions, zero_division=0))
    print("Confusion matrix (rows = actual, cols = predicted):")
    print("Labels:", list(model.classes_))
    print(confusion_matrix(y_test, predictions, labels=model.classes_))
    return accuracy


def main():
    df = pd.read_csv(DATASET)
    df.columns = [c.strip() for c in df.columns]
    df["Label"] = df["Label"].astype(str).str.strip().str.upper()
    df = df.dropna()

    print(f"Dataset: {len(df)} rows")
    print(df["Label"].value_counts().to_string())

    X, y = df[["MQ2", "MQ3", "MQ135"]], df["Label"]
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    evaluate("Decision Tree", DecisionTreeClassifier(random_state=42),
             X_train, X_test, y_train, y_test)
    evaluate("Random Forest",
             RandomForestClassifier(n_estimators=100, random_state=42),
             X_train, X_test, y_train, y_test)


if __name__ == "__main__":
    main()
