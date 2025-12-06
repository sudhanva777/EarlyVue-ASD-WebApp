# ASD Eye-Tracking Model – Working Notes

This document explains how the training and inference stack operates, why `xgboost`, `lightgbm`, and `svm` appear in the dependency list, and how the calibrated ensemble is constructed end-to-end.

---

## 1. Data Flow Recap
1. `run_full_eye_tracker.py` executes the ball (45 s) and video (45 s) sessions.
2. `asd_eye_tracker_system/eye_tracker.py` and `features.py` stream gaze/ear samples, compute session summaries, and save `combined_training_data.csv`.
3. `final_testing_csv_file_conversion/convert_combined_to_model_input.py` maps the ball_/video_ metrics into the seven ML-ready features, producing `model_input.csv`.
4. For **training**, a labeled dataset (`final_training_data.csv`) is expected, containing those features plus `ASD_label`.
5. For **inference**, `autism_prediction_model/predict.py` loads the deployed model (`final_asd_model.pkl`) and consumes `model_input.csv`.

---

## 2. Training Script (`autism_prediction_model/model_tuning.py`)

### 2.1 Inputs
- `final_training_data.csv` (features + `ASD_label`)

### 2.2 Preprocessing
1. Loads the CSV, isolates the numeric features (drops `participant_id`).
2. Converts columns to floats and drops rows with invalid entries.
3. Performs a stratified 80/20 train–test split to preserve class balance.
4. Applies `StandardScaler` to normalize features for models that benefit from scaling (notably SVM).

### 2.3 Base Learner Tuning
`tune_base_models()` runs a `GridSearchCV` (5-fold, ROC-AUC scoring) for each base learner:

| Model                | Library        | Purpose                                                    |
|----------------------|----------------|------------------------------------------------------------|
| RandomForest         | scikit-learn   | Bagging baseline with feature randomness (nonlinear splits)|
| XGBClassifier        | xgboost        | Gradient-boosted trees with shrinkage + regularization     |
| SVC (RBF kernel)     | scikit-learn   | Captures nonlinear boundaries in a high-dimensional space  |
| LGBMClassifier       | lightgbm       | Histogram-based boosting for speed + regularization        |

The fitted best estimator from each grid search is saved for stacking.

> **Why keep xgboost/lightgbm/svm?**  
> They are explicitly instantiated, tuned, and used in the ensemble. Removing their packages would break training (and inference, because the saved pipeline expects their classes).

### 2.4 Stacking Ensemble
- `StackingClassifier` is configured with the four tuned base learners.  
- Meta-learner: `LogisticRegression(random_state=42, max_iter=1000)`  
- Cross-validation: 5 folds (`cv=5`), using `predict_proba` outputs to feed the meta layer.

This approach allows each base learner to contribute complementary decision boundaries while the meta-learner learns optimal blending weights.

### 2.5 Probability Calibration
- `CalibratedClassifierCV` wraps the stacking ensemble with sigmoid (Platt) scaling (`method="sigmoid"`, `cv=5`, `ensemble=True`).  
- Calibration reduces over/under-confidence and improves Brier score, which is important for clinical risk reporting.

### 2.6 Evaluation
On the held-out 20% test split:
- Accuracy, precision, recall, F1-score, ROC-AUC, Brier score.  
- Full classification report and confusion matrix.  
- Calibration curve saved to `autism_prediction_model/calibration_curve.png`.

### 2.7 Final Pipeline Export
1. Refit scaler + calibrated ensemble on the **entire** dataset (`X`, `y`).
2. Wrap them in an scikit-learn `Pipeline([("scaler", scaler), ("model", calibrated_model)])`.
3. Serialize with `joblib.dump` to `autism_prediction_model/final_asd_model.pkl`.

This pipeline is what `predict.py` loads for inference. The serialized object contains the scaler, RandomForest, XGBoost, SVM, LightGBM, logistic meta-learner, and calibration parameters—hence those libraries remain required dependencies.

---

## 3. Prediction Script (`autism_prediction_model/predict.py`)

1. Loads `model_input.csv`.  
2. Checks required columns (including `participant_id`).  
3. Converts to numeric, fills missing values with `0.0`.  
4. Loads the serialized pipeline (`joblib.load`).  
5. Runs predictions: class labels (`predict`) and probabilities (`predict_proba`).  
6. Applies risk thresholds to produce clinical categories:
   - `< 0.35`: Low Risk  
   - `< 0.65`: Borderline / Needs Evaluation  
   - `>= 0.65`: High ASD Likelihood
7. Writes results to CSV + JSON under `screening_outputs/` with timestamps.  
8. Prints a formatted list to the console.

Because the pipeline already encapsulates all base learners and preprocessing, inference requires only `joblib`, `numpy`, `pandas`, `scikit-learn`, `xgboost`, and `lightgbm`.

---

## 4. Dependencies Justification

| Package          | Why Needed                                                                    |
|------------------|--------------------------------------------------------------------------------|
| `mediapipe`      | FaceMesh detection and landmarks for live tracking                             |
| `opencv-python`  | Camera feed, stimulus rendering, window management                             |
| `numpy`          | Numerical operations for gaze metrics, feature generation, ML input            |
| `pandas`         | CSV ingestion/export, feature engineering                                      |
| `matplotlib`     | Calibration curve plot in `model_tuning.py`                                    |
| `scikit-learn`   | Base learners (RF, SVM), stacking, calibration, metrics, pipelines             |
| `lightgbm`       | Gradient-boosted decision tree base learner                                    |
| `xgboost`        | Gradient boosting (XGBoost) base learner                                       |
| `scipy`          | Numerical routines used by scikit-learn                                        |
| `joblib`         | Model persistence (`final_asd_model.pkl`)                                      |

Removing `xgboost`, `lightgbm`, or SVM-related dependencies would break training and prediction, because the serialized pipeline references these classes (joblib needs their modules at load time).

---

## 5. Operational Modes

| Mode       | Script                                   | Dependencies Required          |
|------------|-------------------------------------------|--------------------------------|
| Live capture | `run_full_eye_tracker.py`               | mediapipe, opencv-python, numpy, pandas |
| Training   | `autism_prediction_model/model_tuning.py` | scikit-learn, xgboost, lightgbm, matplotlib, numpy, pandas, scipy, joblib |
| Inference  | `autism_prediction_model/predict.py`      | joblib, scikit-learn, xgboost, lightgbm, numpy, pandas |

If you only *run* the eye-tracker and predictor (without retraining), you still need the Boosting libraries because the serialized model contains them. For minimal runtime packaging on a target device, you could export predictions as simple probabilities after running the model externally, but within this project the complete ensemble is preserved.

---

## 6. Summary
- The ensemble relies on multiple base learners (RandomForest, XGBoost, SVM, LightGBM) tuned via grid search.  
- A logistic regression meta-learner stacks their outputs.  
- Calibrated probabilities ensure meaningful risk categorization.  
- The exported pipeline embeds all preprocessors and estimators, requiring corresponding libraries at inference time.  
- Therefore, keep `xgboost`, `lightgbm`, and scikit-learn’s SVM support in the environment; they are an integral part of the deployed ASD prediction model.
# ASD Eye-Tracking Model – Working Notes

This document explains how the training and inference stack operates, why `xgboost`, `lightgbm`, and `svm` appear in the dependency list, and how the calibrated ensemble is constructed end-to-end.

---

## 1. Data Flow Recap
1. `run_full_eye_tracker.py` executes the ball (45 s) and video (45 s) sessions.
2. `asd_eye_tracker_system/eye_tracker.py` and `features.py` stream gaze/ear samples, compute session summaries, and save `combined_training_data.csv`.
3. `final_testing_csv_file_conversion/convert_combined_to_model_input.py` maps the ball_/video_ metrics into the seven ML-ready features, producing `model_input.csv`.
4. For **training**, a labeled dataset (`final_training_data.csv`) is expected, containing those features plus `ASD_label`.
5. For **inference**, `autism_prediction_model/predict.py` loads the deployed model (`final_asd_model.pkl`) and consumes `model_input.csv`.

---

## 2. Training Script (`autism_prediction_model/model_tuning.py`)

### 2.1 Inputs
- `final_training_data.csv` (features + `ASD_label`)

### 2.2 Preprocessing
1. Loads the CSV, isolates the numeric features (drops `participant_id`).
2. Converts columns to floats and drops rows with invalid entries.
3. Performs a stratified 80/20 train–test split to preserve class balance.
4. Applies `StandardScaler` to normalize features for models that benefit from scaling (notably SVM).

### 2.3 Base Learner Tuning
`tune_base_models()` runs a `GridSearchCV` (5-fold, ROC-AUC scoring) for each base learner:

| Model                | Library        | Purpose                                                    |
|----------------------|----------------|------------------------------------------------------------|
| RandomForest         | scikit-learn   | Bagging baseline with feature randomness (nonlinear splits)|
| XGBClassifier        | xgboost        | Gradient-boosted trees with shrinkage + regularization     |
| SVC (RBF kernel)     | scikit-learn   | Captures nonlinear boundaries in a high-dimensional space  |
| LGBMClassifier       | lightgbm       | Histogram-based boosting for speed + regularization        |

The fitted best estimator from each grid search is saved for stacking.

> **Why keep xgboost/lightgbm/svm?**  
> They are explicitly instantiated, tuned, and used in the ensemble. Removing their packages would break training (and inference, because the saved pipeline expects their classes).

### 2.4 Stacking Ensemble
- `StackingClassifier` is configured with the four tuned base learners.  
- Meta-learner: `LogisticRegression(random_state=42, max_iter=1000)`  
- Cross-validation: 5 folds (`cv=5`), using `predict_proba` outputs to feed the meta layer.

This approach allows each base learner to contribute complementary decision boundaries while the meta-learner learns optimal blending weights.

### 2.5 Probability Calibration
- `CalibratedClassifierCV` wraps the stacking ensemble with sigmoid (Platt) scaling (`method="sigmoid"`, `cv=5`, `ensemble=True`).  
- Calibration reduces over/under-confidence and improves Brier score, which is important for clinical risk reporting.

### 2.6 Evaluation
On the held-out 20% test split:
- Accuracy, precision, recall, F1-score, ROC-AUC, Brier score.  
- Full classification report and confusion matrix.  
- Calibration curve saved to `autism_prediction_model/calibration_curve.png`.

### 2.7 Final Pipeline Export
1. Refit scaler + calibrated ensemble on the **entire** dataset (`X`, `y`).
2. Wrap them in an scikit-learn `Pipeline([("scaler", scaler), ("model", calibrated_model)])`.
3. Serialize with `joblib.dump` to `autism_prediction_model/final_asd_model.pkl`.

This pipeline is what `predict.py` loads for inference. The serialized object contains the scaler, RandomForest, XGBoost, SVM, LightGBM, logistic meta-learner, and calibration parameters—hence those libraries remain required dependencies.

---

## 3. Prediction Script (`autism_prediction_model/predict.py`)

1. Loads `model_input.csv`.  
2. Checks required columns (including `participant_id`).  
3. Converts to numeric, fills missing values with `0.0`.  
4. Loads the serialized pipeline (`joblib.load`).  
5. Runs predictions: class labels (`predict`) and probabilities (`predict_proba`).  
6. Applies risk thresholds to produce clinical categories:
   - `< 0.35`: Low Risk  
   - `< 0.65`: Borderline / Needs Evaluation  
   - `>= 0.65`: High ASD Likelihood
7. Writes results to CSV + JSON under `screening_outputs/` with timestamps.  
8. Prints a formatted table to the console.

Because the pipeline already encapsulates all base learners and preprocessing, inference requires only `joblib`, `numpy`, `pandas`, `scikit-learn`, `xgboost`, and `lightgbm`.

---

## 4. Dependencies Justification

| Package          | Why Needed                                                                    |
|------------------|--------------------------------------------------------------------------------|
| `mediapipe`      | FaceMesh detection and landmarks for live tracking                             |
| `opencv-python`  | Camera feed, stimulus rendering, window management                             |
| `numpy`          | Numerical operations for gaze metrics, feature generation, ML input            |
| `pandas`         | CSV ingestion/export, feature engineering                                      |
| `matplotlib`     | Calibration curve plot in `model_tuning.py`                                    |
| `scikit-learn`   | Base learners (RF, SVM), stacking, calibration, metrics, pipelines             |
| `lightgbm`       | Gradient-boosted decision tree base learner                                    |
| `xgboost`        | Gradient boosting (XGBoost) base learner                                       |
| `scipy`          | Numerical routines used by scikit-learn                                        |
| `joblib`         | Model persistence (`final_asd_model.pkl`)                                      |

Removing `xgboost`, `lightgbm`, or SVM-related dependencies would break training and prediction, because the serialized pipeline references these classes (joblib needs their modules at load time).

---

## 5. Operational Modes

| Mode       | Script                                   | Dependencies Required          |
|------------|-------------------------------------------|--------------------------------|
| Live capture | `run_full_eye_tracker.py`               | mediapipe, opencv-python, numpy, pandas |
| Training   | `autism_prediction_model/model_tuning.py` | scikit-learn, xgboost, lightgbm, matplotlib, numpy, pandas, scipy, joblib |
| Inference  | `autism_prediction_model/predict.py`      | joblib, scikit-learn, xgboost, lightgbm, numpy, pandas |

If you only *run* the eye-tracker and predictor (without retraining), you still need the Boosting libraries because the serialized model contains them. For minimal runtime packaging on a target device, you could export predictions as simple probabilities after running the model externally, but within this project the complete ensemble is preserved.

---

## 6. Summary
- The ensemble relies on multiple base learners (RandomForest, XGBoost, SVM, LightGBM) tuned via grid search.  
- A logistic regression meta-learner stacks their outputs.  
- Calibrated probabilities ensure meaningful risk categorization.  
- The exported pipeline embeds all preprocessors and estimators, requiring corresponding libraries at inference time.  
- Therefore, keep `xgboost`, `lightgbm`, and scikit-learn’s SVM support in the environment; they are an integral part of the deployed ASD prediction model.`

