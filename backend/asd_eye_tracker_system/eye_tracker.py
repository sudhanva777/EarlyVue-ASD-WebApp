"""Manual ASD eye tracker with stimulus playback, smoothing, and live metrics."""
from __future__ import annotations

import argparse
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple

import cv2
import mediapipe as mp
import numpy as np

# ===== Suppress All Non-Critical Warnings for Clean Logs =====
import warnings

warnings.filterwarnings("ignore", category=UserWarning)
warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", message=".*X does not have valid feature names.*")
warnings.filterwarnings("ignore", message=".*SymbolDatabase.GetPrototype.*")
warnings.filterwarnings("ignore", message=".*XNNPACK delegate.*")
# ==============================================================

CURRENT_DIR = Path(__file__).resolve().parent
if str(CURRENT_DIR) not in sys.path:
	sys.path.append(str(CURRENT_DIR))

from utils.filters import GazeSmoother  # type: ignore
from features import SessionMetrics, SessionMetricsAccumulator  # type: ignore

BASE_PATH = Path("D:/SRI GANESH")
EYE_TRACKER_DIR = BASE_PATH / "asd_eye_tracker_system"
DEFAULT_STIMULUS = EYE_TRACKER_DIR / "High_FPS_Video_For_Eye_Detection.mp4"
METRIC_PRINT_INTERVAL = 1.0


def safe_print(message: str) -> None:
	try:
		print(message)
	except UnicodeEncodeError:
		print(message.encode("ascii", "replace").decode("ascii"))


@dataclass
class TrackerConfig:
	smoothing: str = "ema"
	stimulus: str = "video"  # "video" or "ball"
	video_path: Optional[Path] = None
	duration: Optional[int] = None  # seconds
	camera_index: Optional[int] = None


class EyeTracker:
	def __init__(self, config: TrackerConfig):
		self.config = config
		self.face_mesh = mp.solutions.face_mesh.FaceMesh(
			static_image_mode=False,
			max_num_faces=1,
			refine_landmarks=True,
			min_detection_confidence=0.5,
			min_tracking_confidence=0.5,
		)
		self.drawing_utils = mp.solutions.drawing_utils
		self.drawing_spec = self.drawing_utils.DrawingSpec(color=(0, 255, 0), thickness=1, circle_radius=1)

		self.smoother = GazeSmoother(method=config.smoothing)

		self.camera_index = config.camera_index
		self.stimulus_video: Optional[cv2.VideoCapture] = None
		self.stimulus_position = np.array([0.5, 0.5], dtype=float)
		self.ball_velocity = np.array([0.02, 0.015], dtype=float)
		self.active_stimulus_label = config.stimulus
		self.mirror_camera = True
		self.percent_radius = 0.15
		self.default_duration = 45
		self.ear_buffer: List[float] = []

	def detect_camera(self) -> Optional[int]:
		if self.camera_index is not None:
			return self.camera_index

		for idx in [1, 2, 0]:
			cap = cv2.VideoCapture(idx)
			if cap.isOpened():
				ret, frame = cap.read()
				cap.release()
				if ret and frame is not None:
					safe_print(f"[Tracker] ✅ Using camera index {idx}")
					return idx
		safe_print("[Tracker] ❌ No camera found.")
		return None

	def load_stimulus(self) -> bool:
		if self.config.stimulus == "video":
			video_path = self.config.video_path or DEFAULT_STIMULUS
			if not video_path.exists():
				safe_print(f"[Tracker] ⚠️ Video stimulus not found at {video_path}. Falling back to dynamic ball stimulus.")
				self.config.stimulus = "ball"
				self.active_stimulus_label = "ball"
			else:
				self.stimulus_video = cv2.VideoCapture(str(video_path))
				if not self.stimulus_video.isOpened():
					safe_print("[Tracker] ⚠️ Unable to open video stimulus. Falling back to dynamic ball stimulus.")
					self.config.stimulus = "ball"
					self.active_stimulus_label = "ball"
				else:
					self.active_stimulus_label = "video"
					safe_print(f"[Tracker] 🎞️ Loaded video stimulus: {video_path}")
		if self.config.stimulus == "ball":
			self.active_stimulus_label = "ball"
			self.stimulus_position = np.array([0.5, 0.5], dtype=float)
			safe_print("[Tracker] ⚽ Using dynamic ball stimulus.")
		return True

	def run(self) -> SessionMetrics:
		camera_idx = self.detect_camera()
		if camera_idx is None:
			return SessionMetrics.zero()

		if not self.load_stimulus():
			return SessionMetrics.zero()

		cap = cv2.VideoCapture(camera_idx)
		if not cap.isOpened():
			safe_print("[Tracker] ❌ Unable to open camera feed.")
			return SessionMetrics.zero()

		metrics_acc = SessionMetricsAccumulator(
			session_label=self.active_stimulus_label,
			percent_threshold=self.percent_radius,
		)
		last_console_update = time.time()
		fps_last_time = time.time()
		fps_counter = 0
		fps_value = 0.0
		tracking_warning_shown = False
		prev_stimulus_point: Optional[np.ndarray] = None
		prev_gaze_point: Optional[np.ndarray] = None

		cv2.namedWindow("Live Feed", cv2.WINDOW_NORMAL)
		cv2.resizeWindow("Live Feed", 640, 480)
		cv2.moveWindow("Live Feed", 980, 100)

		cv2.namedWindow("Stimulus", cv2.WINDOW_NORMAL)
		cv2.resizeWindow("Stimulus", 800, 600)
		cv2.moveWindow("Stimulus", 100, 100)

		safe_print("[Tracker] ▶️ Tracking started. Press 'q' to stop.")

		try:
			start_time = time.time()
			while True:
				now = time.time()
				duration_limit = self.config.duration or self.default_duration
				if (now - start_time) > duration_limit:
					break

				ret, frame = cap.read()
				if not ret:
					safe_print("[Tracker] ⚠️ Camera frame not available.")
					break

				fps_counter += 1
				if now - fps_last_time >= 1.0:
					fps_value = fps_counter / (now - fps_last_time)
					fps_counter = 0
					fps_last_time = now

				gaze, ear, landmarks = self._estimate_gaze(frame)
				stimulus_point, _ = self._update_and_show_stimulus()
				stimulus_np = np.asarray(stimulus_point, dtype=float)

				if gaze is not None:
					if self.mirror_camera:
						gaze[0] = 1.0 - gaze[0]
					gaze = np.array([np.clip(gaze[0], 0.0, 1.0), np.clip(gaze[1], 0.0, 1.0)], dtype=float)
					smoothed = np.asarray(self.smoother.smooth(tuple(gaze)))
					smoothed = np.array([np.clip(smoothed[0], 0.0, 1.0), np.clip(smoothed[1], 0.0, 1.0)], dtype=float)
					metrics_acc.update(
						stimulus_np,
						now,
						gaze_point=smoothed,
						ear=ear,
						percent_radius=self.percent_radius,
					)
					if (
						prev_stimulus_point is not None
						and prev_gaze_point is not None
						and self.active_stimulus_label == "ball"
					):
						stim_vel = float(np.linalg.norm(stimulus_np - prev_stimulus_point))
						gaze_vel = float(np.linalg.norm(smoothed - prev_gaze_point))
						if stim_vel > 1e-4:
							inst_gain = float(np.clip(gaze_vel / stim_vel, 0.0, 3.0))
							metrics_acc.add_pursuit_gain(inst_gain)
					prev_gaze_point = smoothed.copy()

					if tracking_warning_shown:
						safe_print("[Tracker] ✅ Face tracking re-established.")
						tracking_warning_shown = False

					self._draw_gaze_marker(frame, smoothed)
				else:
					metrics_acc.update(
						stimulus_np,
						now,
						gaze_point=None,
						ear=ear,
						percent_radius=self.percent_radius,
					)
					prev_gaze_point = None
					if not tracking_warning_shown:
						safe_print("[Tracker] ⚠️ Face tracking lost. Holding last metrics.")
						tracking_warning_shown = True

				prev_stimulus_point = stimulus_np.copy()

				if landmarks is not None:
					self._draw_landmarks(frame, landmarks)

				self._draw_overlay_text(frame, fps_value, ear)

				cv2.imshow("Live Feed", frame)

				self._update_blink_threshold(metrics_acc, ear, now)

				if now - last_console_update >= METRIC_PRINT_INTERVAL:
					self._print_live_metrics(metrics_acc.current_metrics())
					last_console_update = now

				if cv2.waitKey(1) & 0xFF == ord("q"):
					break
		except Exception as exc:
			safe_print(f"[Tracker] ❌ Unexpected error: {exc}")
		finally:
			cap.release()
			if self.stimulus_video:
				self.stimulus_video.release()
			cv2.destroyAllWindows()

		session_metrics = metrics_acc.finalize()
		safe_print("[Tracker] ✅ Session complete.")
		self._print_session_summary(session_metrics, metrics_acc.valid_samples)
		return session_metrics

	def _estimate_gaze(
		self, frame: np.ndarray
	) -> Tuple[Optional[np.ndarray], Optional[float], Optional["mp.framework.formats.landmark_pb2.NormalizedLandmarkList"]]:
		try:
			rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
			results = self.face_mesh.process(rgb)
		except Exception:
			return None, None, None

		if not results.multi_face_landmarks:
			return None, None, None

		landmarks = results.multi_face_landmarks[0]
		left_ratio = self._eye_gaze_ratio(
			landmarks,
			outer_idx=33,
			inner_idx=133,
			top_idx=159,
			bottom_idx=145,
			iris_indices=[468, 469, 470, 471],
		)
		right_ratio = self._eye_gaze_ratio(
			landmarks,
			outer_idx=362,
			inner_idx=263,
			top_idx=386,
			bottom_idx=374,
			iris_indices=[473, 474, 475, 476],
		)
		if left_ratio is None or right_ratio is None:
			return None, None, None

		gaze = (left_ratio + right_ratio) / 2.0
		ear = self._eye_aspect_ratio(landmarks, [33, 160, 158, 133, 153, 144])

		if not np.isfinite(ear):
			ear = 0.0

		return np.asarray(gaze, dtype=float), float(ear), landmarks

	def _eye_center(self, landmarks, idxs) -> Optional[np.ndarray]:
		points = []
		for i in idxs:
			try:
				lm = landmarks.landmark[i]
			except (IndexError, AttributeError):
				return None
			points.append([float(lm.x), float(lm.y)])

		if not points:
			return None

		arr = np.asarray(points, dtype=np.float32)
		if np.isnan(arr).any() or np.isinf(arr).any():
			return None

		return arr.mean(axis=0)

	def _eye_gaze_ratio(
		self,
		landmarks,
		outer_idx: int,
		inner_idx: int,
		top_idx: int,
		bottom_idx: int,
		iris_indices: List[int],
	) -> Optional[np.ndarray]:
		try:
			outer = np.array([landmarks.landmark[outer_idx].x, landmarks.landmark[outer_idx].y], dtype=float)
			inner = np.array([landmarks.landmark[inner_idx].x, landmarks.landmark[inner_idx].y], dtype=float)
			top = np.array([landmarks.landmark[top_idx].x, landmarks.landmark[top_idx].y], dtype=float)
			bottom = np.array([landmarks.landmark[bottom_idx].x, landmarks.landmark[bottom_idx].y], dtype=float)
			iris_points = np.array(
				[[landmarks.landmark[idx].x, landmarks.landmark[idx].y] for idx in iris_indices],
				dtype=float,
			)
		except (IndexError, AttributeError):
			return None

		if not np.isfinite(iris_points).all():
			return None

		iris_center = iris_points.mean(axis=0)
		horizontal_span = np.abs(inner[0] - outer[0])
		vertical_span = np.abs(bottom[1] - top[1])
		if horizontal_span < 1e-6 or vertical_span < 1e-6:
			return None

		h_min, h_max = sorted([outer[0], inner[0]])
		v_min, v_max = sorted([top[1], bottom[1]])
		horizontal_ratio = np.clip((iris_center[0] - h_min) / (horizontal_span + 1e-6), 0.0, 1.0)
		vertical_ratio = np.clip((iris_center[1] - v_min) / (vertical_span + 1e-6), 0.0, 1.0)
		return np.array([horizontal_ratio, vertical_ratio], dtype=float)

	def _eye_aspect_ratio(self, landmarks, idxs) -> float:
		points = []
		for i in idxs:
			try:
				lm = landmarks.landmark[i]
			except (IndexError, AttributeError):
				return 0.0
			points.append([float(lm.x), float(lm.y)])

		arr = np.asarray(points, dtype=np.float32)
		if arr.shape[0] < 6:
			return 0.0

		try:
			vertical = np.linalg.norm(arr[1] - arr[5]) + np.linalg.norm(arr[2] - arr[4])
			horizontal = 2 * np.linalg.norm(arr[0] - arr[3])
		except Exception:
			return 0.0

		if horizontal <= 0 or not np.isfinite(vertical) or not np.isfinite(horizontal):
			return 0.0

		return float(vertical / horizontal)

	def _draw_landmarks(self, frame: np.ndarray, landmarks) -> None:
		self.drawing_utils.draw_landmarks(
			frame,
			landmarks,
			mp.solutions.face_mesh.FACEMESH_CONTOURS,
			landmark_drawing_spec=self.drawing_spec,
			connection_drawing_spec=self.drawing_spec,
		)

	def _draw_gaze_marker(self, frame: np.ndarray, gaze_point: np.ndarray) -> None:
		h, w = frame.shape[:2]
		x = int(np.clip(gaze_point[0], 0.0, 1.0) * w)
		y = int(np.clip(gaze_point[1], 0.0, 1.0) * h)
		cv2.circle(frame, (x, y), 6, (0, 255, 255), -1)

	def _draw_overlay_text(self, frame: np.ndarray, fps: float, ear: Optional[float]) -> None:
		cv2.putText(frame, f"FPS: {fps:5.1f}", (10, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
		if ear is not None:
			cv2.putText(frame, f"EAR: {ear:0.3f}", (10, 45), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)

	def _print_live_metrics(self, metrics: SessionMetrics) -> None:
		safe_print("[Tracker] Updating live metrics...")
		safe_print(f"   %-26s {metrics.avg_percent_on_target:6.2f}%%" % "Percent on Target:")
		safe_print(f"   %-26s {metrics.avg_smooth_pursuit_gain:6.3f}" % "Smooth Pursuit Gain:")
		safe_print(f"   %-26s {metrics.avg_latency_ms:6.1f} ms" % "Avg Latency:")
		safe_print(f"   %-26s {metrics.avg_gaze_distance:6.4f}" % "Avg Gaze Distance:")
		safe_print(f"   %-26s {metrics.blink_rate:6.2f} /min" % "Blink Rate:")

	def _print_session_summary(self, metrics: SessionMetrics, valid_samples: int) -> None:
		safe_print("   Valid Samples.........: %6d" % valid_samples)
		safe_print("   Total Fixations.......: %6d" % metrics.total_fixations)
		safe_print("   Total Saccades........: %6d" % metrics.total_saccades)
		safe_print("   Blink Rate............: %6.2f /min" % metrics.blink_rate)
		safe_print("   Smooth Pursuit Gain...: %6.3f" % metrics.avg_smooth_pursuit_gain)
		safe_print("   Percent On Target.....: %6.2f %%" % metrics.avg_percent_on_target)
		if metrics.avg_latency_ms > 0.0:
			safe_print("   Avg Latency...........: %6.1f ms" % metrics.avg_latency_ms)
		if metrics.avg_gaze_distance > 0.0:
			safe_print("   Avg Gaze Distance.....: %6.4f" % metrics.avg_gaze_distance)
		if valid_samples < 10:
			safe_print("   ⚠️  Limited valid samples detected. Reposition the participant or adjust lighting.")

	def _update_and_show_stimulus(self) -> Tuple[Tuple[float, float], str]:
		if self.config.stimulus == "video" and self.stimulus_video:
			ret, stimulus_frame = self.stimulus_video.read()
			if not ret:
				self.stimulus_video.set(cv2.CAP_PROP_POS_FRAMES, 0)
				ret, stimulus_frame = self.stimulus_video.read()
			if ret:
				cv2.imshow("Stimulus", stimulus_frame)
			return (0.5, 0.5), "video"

		canvas = np.zeros((600, 800, 3), dtype=np.uint8)
		self.stimulus_position += self.ball_velocity
		for axis in [0, 1]:
			if self.stimulus_position[axis] < 0.1 or self.stimulus_position[axis] > 0.9:
				self.ball_velocity[axis] *= -1
				self.stimulus_position[axis] = np.clip(self.stimulus_position[axis], 0.1, 0.9)
		center = (int(self.stimulus_position[0] * 800), int(self.stimulus_position[1] * 600))
		cv2.circle(canvas, center, 20, (0, 255, 0), -1)
		cv2.imshow("Stimulus", canvas)
		return tuple(self.stimulus_position.tolist()), "ball"

	def _update_blink_threshold(
		self,
		metrics_acc: SessionMetricsAccumulator,
		ear: Optional[float],
		timestamp: float,
	) -> None:
		if ear is None or not np.isfinite(ear):
			metrics_acc.update_blink(False, timestamp)
			return

		self.ear_buffer.append(ear)
		if len(self.ear_buffer) > 300:
			self.ear_buffer.pop(0)

		if len(self.ear_buffer) > 60:
			median_ear = float(np.median(self.ear_buffer))
			blink_threshold = median_ear * 0.78
		else:
			blink_threshold = 0.21

		is_blink = ear < blink_threshold
		metrics_acc.update_blink(is_blink, timestamp)


def parse_args() -> argparse.Namespace:
	parser = argparse.ArgumentParser(description="Run the manual ASD eye tracker session.")
	parser.add_argument("--stimulus", choices=["video", "ball"], default="video", help="Stimulus type.")
	parser.add_argument("--video-path", type=str, default=None, help="Custom stimulus video path.")
	parser.add_argument("--duration", type=int, default=None, help="Session duration in seconds.")
	parser.add_argument("--camera-index", type=int, default=None, help="Camera index override.")
	return parser.parse_args()


def main() -> None:
	args = parse_args()
	config = TrackerConfig(
		stimulus=args.stimulus,
		video_path=Path(args.video_path) if args.video_path else None,
		duration=args.duration,
		camera_index=args.camera_index,
	)

	safe_print("\n=== ASD Eye Tracker (Manual) ===")
	tracker = EyeTracker(config)
	tracker.run()


if __name__ == "__main__":
	main()

