ASD Eye Tracking Pipeline – Complete Working Guide
==================================================

Prerequisites
-------------
- Windows 10 workstation with webcam positioned centrally relative to participant.
- Python 3.11 virtual environment (`fresh_env`) created from project root.
- Dependencies installed via `pip install -r requirements.txt`.
- `High_FPS_Video_For_Eye_Detection.mp4` accessible under `asd_eye_tracker_system/` (fallback to ball stimulus if missing).
- Calibrated ensemble model `autism_prediction_model/final_asd_model.pkl` available for prediction stage.

Session Preparation
-------------------
1. Adjust room lighting to evenly illuminate participant’s face; avoid backlighting.
2. Seat participant roughly arm’s length from screen; align eyes with top third of the display.
3. Launch PowerShell, activate virtual environment:
   ```
   & "d:/SRI GANESH/fresh_env/Scripts/Activate.ps1"
   ```
4. Test camera feed if necessary with a simple OpenCV script (optional) to confirm connectivity.

Running the Pipeline
--------------------
1. Execute the orchestrator:
   ```
   & "d:/SRI GANESH/fresh_env/Scripts/python.exe" "d:/SRI GANESH/run_full_eye_tracker.py"
   ```
2. Observe console logs:
   - Existing CSV outputs removed (prevents stale data).
   - Camera index detection and stimulus loading messages.
3. Monitor OpenCV windows:
   - **Stimulus**: moving ball or social video; do not minimize/close.
   - **Live Feed**: mirrored camera with gaze marker, FPS, EAR overlay.
4. Encourage participant to follow the stimulus; ensure face remains in frame.
5. Console prints live HUD metrics every second:
   - Percent on target, smooth pursuit gain, average latency, blink rate, gaze distance.
6. Each session ends automatically after configured duration (default 45 seconds); abort with `q` only if necessary.

Post-Session Automation
-----------------------
1. Combined metrics saved to `final_testing_csv_file_conversion/combined_training_data.csv`.
2. Converter script launches automatically:
   - Computes fixation and saccade totals, average fixation duration, blink rate, pursuit gain, gaze variability.
   - Inserts `participant_id` (UUID-based) when absent.
   - Writes `model_input.csv` in the same directory.
3. Pipeline waits 10 seconds, copies `model_input.csv` to `autism_prediction_model/data/`.
4. If `final_asd_model.pkl` exists, prediction script runs:
   - Prompts operator for participant name, age, gender (M/F).
   - Loads model pipeline, executes predictions, evaluates risk thresholds.
   - Prints formatted summary and saves CSV/JSON under `screening_outputs/`.

Understanding the Outputs
-------------------------
- `combined_training_data.csv`: single-row table with separate metrics for ball and video sessions (durations, fixations, saccades, blink rates, pursuit gain, latency, gaze distance).
- `model_input.csv`: participant ID plus seven machine learning features required by the ensemble.
- `screening_outputs/prediction_results_<timestamp>.csv`: tabular report containing demographics, participant ID, predicted label, probability, and risk level.
- `screening_outputs/prediction_output_<timestamp>.json`: structured JSON mirror of CSV with metadata (timestamp, model path, risk thresholds).

Quality Assurance Tips
----------------------
- **Valid Samples**: Low counts indicate face tracking issues. Reposition participant, adjust lighting, or clean camera lens.
- **Blink Rate Zero**: Ensure eyelids visible; the adaptive threshold requires some variation in EAR values.
- **Latency & Pursuit Gain**: Outliers suggest participant not following stimulus; consider repeating session.
- **Dependency Errors**: Reinstall packages within `fresh_env`; ensure `final_asd_model.pkl` was produced with matching library versions.

Recovery & Troubleshooting
--------------------------
- If converter fails, fix the root cause (likely a malformed combined CSV) and rerun `convert_combined_to_model_input.py` manually.
- If prediction script aborts due to missing model, retrain using `autism_prediction_model/model_tuning.py` with labeled data.
- For repeated camera index failures, edit `run_full_eye_tracker.py` to set `--camera-index` explicitly.
- Preserve generated CSV/JSON files for clinical audit trails before re-running sessions.

Operational Checklist
---------------------
1. Environment activated, dependencies verified.
2. Camera framed and functioning, participant briefed.
3. Stimulus windows visible for entire session.
4. Live HUD metrics within expected range; no persistent tracking loss warnings.
5. `combined_training_data.csv` and `model_input.csv` populated with non-zero values.
6. Prediction outputs stored and reviewed; follow clinical escalation if risk is borderline or high.

