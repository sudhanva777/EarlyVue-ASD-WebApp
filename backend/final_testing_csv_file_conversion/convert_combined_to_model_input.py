import pandas as pd
import numpy as np
from pathlib import Path
import uuid

# ===== Suppress All Non-Critical Warnings for Clean Logs =====
import warnings

warnings.filterwarnings("ignore", category=UserWarning)
warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", message=".*X does not have valid feature names.*")
warnings.filterwarnings("ignore", message=".*SymbolDatabase.GetPrototype.*")
warnings.filterwarnings("ignore", message=".*XNNPACK delegate.*")
# ==============================================================

RAW = Path(r"D:/SRI GANESH/final_testing_csv_file_conversion/combined_training_data.csv")
OUT = Path(r"D:/SRI GANESH/final_testing_csv_file_conversion/model_input.csv")


def nz(values) -> float:
	nums = [float(x) for x in values if pd.notna(x) and float(x) != 0.0]
	return float(np.mean(nums)) if nums else 0.0


def main() -> None:
	df = pd.read_csv(RAW)
	if df.empty:
		raise ValueError("[Converter] ❌ combined_training_data.csv is empty.")

	r = df.iloc[0]

	fix_ct = int((r.get("ball_total_fixations", 0) or 0) + (r.get("video_total_fixations", 0) or 0))
	sac_ct = int((r.get("ball_total_saccades", 0) or 0) + (r.get("video_total_saccades", 0) or 0))
	dur = (r.get("ball_session_duration", 0) or 0) + (r.get("video_session_duration", 0) or 0)
	avg_fix_dur = (dur * 1000.0 / fix_ct) if fix_ct > 0 else 0.0
	amp = nz([r.get("ball_avg_gaze_distance", 0), r.get("video_avg_gaze_distance", 0)])
	blink = nz([r.get("ball_blink_rate", 0), r.get("video_blink_rate", 0)])
	gain = nz([r.get("ball_avg_smooth_pursuit_gain", 0), r.get("video_avg_smooth_pursuit_gain", 0)])
	pcts = [float(p) for p in [r.get("ball_avg_percent_on_target", 0), r.get("video_avg_percent_on_target", 0)] if p and float(p) > 0]
	gaze_var = max(0.0, 100.0 - np.mean(pcts)) if pcts else 0.0

	data = pd.DataFrame(
		[
			{
				"fixation_count": fix_ct,
				"avg_fixation_duration": avg_fix_dur,
				"saccade_count": sac_ct,
				"avg_saccade_amplitude": amp,
				"blink_rate": blink,
				"smooth_pursuit_gain": gain,
				"gaze_variability": gaze_var,
			}
		]
	)

	# === AUTO-GENERATE PARTICIPANT ID COLUMN ===
	if "participant_id" not in data.columns:
		unique_id = f"participant_{uuid.uuid4().hex[:8]}"
		data.insert(0, "participant_id", unique_id)  # makes it the first column
		print(f"[Converter] 🆔 Assigned Participant ID: {unique_id}")
	# ===========================================

	OUT.parent.mkdir(parents=True, exist_ok=True)
	data.to_csv(OUT, index=False)
	print(f"[Converter] ✅ Feature extraction complete -> {OUT}")


if __name__ == "__main__":
	main()

