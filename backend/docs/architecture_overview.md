ASD Eye Tracking Pipeline – Architecture & Startup Flow
=======================================================

System Context
--------------
- **Operator** runs `run_full_eye_tracker.py` on a Windows workstation with a USB camera.
- **Participant** sits facing the stimulus display while the camera records facial landmarks.
- **Model Pipeline** consumes derived metrics to assign ASD risk categories and generate reports.

High-Level Components
---------------------
1. **Stimulus Player**
   - OpenCV-managed windows for dynamic ball animation or pre-recorded social video.
   - Synchronises stimulus position updates with session timestamps.
2. **EyeTracker Core**
   - Mediapipe Face Mesh landmark extraction.
   - Gaze smoothing (EMA), mirrored camera handling, HUD overlays, blink detection.
3. **Metrics Accumulator**
   - Tracks stimulus/gaze trajectories, fixations, saccades, pursuit gain, latency, blink rate.
   - Stores per-session summaries in memory until completion.
4. **Session Orchestrator**
   - Sequentially executes ball and video sessions, logs summaries, writes `combined_training_data.csv`.
   - Invokes converter and optional prediction scripts.
5. **Feature Converter**
   - Aggregates ball/video metrics, computes seven ML features, inserts participant ID, yields `model_input.csv`.
6. **Prediction Engine**
   - Loads calibrated ensemble pipeline (`final_asd_model.pkl`), requests participant demographics, generates risk outputs.
7. **Reporting Layer**
   - Writes timestamped CSV and JSON files, prints formatted console results for clinicians.

Startup & Execution Sequence
----------------------------
1. Operator activates Python virtual environment and launches `run_full_eye_tracker.py`.
2. Script purges stale CSV outputs, detects camera index (1, 2, then 0), prepares stimulus assets.
3. Ball session starts:
   - Live Feed window shows mirrored camera with gaze marker and HUD.
   - Stimulus window animates the ball with boundary reflections.
   - Metrics accumulator records gaze alignment, velocities, and blink events.
4. Session ends after configured duration (default 45s) or operator abort:
   - Summary logged to console: fixations, saccades, blink rate, percent on target, pursuit gain, latency.
5. Video session repeats steps 3–4 with social stimulus (fallback to ball mode on failure).
6. Combined metrics written to `final_testing_csv_file_conversion/combined_training_data.csv`.
7. Converter script executed:
   - Calculates fixation/saccade totals, average fixation duration, gaze variability, smoothed pursuit gain, blink rate.
   - Generates `model_input.csv` and pushes copy to `autism_prediction_model/data/`.
8. (Optional) Prediction script runs automatically after 10-second buffer:
   - Operator inputs participant demographics.
   - Ensemble outputs class label, probability, and risk level.
   - Results saved under `screening_outputs/`.

Technology Stack
----------------
- **Capture & Stimuli**: OpenCV, Mediapipe (Face Mesh), NumPy.
- **Metrics Processing**: Custom smoothing (`GazeSmoother`), `SessionMetricsAccumulator`.
- **Storage & Conversion**: CSV via Pandas, UUID-based participant IDs.
- **Machine Learning**: Scikit-learn pipeline with calibrated stacked ensemble (RandomForest, XGBoost, SVM, LightGBM).
- **Automation**: Python subprocess orchestration, file copy utilities, time-based waits for data consistency.

Operational Considerations
--------------------------
- Ensure all stimulus windows remain visible; closing them aborts the session loop.
- Maintain consistent lighting for accurate landmark detection; low valid samples trigger warnings.
- Keep `final_asd_model.pkl` in sync with converter outputs; joblib deserialization requires the original dependency versions.
- Configure environment path constants (`BASE_PATH`) if directory layout changes.

