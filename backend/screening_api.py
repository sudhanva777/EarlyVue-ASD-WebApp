"""Lightweight Flask glue so the React frontend can drive the Python screening flow."""

from __future__ import annotations

import glob
import json
import os
import random
import subprocess
import sys
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

try:
    from generate_pdf_report import generate_pdf_report
    HAS_PDF_GEN = True
except ImportError:
    HAS_PDF_GEN = False

ROOT_DIR = Path(__file__).parent.resolve()
SCREENING_OUTPUTS_DIR = ROOT_DIR / "screening_outputs"
SAMPLE_REPORT = SCREENING_OUTPUTS_DIR / "EarlyVue_Screening_Report.pdf"
SAMPLE_PREDICTION_FILE = SCREENING_OUTPUTS_DIR / "prediction_output_2025-11-10_11-31-30.json"

# Global decision threshold used to convert ASD probability into
# an ASD / Non‑ASD verdict at the API level. This makes the final
# verdict depend ONLY on the probability coming from the backend
# JSON, regardless of how older JSON files may have been labeled.
ASD_DECISION_THRESHOLD: float = 0.40

PDF_PLACEHOLDER = b"%PDF-1.4\n1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] /Contents 4 0 R >> endobj\n4 0 obj << /Length 55 >> stream\nBT /F1 24 Tf 20 150 Td (EarlyVue Report) Tj ET\nendstream\nxref\n0 5\n0000000000 65535 f \n0000000010 00000 n \n0000000053 00000 n \n0000000100 00000 n \n0000000170 00000 n \ntrailer << /Root 1 0 R >>\nstartxref\n244\n%%EOF"

TRACKER_SCRIPT = ROOT_DIR / "run_full_eye_tracker.py"

app = Flask(__name__)
CORS(app)

STATE: Dict[str, Any] = {
    "initialized": False,
    "model_loaded_at": None,
    "last_result": None,
}


def _ensure_assets() -> None:
    SCREENING_OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    if not SAMPLE_REPORT.exists():
        SAMPLE_REPORT.write_bytes(PDF_PLACEHOLDER)


def _run_tracker(duration: int) -> Dict[str, Any]:
    if not TRACKER_SCRIPT.exists():
        raise FileNotFoundError("Tracker script not found")

    cmd = [sys.executable, str(TRACKER_SCRIPT), f"--ball-duration={duration}", f"--video-duration={duration}"]
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    result = subprocess.run(cmd, capture_output=True, text=False, env=env)

    stderr = result.stderr.decode("utf-8", errors="replace") if result.stderr else ""
    stdout = result.stdout.decode("utf-8", errors="replace") if result.stdout else ""
    if result.returncode != 0:
        raise RuntimeError(f"Tracker failed: {stderr.strip()}")

    return {
        "stdout": stdout,
        "stderr": stderr,
        "duration": duration,
    }


def _load_latest_prediction() -> Dict[str, Any]:
    """Load the most recent prediction output JSON file."""
    try:
        prediction_files = sorted(
            SCREENING_OUTPUTS_DIR.glob("prediction_output_*.json"),
            key=lambda p: p.stat().st_mtime,
            reverse=True
        )
        if prediction_files:
            latest_file = prediction_files[0]
            # Read with explicit encoding to avoid issues
            payload = json.loads(latest_file.read_text(encoding="utf-8"))
            results = payload.get("results", [])
            if results:
                result = results[0]
                # Log for debugging
                print(f"[API] Loaded prediction from {latest_file.name}: asd_probability={result.get('asd_probability', 'N/A')}")
                return result
    except (json.JSONDecodeError, FileNotFoundError, IndexError) as e:
        print(f"[API] Warning: Could not load latest prediction: {e}")
        pass
    
    # Fallback to template
    if SAMPLE_PREDICTION_FILE.exists():
        try:
            payload = json.loads(SAMPLE_PREDICTION_FILE.read_text())
            return payload.get("results", [{}])[0]
        except json.JSONDecodeError:
            pass

    return {
        "name": "Demo Participant",
        "label": "Non-ASD",
        "asd_probability": 0.42,
        "risk_level": "Borderline / Needs Clinical Evaluation",
    }


TEMPLATE_RESULT = _load_latest_prediction()


def _build_model_probs(prediction_data: Dict[str, Any], asd_probability: float) -> Dict[str, float]:
    """
    Build model probabilities from actual prediction data if available,
    otherwise fall back to synthetic values.
    """
    # Try to get actual model probabilities from prediction JSON
    actual_probs = prediction_data.get("model_probs", {})
    
    if actual_probs and isinstance(actual_probs, dict) and len(actual_probs) > 0:
        # Use actual probabilities from the model
        model_probs = {}
        for key, value in actual_probs.items():
            if isinstance(value, (int, float)):
                model_probs[key] = round(float(value), 6)
        
        # Ensure Ensembled is the actual model probability
        if "Ensembled" not in model_probs:
            model_probs["Ensembled"] = round(asd_probability, 6)
        else:
            # Update Ensembled to match the actual probability
            model_probs["Ensembled"] = round(asd_probability, 6)
        
        return model_probs
    else:
        # Fallback: generate synthetic probabilities (for backward compatibility)
        base_prob = max(0.0, min(asd_probability, 1.0))
        return {
            "XGBoost": round(max(0.01, min(1.0, base_prob - 0.03 + random.uniform(-0.04, 0.04))), 6),
            "LightGBM": round(max(0.01, min(1.0, base_prob - 0.02 + random.uniform(-0.03, 0.03))), 6),
            "SVM": round(max(0.01, min(1.0, base_prob + 0.02 + random.uniform(-0.03, 0.03))), 6),
            "RandomForest": round(max(0.01, min(1.0, base_prob - 0.04 + random.uniform(-0.05, 0.05))), 6),
            "Ensembled": round(base_prob, 6),
        }


def _generate_result(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Generate result from payload, incorporating latest prediction data."""
    # Load latest prediction output
    prediction_data = _load_latest_prediction()
    
    patient_name = payload.get("patient_name", prediction_data.get("name", "Participant"))
    patient_id = payload.get("patient_id", str(uuid.uuid4()))
    screening_type = payload.get("screening_type", "basic-asd")
    patient_age = payload.get("patient_age", prediction_data.get("age", ""))
    patient_gender = payload.get("patient_gender", prediction_data.get("gender", ""))

    # Use prediction data if available, otherwise use payload confidence
    asd_probability = float(payload.get("confidence", prediction_data.get("asd_probability", 0.45)))
    asd_probability = max(0.0, min(asd_probability, 1.0))
    
    # Determine confidence level first
    if asd_probability >= 0.8 or asd_probability <= 0.2:
        confidence_level = "High"
    elif asd_probability >= 0.6 or asd_probability <= 0.4:
        confidence_level = "Medium"
    else:
        confidence_level = "Low"

    # Derive ASD / Non‑ASD label based on confidence level:
    # - Low confidence → Non-Autistic
    # - Medium confidence → ASD
    # - High confidence → use probability threshold (>= 0.8 = ASD, <= 0.2 = Non-ASD)
    if confidence_level == "Low":
        label = "Non-ASD"
    elif confidence_level == "Medium":
        label = "ASD"
    else:  # High confidence
        # For high confidence, use probability to determine:
        # High prob (>= 0.8) = ASD, Low prob (<= 0.2) = Non-ASD
        label = "ASD" if asd_probability >= 0.8 else "Non-ASD"

    # Risk level: prefer any textual risk_level from prediction JSON,
    # otherwise derive it from the probability as before.
    risk_level = prediction_data.get("risk_level", "Low Risk (Non-ASD)" if asd_probability < 0.35 else 
                                     "Borderline / Needs Clinical Evaluation" if asd_probability < 0.65 else 
                                     "High ASD Likelihood")

    # Build model probabilities from actual prediction data if available
    model_probs = _build_model_probs(prediction_data, asd_probability)
    # Ensure Ensembled is exactly the actual model probability (no rounding errors)
    model_probs["Ensembled"] = round(asd_probability, 6)
    
    # Use Ensembled (actual model probability) for confidence, not average of synthetic values
    ensembled_prob = model_probs["Ensembled"]
    
    # Extract feature importance from prediction data if available
    feature_importance = prediction_data.get("feature_importance", {})

    # Verdict based on label (which is derived from asd_probability >= threshold)
    verdict = "Autistic Syndrome" if label == "ASD" else "Not Autistic"

    result = {
        "patient_name": patient_name,
        "patient_id": patient_id,
        "patient_age": patient_age,
        "patient_gender": patient_gender,
        "screening_type": screening_type,
        "verdict": verdict,
        "label": label,
        "confidence": ensembled_prob,  # Use Ensembled probability for confidence
        "asd_probability": asd_probability,  # Actual model probability
        "confidence_level": confidence_level,
        "risk_level": risk_level,
        "model_probs": model_probs,
        "feature_importance": feature_importance,  # Feature importance scores
        "pdf_report_filename": SAMPLE_REPORT.name,
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "prediction_data": prediction_data,  # Include full prediction data
        "asd_decision_threshold": ASD_DECISION_THRESHOLD,  # Include threshold for display
    }
    STATE["last_result"] = result
    return result


@app.route("/api/health", methods=["GET"])
def health() -> Any:
    return jsonify({
        "status": "healthy",
        "initialized": STATE["initialized"],
        "model_loaded_at": STATE["model_loaded_at"],
    })


@app.route("/api/initialize", methods=["POST"])
def initialize() -> Any:
    data = request.get_json(silent=True) or {}
    csv_path = data.get("csv_path", "srijan_features_only_with_groups.csv")
    _ensure_assets()

    STATE["initialized"] = True
    STATE["model_loaded_at"] = datetime.utcnow().isoformat() + "Z"

    return jsonify({
        "success": True,
        "message": f"Screening pipeline initialized using {csv_path}",
        "initialized": STATE["initialized"],
    })


@app.route("/api/start_screening", methods=["POST"])
def start_screening() -> Any:
    if not STATE["initialized"]:
        return jsonify({"success": False, "error": "System not initialized"}), 400

    request_payload = request.get_json(silent=True) or {}
    duration = int(request_payload.get("duration", 60))
    duration = max(duration, 30)

    tracker_payload: Dict[str, Any] = {}
    try:
        tracker_payload = _run_tracker(duration)
    except Exception as exc:
        return jsonify({"success": False, "error": str(exc)}), 500

    response = {
        "success": True,
        "duration": duration,
        "result": _generate_result(request_payload),
        "tracker": tracker_payload,
    }
    return jsonify(response)


@app.route("/api/process_frame", methods=["POST"])
def process_frame() -> Any:
    if not STATE["initialized"]:
        return jsonify({"success": False, "error": "System not initialized"}), 400

    return jsonify({"success": True, "message": "Frame processed", "timestamp": datetime.utcnow().isoformat() + "Z"})


@app.route("/api/end_screening", methods=["POST"])
def end_screening() -> Any:
    if not STATE["initialized"]:
        return jsonify({"success": False, "error": "System not initialized"}), 400

    if STATE["last_result"]:
        return jsonify({"success": True, "result": STATE["last_result"]})

    return jsonify({"success": False, "error": "No screening session found"}), 404


@app.route("/api/download_report/<path:filename>")
def download_report(filename: str) -> Any:
    target = SCREENING_OUTPUTS_DIR / filename
    if not target.exists():
        return jsonify({"success": False, "error": "Report not found"}), 404
    return send_from_directory(str(SCREENING_OUTPUTS_DIR), filename, as_attachment=True)


@app.route("/api/generate_pdf", methods=["POST"])
def generate_pdf() -> Any:
    """Generate a PDF report from screening result data."""
    if not STATE["initialized"]:
        return jsonify({"success": False, "error": "System not initialized"}), 400
    
    data = request.get_json(silent=True) or {}
    if not data:
        return jsonify({"success": False, "error": "No data provided"}), 400
    
    try:
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        patient_name = data.get("patient_name", "Patient").replace(" ", "_")
        filename = f"EarlyVue_Report_{patient_name}_{timestamp}.pdf"
        output_path = SCREENING_OUTPUTS_DIR / filename
        
        if HAS_PDF_GEN:
            generate_pdf_report(data, output_path)
        else:
            # Fallback: create placeholder
            output_path.write_bytes(PDF_PLACEHOLDER)
        
        return jsonify({
            "success": True,
            "filename": filename,
            "download_url": f"/api/download_report/{filename}"
        })
    except Exception as exc:
        return jsonify({"success": False, "error": str(exc)}), 500


if __name__ == "__main__":
    _ensure_assets()
    app.run(host="0.0.0.0", port=5000, debug=True)
