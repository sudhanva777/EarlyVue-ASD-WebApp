ASD Eye Tracking Pipeline – Executive Summary
=============================================

Project Purpose
---------------
- Deliver a reproducible, camera-based eye tracking workflow that captures structured gaze responses to controlled stimuli for autism-spectrum screening.
- Translate raw gaze measurements into calibrated machine-learning risk scores that clinicians and researchers can interpret quickly.

Business Value
--------------
- Automates data capture, feature engineering, and risk reporting to reduce manual effort during pre-clinical ASD assessments.
- Enables consistent longitudinal monitoring by standardising session protocols and output formats.
- Provides auditable summaries (CSV/JSON) suitable for record-keeping, remote review, or integration with broader health data systems.

Key Outcomes
------------
- Dual-stimulus capture pipeline (dynamic ball + social video) with live HUD feedback and quality alarms.
- Feature conversion that condenses dozens of raw metrics into seven ML-ready features plus participant identifiers.
- Calibrated stacked ensemble (RandomForest, XGBoost, SVM, LightGBM) producing probability-based risk categories aligned with clinical thresholds.
- Automated report generation for rapid communication of screening results.

Stakeholders
------------
- Clinicians and therapists seeking quick ASD risk insights during screening sessions.
- Researchers collecting standardized gaze datasets for longitudinal or comparative studies.
- Technical operators responsible for maintaining camera rigs, running sessions, and managing prediction outputs.

Strategic Considerations
------------------------
- Maintain the full dependency stack (mediapipe, xgboost, lightgbm, scikit-learn) to ensure compatibility with the serialized ensemble.
- Capture environment quality (lighting, participant positioning) directly influences metric reliability; include calibration and operator training in deployments.
- Plan for secure storage or transmission of generated assessment files if used in regulated healthcare settings.

Next Steps
----------
- Harden the workflow for field deployment: automated camera checks, retry logic, and richer operator guidance.
- Extend prediction reporting with longitudinal trend analysis when multiple sessions per participant are available.
- Evaluate alternative stimuli and demographic adjustments to broaden applicability across age groups and sensory profiles.

