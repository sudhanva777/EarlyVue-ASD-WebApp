"""
Manual ASD Eye-Tracking Prediction Script (Calibrated Ensemble)
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple

import joblib
import numpy as np
import pandas as pd

# ===== Suppress All Non-Critical Warnings for Clean Logs =====
import warnings

warnings.filterwarnings("ignore", category=UserWarning)
warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", message=".*X does not have valid feature names.*")
warnings.filterwarnings("ignore", message=".*SymbolDatabase.GetPrototype.*")
warnings.filterwarnings("ignore", message=".*XNNPACK delegate.*")
# ==============================================================

BASE_PATH = Path("D:/SRI GANESH")
AUTISM_DIR = BASE_PATH / "autism_prediction_model"
DATA_DIR = AUTISM_DIR / "data"
DEFAULT_MODEL_PATH = AUTISM_DIR / "final_asd_model.pkl"
DEFAULT_INPUT_PATH = DATA_DIR / "model_input.csv"
OUTPUT_DIR = BASE_PATH / "screening_outputs"

RISK_THRESHOLDS = {"low": 0.35, "borderline": 0.65}


def safe_print(message: str) -> None:
	try:
		print(message)
	except UnicodeEncodeError:
		print(message.encode("ascii", "replace").decode("ascii"))


def classify_risk(prob: float) -> str:
	if prob < RISK_THRESHOLDS["low"]:
		return "Low Risk (Non-ASD)"
	if prob < RISK_THRESHOLDS["borderline"]:
		return "Borderline / Needs Clinical Evaluation"
	return "High ASD Likelihood"


def load_input_data(input_csv: Path) -> Tuple[pd.DataFrame, pd.DataFrame]:
	if not input_csv.exists():
		raise FileNotFoundError(
			f"[ERROR] model_input.csv not found at {input_csv}. "
			"Run convert_combined_to_model_input.py first."
		)

	df = pd.read_csv(input_csv)
	required_cols = [
		"participant_id",
		"fixation_count",
		"avg_fixation_duration",
		"saccade_count",
		"avg_saccade_amplitude",
		"blink_rate",
		"smooth_pursuit_gain",
		"gaze_variability",
	]
	missing = [c for c in required_cols if c not in df.columns]
	if missing:
		raise ValueError(f"[ERROR] model_input.csv missing columns: {missing}")

	X = df.drop(columns=["participant_id"]).copy()
	for col in X.columns:
		X[col] = pd.to_numeric(X[col], errors="coerce")
	X = X.fillna(0.0)
	return df, X


def extract_individual_model_probs(X: pd.DataFrame, pipeline) -> Dict[str, float]:
	"""
	Extract actual probabilities from each base model in the ensemble.
	Returns a dictionary with model names and their probabilities.
	"""
	model_probs = {}
	
	try:
		# Get the scaler and calibrated model from pipeline
		scaler = pipeline.named_steps['scaler']
		calibrated_model = pipeline.named_steps['model']
		
		# Scale the input
		X_scaled = scaler.transform(X.values)
		
		# Get the base estimator (StackingClassifier) from CalibratedClassifierCV
		# CalibratedClassifierCV wraps the ensemble, we need the base_estimator
		# Try both base_estimator (unfitted) and base_estimator_ (fitted)
		base_ensemble = getattr(calibrated_model, 'base_estimator_', None) or getattr(calibrated_model, 'base_estimator', None)
		if base_ensemble is None:
			raise ValueError("Could not access base estimator from calibrated model")
		
		# Extract probabilities from each base model in the StackingClassifier
		estimator_names = {
			'rf': 'RandomForest',
			'xgb': 'XGBoost',
			'svm': 'SVM',
			'lgbm': 'LightGBM'
		}
		
		for name, estimator in base_ensemble.estimators:
			try:
				if hasattr(estimator, 'predict_proba'):
					prob = estimator.predict_proba(X_scaled)[0, 1]  # Get probability of class 1 (ASD)
					model_name = estimator_names.get(name, name.upper())
					model_probs[model_name] = float(prob)
			except Exception as e:
				print(f"[WARNING] Could not extract probability from {name}: {e}")
				# Fallback to a default value if extraction fails
				model_probs[estimator_names.get(name, name.upper())] = 0.0
		
		# Get the final ensemble probability (calibrated)
		ensemble_prob = pipeline.predict_proba(X.values)[:, 1][0]
		model_probs['Ensembled'] = float(ensemble_prob)
		
	except Exception as e:
		print(f"[WARNING] Error extracting individual model probabilities: {e}")
		# Fallback: return empty dict, will be handled by caller
		pass
	
	return model_probs


def extract_feature_importance(pipeline) -> Dict[str, float]:
	"""
	Extract feature importance scores from tree-based models.
	Returns a dictionary with feature names and their importance scores.
	"""
	feature_names = [
		"fixation_count",
		"avg_fixation_duration",
		"saccade_count",
		"avg_saccade_amplitude",
		"blink_rate",
		"smooth_pursuit_gain",
		"gaze_variability"
	]
	
	importance_scores = {name: 0.0 for name in feature_names}
	
	try:
		calibrated_model = pipeline.named_steps['model']
		# Try both base_estimator (unfitted) and base_estimator_ (fitted)
		base_ensemble = getattr(calibrated_model, 'base_estimator_', None) or getattr(calibrated_model, 'base_estimator', None)
		if base_ensemble is None:
			raise ValueError("Could not access base estimator from calibrated model")
		
		# Extract feature importance from tree-based models
		model_importances = []
		
		for name, estimator in base_ensemble.estimators:
			try:
				if hasattr(estimator, 'feature_importances_'):
					# Tree-based models (RandomForest, XGBoost, LightGBM)
					importances = estimator.feature_importances_
					model_importances.append(importances)
				elif hasattr(estimator, 'coef_'):
					# Linear models - use absolute coefficients as importance
					coef = np.abs(estimator.coef_[0])
					model_importances.append(coef)
			except Exception:
				# Skip models without feature importance (e.g., SVM)
				pass
		
		# Average importance across all models that support it
		if model_importances:
			avg_importance = np.mean(model_importances, axis=0)
			# Normalize to sum to 1
			avg_importance = avg_importance / np.sum(avg_importance) if np.sum(avg_importance) > 0 else avg_importance
			
			for i, feature_name in enumerate(feature_names):
				if i < len(avg_importance):
					importance_scores[feature_name] = float(avg_importance[i])
		
	except Exception as e:
		print(f"[WARNING] Error extracting feature importance: {e}")
	
	return importance_scores


def run_prediction(X: pd.DataFrame, pipeline) -> Tuple[np.ndarray, np.ndarray, Dict[str, float], Dict[str, float]]:
	"""
	Run prediction and extract individual model probabilities and feature importance.
	Returns: (predictions, probabilities, individual_model_probs, feature_importance)
	"""
	probs = pipeline.predict_proba(X.values)[:, 1]
	preds = pipeline.predict(X.values)
	individual_probs = extract_individual_model_probs(X, pipeline)
	feature_importance = extract_feature_importance(pipeline)
	return preds, probs, individual_probs, feature_importance


def save_results(results: List[Dict[str, Any]], output_dir: Path) -> Tuple[Path, Path]:
	output_dir.mkdir(parents=True, exist_ok=True)
	timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
	csv_path = output_dir / f"prediction_results_{timestamp}.csv"
	json_path = output_dir / f"prediction_output_{timestamp}.json"

	pd.DataFrame(results).to_csv(csv_path, index=False)
	json_output = {
		"timestamp": datetime.now().isoformat(),
		"model_path": str(DEFAULT_MODEL_PATH),
		"risk_thresholds": RISK_THRESHOLDS,
		"total_predictions": len(results),
		"results": results,
	}
	with open(json_path, "w", encoding="utf-8") as f:
		json.dump(json_output, f, indent=4)
	return csv_path, json_path


def print_results_table(results: List[Dict[str, Any]]) -> None:
	safe_print("\n" + "=" * 80)
	safe_print("ASD PREDICTION RESULTS")
	safe_print("=" * 80)

	for result in results:
		name = str(result.get("name", ""))
		age = str(result.get("age", ""))
		gender = str(result.get("gender", ""))
		pid = str(result["participant_id"])
		label = result["label"]
		prob = result["asd_probability"]
		risk = result["risk_level"]
		safe_print(f"\nName               : {name}")
		safe_print(f"Age                : {age}")
		safe_print(f"Gender             : {gender}")
		safe_print(f"Participant ID     : {pid}")
		safe_print(f"Label              : {label}")
		safe_print(f"Probability        : {prob:.4f}")
		safe_print(f"Risk Level         : {risk}")

	safe_print("=" * 80)


def build_argument_parser() -> argparse.ArgumentParser:
	parser = argparse.ArgumentParser(
		description="Predict ASD likelihood using the calibrated stacked ensemble (manual workflow)."
	)
	parser.add_argument(
		"--input",
		type=str,
		default=str(DEFAULT_INPUT_PATH),
		help="Path to model_input.csv (from convert_combined_to_model_input.py).",
	)
	parser.add_argument(
		"--model",
		type=str,
		default=str(DEFAULT_MODEL_PATH),
		help="Path to final_asd_model.pkl (from model_tuning.py).",
	)
	parser.add_argument(
		"--output-dir",
		type=str,
		default=str(OUTPUT_DIR),
		help="Directory to save prediction outputs (CSV/JSON).",
	)
	return parser


def main() -> None:
	parser = build_argument_parser()
	args = parser.parse_args()

	input_path = Path(args.input)
	model_path = Path(args.model)
	output_dir = Path(args.output_dir)

	safe_print("=" * 80)
	safe_print("ASD PREDICTION - CALIBRATED STACKED ENSEMBLE")
	safe_print("=" * 80)

	safe_print("\n[INPUT] Please provide participant details.")
	name = input("   Full name : ").strip()
	while not name:
		name = input("   Full name (required): ").strip()

	age_input = input("   Age        : ").strip()
	while True:
		if not age_input:
			age = ""
			break
		try:
			age_value = int(age_input)
			if age_value < 0:
				raise ValueError
			age = age_value
			break
		except ValueError:
			age_input = input("   Age (enter a positive integer or leave blank): ").strip()

	gender_input = input("   Gender (M/F): ").strip().upper()
	while gender_input not in {"M", "F"}:
		gender_input = input("   Gender must be 'M' or 'F': ").strip().upper()
	gender = gender_input

	if not model_path.exists():
		raise FileNotFoundError(
			f"[ERROR] final_asd_model.pkl not found at {model_path}. "
			"Run model_tuning.py to train the ensemble first."
		)

	safe_print(f"[INFO] Loading model pipeline from: {model_path}")
	pipeline = joblib.load(model_path)

	safe_print(f"[INFO] Loading model input data from: {input_path}")
	df, X = load_input_data(input_path)
	safe_print(f"[INFO] Participants loaded: {len(df)}")

	safe_print("\n[STEP] Running predictions...")
	preds, probs, individual_probs, feature_importance = run_prediction(X, pipeline)
	safe_print(f"[SUCCESS] Predictions completed for {len(preds)} participants.")

	results: List[Dict[str, Any]] = []
	for i, (pid, pred, prob) in enumerate(zip(df["participant_id"], preds, probs)):
		label = "ASD" if pred == 1 else "Non-ASD"
		risk = classify_risk(float(prob))
		results.append(
			{
				"name": name,
				"age": age,
				"gender": gender,
				"participant_id": str(pid),
				"label": label,
				"asd_probability": float(prob),
				"risk_level": risk,
				"model_probs": individual_probs,  # Actual individual model probabilities
				"feature_importance": feature_importance,  # Feature importance scores
			}
		)

	print_results_table(results)

	csv_path, json_path = save_results(results, output_dir)
	safe_print(f"\n[INFO] Output files saved to:")
	safe_print(f"   CSV : {csv_path}")
	safe_print(f"   JSON: {json_path}")

	safe_print("\n" + "=" * 80)
	safe_print("CLINICAL INTERPRETATION")
	safe_print("=" * 80)

	asd_count = sum(1 for r in results if r["label"] == "ASD")
	borderline_count = sum(
		1
		for r in results
		if RISK_THRESHOLDS["low"] <= r["asd_probability"] < RISK_THRESHOLDS["borderline"]
	)

	if asd_count > 0:
		safe_print("\n[ADVISORY] Indicators of ASD detected. Clinical evaluation recommended.")
	elif borderline_count > 0:
		safe_print("\n[ADVISORY] Borderline probabilities detected. Consider clinical evaluation.")
	else:
		safe_print("\n[ADVISORY] No ASD indicators detected. Results within normal range.")

	safe_print("\nNote: This is a screening tool. Final diagnosis requires clinical evaluation.")
	safe_print("=" * 80 + "\n")


if __name__ == "__main__":
	main()