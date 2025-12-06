ASD Eye Tracking Pipeline – Diagram Pack
========================================

1. Component Overview
---------------------
```
             +---------------------------+
             |       Operator CLI        |
             |  run_full_eye_tracker.py  |
             +-------------+-------------+
                           |
                           v
          +----------------+----------------+
          |         Session Orchestrator    |
          |  - Stimulus control             |
          |  - Metrics logging              |
          +----------------+----------------+
                           |
        +------------------+------------------+
        |                                     |
        v                                     v
+---------------+                     +---------------+
| Stimulus      |                     | EyeTracker    |
| Player        |                     | (Mediapipe)   |
| - Ball/video  |                     | - Face Mesh   |
| - OpenCV UI   |                     | - Gaze EMA    |
+-------+-------+                     +-------+-------+
        |                                     |
        +---------------------+---------------+
                              v
                    +--------------------+
                    | Metrics Accumulator|
                    | - Fixations        |
                    | - Saccades         |
                    | - Pursuit gain     |
                    +---------+----------+
                              |
                              v
                 combined_training_data.csv
                              |
                              v
                    +--------------------+
                    | Feature Converter  |
                    | - 7 ML features    |
                    | - Participant ID   |
                    +---------+----------+
                              |
                              v
                      model_input.csv
                              |
                              v
                    +--------------------+
                    | Prediction Engine  |
                    | - Calibrated stack |
                    | - Risk summaries   |
                    +---------+----------+
                              |
                              v
                 screening_outputs/*.csv/.json
```

2. Data Flow Timeline
---------------------
```
[Start]
   |
   |-- prepare environment (activate venv, ensure camera ready)
   |
   |-- run_full_eye_tracker.py
          |
          |-- remove old CSVs
          |
          |-- ball session -----------+
          |                            |
          |   gaze + stimulus samples  |
          |   -> metrics accumulator   |
          |                            |
          |-- video session -----------+
          |
          |-- write combined_training_data.csv
          |
          |-- call convert_combined_to_model_input.py
                  |
                  |-- compute ML features
                  |-- write model_input.csv
                  |-- copy to autism_prediction_model/data/
          |
          |-- wait 10 s
          |
          |-- launch predict.py (if model present)
                  |
                  |-- collect demographics
                  |-- load final_asd_model.pkl
                  |-- produce probabilities & risk labels
                  |-- save CSV/JSON reports
          |
          `-- [End]
```

3. Sequence Diagram (Capture to Prediction)
-------------------------------------------
```
Operator        Orchestrator        EyeTracker        Converter         Predictor
    |                |                  |                 |                 |
    |  run script    |                  |                 |                 |
    |--------------->|                  |                 |                 |
    |                |  start ball      |                 |                 |
    |                |----------------->|                 |                 |
    |                |                  |  gaze loop      |                 |
    |                |                  |---------------->|                 |
    |                |                  |<----------------|                 |
    |                |<-----------------| metrics summary |                 |
    |                |                  |                 |                 |
    |                |  start video     |                 |                 |
    |                |----------------->|                 |                 |
    |                |                  |  gaze loop      |                 |
    |                |                  |---------------->|                 |
    |                |                  |<----------------|                 |
    |                |<-----------------| metrics summary |                 |
    |                |                  |                 |                 |
    |                |  write combined CSV                |                 |
    |                |------------------------------------>|                 |
    |                |                  |                 |  generate model |
    |                |                  |                 |  input CSV      |
    |                |                  |                 |---------------->|
    |                |                  |                 |                 |
    |                | wait & launch predictor             |                 |
    |                |----------------------------------------------------->|
    |                |                  |                 |                 |
    |                |                  |                 |   prompt data   |
    |<------------------------------------------------------------------------
    | provide details|                  |                 |                 |
    |---------------------------------------------------------------------->|
    |                |                  |                 |                 |
    |                |                  |                 |   predictions   |
    |<----------------------------------------------------+-----------------|
    | review output  |                  |                 |                 |
```

4. Deployment Context (C4-style Level 1)
----------------------------------------
```
+-------------------------------+
| ASD Screening Workstation     |
|  - Windows 10                 |
|  - USB camera                 |
|  - Python virtual environment |
|  - Stimulus display           |
|                               |
|   +-----------------------+   |
|   | Eye Tracking App      |   |
|   | - Session runner      |   |
|   | - Feature converter   |   |
|   | - Prediction engine   |   |
|   +-----------------------+   |
|                               |
|   Outputs: model_input.csv,   |
|             screening_reports |
+---------------+---------------+
                |
                | Optional Sync / Backup (future scope)
                v
        Clinical Record Systems
```

