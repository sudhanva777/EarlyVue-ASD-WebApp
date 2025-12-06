"""Run both video and ball eye-tracking sessions and convert the results."""

from __future__ import annotations

import argparse
import subprocess
import sys
import csv
import shutil
import time
from pathlib import Path

BASE_PATH = Path(__file__).resolve().parent
EYE_TRACKER_DIR = BASE_PATH / "asd_eye_tracker_system"
CONVERTER_SCRIPT = BASE_PATH / "final_testing_csv_file_conversion" / "convert_combined_to_model_input.py"
DEFAULT_OUTPUT = BASE_PATH / "final_testing_csv_file_conversion" / "combined_training_data.csv"
DEFAULT_VIDEO = EYE_TRACKER_DIR / "High_FPS_Video_For_Eye_Detection.mp4"
PREDICTION_SCRIPT = BASE_PATH / "autism_prediction_model" / "predict.py"
PREDICTION_MODEL = BASE_PATH / "autism_prediction_model" / "final_asd_model.pkl"

sys.path.append(str(EYE_TRACKER_DIR))
from eye_tracker import EyeTracker, TrackerConfig  # type: ignore
from features import SessionMetrics  # type: ignore

COMBINED_HEADERS = [
	"ball_session_duration",
	"ball_total_fixations",
	"ball_total_saccades",
	"ball_blink_rate",
	"ball_avg_percent_on_target",
	"ball_avg_smooth_pursuit_gain",
	"ball_avg_latency_ms",
	"ball_avg_gaze_distance",
	"video_session_duration",
	"video_total_fixations",
	"video_total_saccades",
	"video_blink_rate",
	"video_avg_percent_on_target",
	"video_avg_smooth_pursuit_gain",
	"video_avg_latency_ms",
	"video_avg_gaze_distance",
]

def run_session(
	stimulus: str,
	video_path: Path | None,
	duration: int | None,
	camera_index: int | None,
) -> SessionMetrics:
	try:
		print(f"[Tracker] Running {stimulus.title()} Session...")
		config = TrackerConfig(
			stimulus=stimulus,
			video_path=video_path,
			duration=duration,
			camera_index=camera_index,
		)
		tracker = EyeTracker(config)
		return tracker.run()
	except Exception as exc:
		print(f"[Pipeline] ❌ Session '{stimulus}' failed: {exc}")
		return SessionMetrics.zero()


def log_session_summary(label: str, metrics: SessionMetrics) -> None:
	print("[Tracker] Session complete.")
	print(f"   Session Type..........: {label.title()}")
	print(f"   Valid Samples.........: {getattr(metrics, 'valid_samples', 0):6}")
	print(f"   Total Fixations.......: {metrics.total_fixations:6d}")
	print(f"   Total Saccades........: {metrics.total_saccades:6d}")
	print(f"   Blink Rate............: {metrics.blink_rate:6.2f} /min")
	print(f"   Smooth Pursuit Gain...: {metrics.avg_smooth_pursuit_gain:6.3f}")
	print(f"   Percent On Target.....: {metrics.avg_percent_on_target:6.2f} %")
	if metrics.avg_latency_ms > 0.0:
		print(f"   Avg Latency...........: {metrics.avg_latency_ms:6.1f} ms")
	if metrics.avg_gaze_distance > 0.0:
		print(f"   Avg Gaze Distance.....: {metrics.avg_gaze_distance:6.4f}")
	print()


def main() -> None:
	parser = argparse.ArgumentParser(description="Run video and ball eye-tracking sessions sequentially.")
	parser.add_argument("--video-path", type=str, default=str(DEFAULT_VIDEO), help="Stimulus video path.")
	parser.add_argument("--video-duration", type=int, default=45, help="Duration for video session in seconds.")
	parser.add_argument("--ball-duration", type=int, default=45, help="Duration for ball session in seconds.")
	parser.add_argument("--skip-video", action="store_true", help="Skip video session.")
	parser.add_argument("--skip-ball", action="store_true", help="Skip ball session.")
	parser.add_argument("--output", type=str, default=str(DEFAULT_OUTPUT), help="Combined CSV output path.")
	parser.add_argument("--camera-index", type=int, default=None, help="Optional camera index override.")
	args = parser.parse_args()

	output_path = Path(args.output)
	model_input_path = BASE_PATH / "final_testing_csv_file_conversion" / "model_input.csv"
	if output_path.exists():
		try:
			output_path.unlink()
			print(f"[Pipeline] ♻️ Removed existing output: {output_path}")
		except OSError as exc:
			print(f"[Pipeline] ⚠️ Unable to remove {output_path}: {exc}")

	if model_input_path.exists():
		try:
			model_input_path.unlink()
			print(f"[Pipeline] ♻️ Removed existing model input: {model_input_path}")
		except OSError as exc:
			print(f"[Pipeline] ⚠️ Unable to remove {model_input_path}: {exc}")

	success_any_session = False
	output_path.parent.mkdir(parents=True, exist_ok=True)

	ball_metrics = SessionMetrics.zero()
	if not args.skip_ball:
		ball_metrics = run_session(
			"ball",
			None,
			args.ball_duration,
			args.camera_index,
		)
		log_session_summary("ball", ball_metrics)
		if ball_metrics.session_duration > 0:
			success_any_session = True
	else:
		print("[Pipeline] ⏭️  Ball session skipped.")

	video_metrics = SessionMetrics.zero()
	if not args.skip_video:
		video_file = Path(args.video_path)
		if not video_file.exists():
			print(f"[Pipeline] ⚠️ Video file not found at {video_file}. Attempting fallback to default stimulus.")
			video_path = None
		else:
			video_path = video_file
		video_metrics = run_session(
			"video",
			video_path,
			args.video_duration,
			args.camera_index,
		)
		log_session_summary("video", video_metrics)
		if video_metrics.session_duration > 0:
			success_any_session = True
	else:
		print("[Pipeline] ⏭️  Video session skipped.")

	row = {header: 0.0 for header in COMBINED_HEADERS}
	row.update(ball_metrics.prefixed("ball"))
	row.update(video_metrics.prefixed("video"))

	with output_path.open("w", newline="", encoding="utf-8") as handle:
		writer = csv.DictWriter(handle, fieldnames=COMBINED_HEADERS)
		writer.writeheader()
		writer.writerow(row)
	print(f"[Pipeline] Saved combined session metrics to {output_path}")

	print("[Pipeline] ▶️ Running feature conversion ...")
	cmd = [
		sys.executable,
		str(CONVERTER_SCRIPT),
	]
	try:
		subprocess.run(cmd, check=True)
		print("[Pipeline] ✅ Pipeline complete.")
		source_model_input = BASE_PATH / "final_testing_csv_file_conversion" / "model_input.csv"
		dest_model_input = BASE_PATH / "autism_prediction_model" / "data" / "model_input.csv"
		print("[Pipeline] ⏳ Waiting 10 seconds before verifying converter output...")
		time.sleep(10)
		if source_model_input.exists():
			try:
				print(f"[Pipeline] 📄 model_input.csv found at {source_model_input}")
				shutil.copy2(source_model_input, dest_model_input)
				print(f"[Pipeline] 📁 Copied model_input.csv to {dest_model_input}")
				print("[Pipeline] ⏳ Waiting 10 seconds before launching prediction...")
				time.sleep(10)
				if not PREDICTION_SCRIPT.exists() or not PREDICTION_MODEL.exists():
					print("[Pipeline] ⚠️ Prediction script/model missing. Skipping ASD prediction.")
				else:
					print("[Pipeline] ▶️ Launching ASD prediction script...")
					predict_cmd = [
						sys.executable,
						str(PREDICTION_SCRIPT),
						"--input",
						str(dest_model_input),
						"--model",
						str(PREDICTION_MODEL),
						"--output-dir",
						str(BASE_PATH / "screening_outputs"),
					]
					subprocess.run(predict_cmd, check=True)
				print("[Pipeline] ✅ Prediction complete.")
			except subprocess.CalledProcessError as exc:
				print(f"[Pipeline] ❌ Converter failed with exit code {exc.returncode}.")
				print(f"[Pipeline] ❌ Prediction automation failed: {exc}")
		else:
			print(f"[Pipeline] ❌ model_input.csv not found at {source_model_input}. Skipping prediction.")
	except subprocess.CalledProcessError as exc:
		print(f"[Pipeline] ❌ Converter failed with exit code {exc.returncode}.")

	if not success_any_session:
		print("[Pipeline] ⚠️ No session completed successfully. Please review logs.")


if __name__ == "__main__":
	main()

