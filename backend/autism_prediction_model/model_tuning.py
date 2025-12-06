"""
ASD Eye-Tracking Ensemble Model with Calibrated Stacking (Manual Workflow)
"""

from __future__ import annotations

import argparse
import warnings
from pathlib import Path
from typing import Dict, Optional, Tuple, Any

import joblib
import numpy as np
import pandas as pd

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from sklearn.calibration import CalibratedClassifierCV, calibration_curve
from sklearn.ensemble import RandomForestClassifier, StackingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
	accuracy_score,
	brier_score_loss,
	classification_report,
	confusion_matrix,
	f1_score,
	precision_score,
	roc_auc_score,
	recall_score,
)
from sklearn.model_selection import GridSearchCV, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from xgboost import XGBClassifier
from lightgbm import LGBMClassifier


warnings.filterwarnings("ignore")

BASE_PATH = Path("D:/SRI GANESH")
AUTISM_DIR = BASE_PATH / "autism_prediction_model"
DATA_DIR = AUTISM_DIR / "data"
MODEL_PATH = AUTISM_DIR / "final_asd_model.pkl"
CALIBRATION_FIG = AUTISM_DIR / "calibration_curve.png"


def safe_print(message: str) -> None:
	try:
		print(message)
	except UnicodeEncodeError:
		print(message.encode("ascii", "replace").decode("ascii"))


def resolve_training_data_path(path: Optional[Path]) -> Path:
	if path:
		return path
	default_path = DATA_DIR / "final_training_data_balanced.csv"
	if not default_path.exists():
		raise FileNotFoundError(
			f"[ERROR] Training data not found at {default_path}. "
			"Run convert_combined_to_model_input.py first."
		)
	return default_path


def load_dataset(path: Path) -> Tuple[pd.DataFrame, pd.Series]:
	df = pd.read_csv(path)
	if "ASD_label" not in df.columns:
		raise ValueError("[ERROR] final_training_data_balanced.csv must include an 'ASD_label' column.")

	feature_cols = [c for c in df.columns if c not in {"ASD_label", "participant_id"}]
	if not feature_cols:
		raise ValueError("[ERROR] No feature columns found for training.")

	for col in feature_cols:
		df[col] = pd.to_numeric(df[col], errors="coerce")

	df = df.dropna().reset_index(drop=True)
	X = df[feature_cols]
	y = df["ASD_label"].astype(int)
	return X, y


def tune_base_models(X: np.ndarray, y: pd.Series) -> Dict[str, Any]:
	results: Dict[str, Any] = {}

	safe_print("  Tuning RandomForest...")
	rf = RandomForestClassifier(random_state=42, n_jobs=-1)
	rf_grid = {"n_estimators": [200, 300, 400], "max_depth": [5, 7, 10, None]}
	rf_cv = GridSearchCV(rf, rf_grid, cv=5, scoring="roc_auc", n_jobs=-1, verbose=0)
	rf_cv.fit(X, y)
	results["rf"] = rf_cv.best_estimator_

	safe_print("  Tuning XGBoost...")
	xgb = XGBClassifier(
		objective="binary:logistic",
		eval_metric="logloss",
		random_state=42,
		n_jobs=-1,
	)
	xgb_grid = {"n_estimators": [200, 300], "learning_rate": [0.03, 0.05, 0.1]}
	xgb_cv = GridSearchCV(xgb, xgb_grid, cv=5, scoring="roc_auc", n_jobs=-1, verbose=0)
	xgb_cv.fit(X, y)
	results["xgb"] = xgb_cv.best_estimator_

	safe_print("  Tuning SVM...")
	svm = SVC(kernel="rbf", probability=True, random_state=42)
	svm_grid = {"C": [0.5, 1.0, 2.0, 4.0], "gamma": ["scale", 0.01, 0.1, 1.0]}
	svm_cv = GridSearchCV(svm, svm_grid, cv=5, scoring="roc_auc", n_jobs=-1, verbose=0)
	svm_cv.fit(X, y)
	results["svm"] = svm_cv.best_estimator_

	safe_print("  Tuning LightGBM...")
	lgbm = LGBMClassifier(
		random_state=42,
		objective="binary",
		boosting_type="gbdt",
		min_child_samples=5,
		min_split_gain=0.0,
		n_jobs=-1,
		verbosity=-1,
	)
	lgbm_grid = {"num_leaves": [15, 31, 50], "max_depth": [4, 5, 6]}
	lgbm_cv = GridSearchCV(lgbm, lgbm_grid, cv=5, scoring="roc_auc", n_jobs=-1, verbose=0)
	lgbm_cv.fit(X, y)
	results["lgbm"] = lgbm_cv.best_estimator_

	return results


def evaluate_model(y_true: np.ndarray, y_pred: np.ndarray, y_proba: np.ndarray) -> Dict[str, float]:
	return {
		"accuracy": accuracy_score(y_true, y_pred),
		"precision": precision_score(y_true, y_pred, zero_division=0),
		"recall": recall_score(y_true, y_pred, zero_division=0),
		"f1_score": f1_score(y_true, y_pred, zero_division=0),
		"roc_auc": roc_auc_score(y_true, y_proba),
		"brier_score": brier_score_loss(y_true, y_proba),
	}


def plot_calibration_curve(y_true: np.ndarray, y_proba: np.ndarray, save_path: Path) -> None:
	fraction_of_positives, mean_predicted_value = calibration_curve(
		y_true, y_proba, n_bins=10, strategy="uniform"
	)

	plt.figure(figsize=(8, 6))
	plt.plot(mean_predicted_value, fraction_of_positives, "s-", label="Model")
	plt.plot([0, 1], [0, 1], "k--", label="Perfectly calibrated")
	plt.xlabel("Mean Predicted Probability")
	plt.ylabel("Fraction of Positives")
	plt.title("Calibration Curve")
	plt.legend()
	plt.grid(True, alpha=0.3)
	save_path.parent.mkdir(parents=True, exist_ok=True)
	plt.savefig(save_path, dpi=300, bbox_inches="tight")
	plt.close()
	safe_print(f"  Calibration curve saved to: {save_path}")


def build_argument_parser() -> argparse.ArgumentParser:
	parser = argparse.ArgumentParser(
		description="Train the calibrated stacked ensemble ASD model (manual workflow)."
	)
	parser.add_argument(
		"--training-data",
		type=str,
		default=None,
		help="Path to final_training_data.csv (defaults to autism_prediction_model/data/final_training_data.csv).",
	)
	parser.add_argument(
		"--model-path",
		type=str,
		default=str(MODEL_PATH),
		help="Where to save the trained model pipeline.",
	)
	parser.add_argument(
		"--figure-path",
		type=str,
		default=str(CALIBRATION_FIG),
		help="Where to save the calibration curve figure.",
	)
	return parser


def main() -> None:
	parser = build_argument_parser()
	args = parser.parse_args()

	training_path = resolve_training_data_path(Path(args.training_data) if args.training_data else None)
	model_output = Path(args.model_path)
	figure_output = Path(args.figure_path)

	safe_print("=" * 60)
	safe_print("ASD Eye-Tracking Calibrated Stacked Ensemble Training (Manual)")
	safe_print("=" * 60)

	safe_print(f"\n[INFO] Loading training data from: {training_path}")
	X, y = load_dataset(training_path)
	safe_print(f"   Dataset shape: {X.shape}")
	safe_print(f"   Class distribution: {y.value_counts().to_dict()}")

	safe_print("\n[STEP] Stratified train-test split (80/20)")
	X_train, X_test, y_train, y_test = train_test_split(
		X, y, test_size=0.20, random_state=42, stratify=y
	)
	safe_print(f"   Train set: {X_train.shape[0]} samples")
	safe_print(f"   Test set:  {X_test.shape[0]} samples")

	safe_print("\n[STEP] Scaling features with StandardScaler")
	scaler = StandardScaler()
	X_train_scaled = scaler.fit_transform(X_train).astype(np.float32)
	X_test_scaled = scaler.transform(X_test).astype(np.float32)

	safe_print("\n[STEP] Tuning base learners (this may take a while)")
	base_models = tune_base_models(X_train_scaled, y_train)

	safe_print("\n[STEP] Building stacking ensemble")
	stacking_ensemble = StackingClassifier(
		estimators=[
			("rf", base_models["rf"]),
			("xgb", base_models["xgb"]),
			("svm", base_models["svm"]),
			("lgbm", base_models["lgbm"]),
		],
		final_estimator=LogisticRegression(random_state=42, max_iter=1000),
		cv=5,
		stack_method="predict_proba",
		n_jobs=-1,
	)

	safe_print("\n[STEP] Applying sigmoid calibration")
	calibrated_model = CalibratedClassifierCV(
		stacking_ensemble,
		method="sigmoid",
		cv=5,
		ensemble=True,
	)

	safe_print("\n[STEP] Training calibrated ensemble on training split")
	calibrated_model.fit(X_train_scaled, y_train)

	safe_print("\n[STEP] Evaluating on held-out test split")
	y_pred = calibrated_model.predict(X_test_scaled)
	y_proba = calibrated_model.predict_proba(X_test_scaled)[:, 1]
	metrics = evaluate_model(y_test, y_pred, y_proba)
	cm = confusion_matrix(y_test, y_pred)
	report = classification_report(y_test, y_pred)

	safe_print("\n" + "=" * 60)
	safe_print("MODEL EVALUATION RESULTS")
	safe_print("=" * 60)
	safe_print(f"\nAccuracy : {metrics['accuracy']:.4f}")
	safe_print(f"Precision: {metrics['precision']:.4f}")
	safe_print(f"Recall   : {metrics['recall']:.4f}")
	safe_print(f"F1 Score : {metrics['f1_score']:.4f}")
	safe_print(f"ROC-AUC  : {metrics['roc_auc']:.4f}")
	safe_print(f"Brier    : {metrics['brier_score']:.4f}")
	safe_print("\nClassification report:\n" + report)
	safe_print("Confusion matrix:\n" + str(cm))

	plot_calibration_curve(y_test, y_proba, figure_output)

	safe_print("\n[STEP] Refitting calibrated ensemble on the full dataset")
	X_full_scaled = scaler.fit_transform(X).astype(np.float32)
	calibrated_model.fit(X_full_scaled, y)

	safe_print("\n[STEP] Creating deployment pipeline")
	full_pipeline = Pipeline([("scaler", scaler), ("model", calibrated_model)])

	model_output.parent.mkdir(parents=True, exist_ok=True)
	joblib.dump(full_pipeline, model_output)
	safe_print(f"\n[SUCCESS] Trained model saved to: {model_output}")
	safe_print(f"[INFO] Calibration curve saved to: {figure_output}")
	safe_print("=" * 60)
	safe_print("Training complete.")
	safe_print("=" * 60)


if __name__ == "__main__":
	main()
