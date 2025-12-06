ASD Eye Tracking Pipeline – Project Summary
===========================================

Objectives
----------
- Capture standardized gaze behavior across dynamic and social stimuli to support early autism screening.
- Provide operators with real-time quality feedback while recording fixations, saccades, pursuit gain, latency, and blink characteristics.
- Transform raw session outputs into machine-learning features and deliver calibrated probabilistic risk assessments.

Scope
-----
- **Included**
  - Ball and video stimulus playback, mirrored camera UI, live HUD metrics.
  - Automated CSV generation: per-session summaries and aggregated ML features.
  - Calibrated stacked ensemble predictions with clinician-oriented outputs.
  - Command-line workflow optimized for Windows PowerShell environments.
- **Excluded (Future Work)**
  - Multi-session longitudinal dashboards.
  - Cloud synchronization or remote clinician portals.
  - Automated hardware calibration routines.

Key Deliverables
----------------
- `run_full_eye_tracker.py`: master orchestrator for capture, conversion, and optional prediction.
- `asd_eye_tracker_system/eye_tracker.py`: live tracking loop with Mediapipe integration and HUD overlays.
- `asd_eye_tracker_system/features.py`: session metric aggregation and smoothing utilities.
- `final_testing_csv_file_conversion/convert_combined_to_model_input.py`: feature engineering pipeline.
- `autism_prediction_model/predict.py`: interactive inference script leveraging calibrated ensemble model.
- Generated artefacts: `combined_training_data.csv`, `model_input.csv`, `screening_outputs/*.csv`, `screening_outputs/*.json`.

Success Metrics
---------------
- Stable tracking with high valid sample counts across sessions.
- Calibrated probabilities aligned with clinical thresholds (<0.35 low, 0.35–0.65 borderline, >=0.65 high).
- Minimal operator intervention beyond session initiation and demographic entry.
- Repeatable run sequence producing consistent artefact structure for audit and research.

Risks & Mitigations
-------------------
- **Tracking Loss**: mitigate via mirrored camera alignment, operator prompts, and environmental adjustments.
- **Dependency Drift**: maintain pinned requirements; serialized model demands original libraries (xgboost, lightgbm, scikit-learn).
- **Data Integrity**: converter enforces non-empty CSVs; warnings highlight missing metrics or invalid samples.
- **Operational Errors**: automated file cleanup before sessions prevents stale data from polluting predictions.

Opportunities
-------------
- Incorporate calibration routines for multi-monitor setups and variable seating distances.
- Extend risk reporting with historical comparisons and clinician annotations.
- Integrate quality-scoring heuristics to flag sessions requiring rerun or manual review.
- Explore alternative stimuli (audio, interactive scenes) to expand assessment coverage.

