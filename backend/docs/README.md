# ASD Eye Tracking Pipeline

## Overview
The ASD Eye Tracking system captures two controlled gaze sessions (dynamic ball and social video) to derive metrics relevant to autism-spectrum assessment. Each run produces a combined session CSV and a model-ready feature CSV that feed into downstream prediction workflows.

```
Camera + Stimulus  -->  EyeTracker (live processing)  -->  combined_training_data.csv
                              |                              |
                              +-- HUD + session summaries    v
                                    convert_combined_to_model_input.py
                                                      |
                                                      v
                                        model_input.csv (7 ML features)
```

---

## Project Layout
```
D:/SRI GANESH/
├── run_full_eye_tracker.py               # orchestrates ball + video sessions
├── asd_eye_tracker_system/
│   ├── eye_tracker.py                    # live capture, HUD, mirrored tracking
│   ├── features.py                       # session metrics accumulator
│   └── utils/filters.py                  # gaze smoothing
├── final_testing_csv_file_conversion/
│   ├── combined_training_data.csv        # ball_*/video_* metrics (generated)
│   ├── model_input.csv                   # 7-feature CSV (generated)
│   └── convert_combined_to_model_input.py# converter script
└── autism_prediction_model/
    ├── data/
    └── predict.py                        # downstream inference (optional)
```

---

## Requirements
Create/activate the provided virtual environment and install pinned dependencies.
```powershell
python -m venv fresh_env
& "d:/SRI GANESH/fresh_env/Scripts/Activate.ps1"
pip install -r d:/SRI GANESH/requirements.txt
```
Key libraries: `mediapipe`, `opencv-python`, `numpy`, `pandas`, `scikit-learn`.

---

## How the Tracker Works
1. **Session order:** Ball stimulus runs first (45 s) followed by the social video stimulus (45 s).
2. **Dual window UI:**  
   - “Stimulus” window shows the moving ball or high FPS video.  
   - “Live Feed” window displays the mirrored camera feed, face mesh overlay, gaze marker, FPS, and EAR.
3. **Mirrored camera:** Horizontal mirroring ensures left/right gaze alignment with the screen.
4. **Live HUD:** Every second the console prints percent-on-target, smooth pursuit gain, average latency, gaze distance, and blink rate.
5. **Metrics collected:**  
   - Fixations: streaks of gaze samples within the configured tolerance radius (0.15).  
   - Saccades: gaze velocity exceeding the configurable threshold.  
   - Blink rate: adaptive EAR threshold (`median * 0.78`).  
   - Pursuit gain: ratio of gaze velocity to stimulus velocity for the ball session.  
   - Latency: distance divided by stimulus velocity.  
   - Valid sample count: number of frames with reliable gaze estimates.

---

## Architecture Details
```
+-----------------------------+        +-----------------------------+
|  Stimulus Player (ball/video)| ---->  |  EyeTracker                 |
|  - OpenCV window             |        |  - Mediapipe FaceMesh       |
|  - Ball position updates     |        |  - Gaze smoothing (EMA)     |
+-----------------------------+        |  - Mirroring + HUD          |
                                       |  - Metrics accumulator      |
                                       +--------------+--------------+
                                                      |
                                                      v
                                 combined_training_data.csv (ball_/video_ metrics)
                                                      |
                                                      v
                          convert_combined_to_model_input.py (non-zero mean mapping)
                                                      |
                                                      v
                                     model_input.csv (7 ML features)
```

---

## Running the Project
Follow these steps end-to-end:

### 1. Environment Setup (Windows PowerShell)
```powershell
python -m venv fresh_env
& "d:/SRI GANESH/fresh_env/Scripts/Activate.ps1"
pip install -r d:/SRI GANESH/requirements.txt
```

### 2. Collect Eye-Tracking Sessions
```powershell
& "d:/SRI GANESH/fresh_env/Scripts/python.exe" "d:/SRI GANESH/run_full_eye_tracker.py"
```
- The script automatically removes old CSV outputs.
- Ball stimulus runs first, then the video stimulus (45 s each).
- Watch the dual OpenCV windows; use `q` only if you must abort.
- The console prints live HUD metrics every second and a summary at the end of each session.

Example summary:
```
[Tracker] ✅ Session complete.
   Session Type..........: Ball
   Valid Samples.........: 1248
   Total Fixations.......: 38
   Total Saccades........: 74
   Blink Rate............: 9.52 /min
   Smooth Pursuit Gain...: 0.86
   Percent On Target.....: 61.3 %
```

### 3. Feature Conversion (automatic)
At the end of `run_full_eye_tracker.py`, the converter script produces:
- `final_testing_csv_file_conversion/combined_training_data.csv`
- `final_testing_csv_file_conversion/model_input.csv`
- A unique `participant_id` is generated automatically if the upstream CSV does not contain one.
- The pipeline then pauses for 10 seconds, copies `model_input.csv` to
  `autism_prediction_model/data/model_input.csv`, pauses another 10 seconds, and
  launches the prediction script (requires `final_asd_model.pkl` to exist).

### 4. Optional: Build/Update the Prediction Model
Requires labeled data (`final_training_data.csv` with `ASD_label`).
```powershell
& "d:/SRI GANESH/fresh_env/Scripts/python.exe" `
  "d:/SRI GANESH/autism_prediction_model/model_tuning.py" `
  --training-data "d:/SRI GANESH/autism_prediction_model/data/final_training_data.csv" `
  --model-path "d:/SRI GANESH/autism_prediction_model/final_asd_model.pkl" `
  --figure-path "d:/SRI GANESH/autism_prediction_model/calibration_curve.png"
```
- Tunes RandomForest, XGBoost, SVM, LightGBM base learners.
- Stacks them with logistic regression.
- Applies sigmoid calibration.
- Saves the pipeline (`final_asd_model.pkl`) and calibration curve.

### 5. Predict ASD Risk (requires `model_input.csv`)
```powershell
& "d:/SRI GANESH/fresh_env/Scripts/python.exe" `
  "d:/SRI GANESH/autism_prediction_model/predict.py" `
  --input "d:/SRI GANESH/final_testing_csv_file_conversion/model_input.csv" `
  --model "d:/SRI GANESH/autism_prediction_model/final_asd_model.pkl" `
  --output-dir "d:/SRI GANESH/screening_outputs"
```
- Prompts for name, age, gender.
- Prints a vertical label/value summary:
  ```
  ================================================================================
  ASD PREDICTION RESULTS
  ================================================================================

  Name               : Rahul Menon
  Age                : 22
  Gender             : M
  Participant ID     : participant_1
  Label              : Non-ASD
  Probability        : 0.0848
  Risk Level         : Low Risk (Non-ASD)
  ================================================================================
  ```
- Writes CSV + JSON results under `screening_outputs/`.
> **Note:** Step 5 runs automatically after feature conversion as long as `final_asd_model.pkl` is present. The manual command above is available when you need to re-run predictions explicitly.

---

## Output Files
- `combined_training_data.csv` contains a single row with columns:
  - `ball_session_duration`, `ball_total_fixations`, `ball_total_saccades`, `ball_blink_rate`, `ball_avg_percent_on_target`, `ball_avg_smooth_pursuit_gain`, `ball_avg_latency_ms`, `ball_avg_gaze_distance`
  - `video_session_duration`, `video_total_fixations`, `video_total_saccades`, `video_blink_rate`, `video_avg_percent_on_target`, `video_avg_smooth_pursuit_gain`, `video_avg_latency_ms`, `video_avg_gaze_distance`
- `model_input.csv` contains the seven ML features:
  | Column                  | Description                                                     |
  |-------------------------|-----------------------------------------------------------------|
  | `fixation_count`        | Ball + video fixation total                                     |
  | `avg_fixation_duration` | Total duration / fixations (ms)                                 |
  | `saccade_count`         | Ball + video saccade total                                      |
  | `avg_saccade_amplitude` | Non-zero mean of gaze distances                                 |
  | `blink_rate`            | Non-zero mean of ball/video blink rates                         |
  | `smooth_pursuit_gain`   | Non-zero mean of ball/video pursuit gains                       |
  | `gaze_variability`      | 100 − mean(percent-on-target) when available                    |

---

## Analysis & Post-processing
1. Inspect `combined_training_data.csv` for realistic non-zero metrics; low valid samples imply tracking issues.  
2. Confirm `model_input.csv` holds populated feature values suitable for `autism_prediction_model`.  
3. (Optional) run downstream inference:
   ```powershell
   & "d:/SRI GANESH/fresh_env/Scripts/python.exe" `
     "d:/SRI GANESH/autism_prediction_model/predict.py" `
     --input "d:/SRI GANESH/final_testing_csv_file_conversion/model_input.csv" `
     --model "d:/SRI GANESH/autism_prediction_model/final_asd_model.pkl" `
     --output-dir "d:/SRI GANESH/screening_outputs"
   ```

---

## Troubleshooting
| Issue                              | Resolution                                                       |
|------------------------------------|------------------------------------------------------------------|
| Low or zero valid samples          | Adjust lighting, ensure subject faces camera, clean lens         |
| Mediapipe errors / missing DLLs    | Reinstall Mediapipe & OpenCV in the virtual environment          |
| Incorrect gaze orientation         | Confirm `mirror_camera` remains enabled in `eye_tracker.py`      |
| Blink rate stuck at 0              | Ensure eyelids are visible; adaptive threshold needs EAR variety |
| Converter prints zeros / missing participant ID | Inspect `combined_training_data.csv`; participant IDs are auto-generated if absent |
| Warning noise in console           | Runtime warnings are suppressed intentionally for clarity         |

---

## Extending the System
- Add a calibration routine for multi-monitor setups.  
- Support alternative stimuli (e.g., sound-triggered).  
- Integrate quality-scoring to skip unreliable sessions.  
- Automate uploads to remote storage for longitudinal tracking.

---

## Support Contact
For issues or feature requests, document the console logs, generated CSVs, and camera setup before reaching out. This helps diagnose tracking accuracy, lighting, or hardware alignment problems quickly.

