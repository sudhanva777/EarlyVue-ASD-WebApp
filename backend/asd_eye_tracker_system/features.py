"""Session metrics accumulation for the ASD eye-tracking pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

import numpy as np


@dataclass
class SessionMetrics:
	session_duration: float = 0.0
	total_fixations: int = 0
	total_saccades: int = 0
	blink_rate: float = 0.0
	avg_percent_on_target: float = 0.0
	avg_smooth_pursuit_gain: float = 0.0
	avg_latency_ms: float = 0.0
	avg_gaze_distance: float = 0.0
	valid_samples: int = 0

	FIELD_ORDER: List[str] = field(
		default_factory=lambda: [
			"session_duration",
			"total_fixations",
			"total_saccades",
			"blink_rate",
			"avg_percent_on_target",
			"avg_smooth_pursuit_gain",
			"avg_latency_ms",
			"avg_gaze_distance",
		]
	)

	def prefixed(self, prefix: str) -> Dict[str, float]:
		return {f"{prefix}_{field}": getattr(self, field, 0.0) for field in self.FIELD_ORDER}

	@classmethod
	def zero(cls) -> "SessionMetrics":
		return cls()


def _count_streaks(mask: np.ndarray, min_length: int) -> int:
	count = 0
	streak = 0
	for value in mask:
		if value:
			streak += 1
		else:
			if streak >= min_length:
				count += 1
			streak = 0
	if streak >= min_length:
		count += 1
	return count


class SessionMetricsAccumulator:
	def __init__(
		self,
		session_label: str,
		percent_threshold: float = 0.2,
		ear_threshold: float = 0.21,
		saccade_velocity_threshold: float = 0.4,
		min_fixation_duration: float = 0.2,
		smooth_gain_eps: float = 1e-4,
	) -> None:
		self.session_label = session_label
		self.percent_threshold = percent_threshold
		self.ear_threshold = ear_threshold
		self.saccade_velocity_threshold = saccade_velocity_threshold
		self.min_fixation_duration = min_fixation_duration
		self.smooth_gain_eps = smooth_gain_eps

		self.timestamps: List[float] = []
		self.gaze_points: List[np.ndarray] = []
		self.stimulus_points: List[np.ndarray] = []
		self.ear_values: List[float] = []
		self.pursuit_gains: List[float] = []
		self.blink_events: int = 0
		self.prev_blink_state: bool = False

	@property
	def valid_samples(self) -> int:
		if not self.gaze_points:
			return 0
		gaze = np.asarray(self.gaze_points, dtype=float)
		return int(np.isfinite(gaze[:, 0]).sum())

	def update(
		self,
		stimulus_point: np.ndarray,
		timestamp: float,
		gaze_point: Optional[np.ndarray] = None,
		ear: Optional[float] = None,
		percent_radius: Optional[float] = None,
	) -> None:
		if percent_radius is not None:
			self.percent_threshold = percent_radius

		self.timestamps.append(float(timestamp))
		self.stimulus_points.append(np.asarray(stimulus_point, dtype=float))
		if gaze_point is None or not np.all(np.isfinite(gaze_point)):
			self.gaze_points.append(np.array([np.nan, np.nan], dtype=float))
		else:
			self.gaze_points.append(np.asarray(gaze_point, dtype=float))

		if ear is None or not np.isfinite(ear):
			self.ear_values.append(np.nan)
		else:
			self.ear_values.append(float(ear))

	def current_metrics(self) -> SessionMetrics:
		return self._build_metrics(live=True)

	def finalize(self) -> SessionMetrics:
		return self._build_metrics(live=False)

	def _build_metrics(self, live: bool = False) -> SessionMetrics:
		if len(self.timestamps) < 2:
			# Not enough samples to compute reliable metrics.
			duration = 0.0
		else:
			duration = float(self.timestamps[-1] - self.timestamps[0])

		if duration <= 0.0 and not live:
			return SessionMetrics.zero()

		gaze = np.asarray(self.gaze_points, dtype=float)
		stimulus = np.asarray(self.stimulus_points, dtype=float)
		timestamps = np.asarray(self.timestamps, dtype=float)
		ear_values = np.asarray(self.ear_values, dtype=float)

		valid_mask = np.isfinite(gaze[:, 0]) & np.isfinite(gaze[:, 1])
		valid_indices = np.where(valid_mask)[0]

		if valid_indices.size < 2:
			blink_rate = self._blink_rate(duration)
			return SessionMetrics(
				session_duration=duration,
				blink_rate=blink_rate,
				valid_samples=int(valid_indices.size),
			)

		gaze_valid = gaze[valid_mask]
		stimulus_valid = stimulus[valid_mask]
		time_valid = timestamps[valid_mask]

		distance = np.linalg.norm(gaze_valid - stimulus_valid, axis=1)
		avg_distance = float(np.mean(distance))
		on_target_mask = distance <= self.percent_threshold
		percent_on_target = float(np.mean(on_target_mask) * 100.0)

		dt_valid = np.diff(time_valid)
		positive_dt = dt_valid[dt_valid > 0.0]
		if positive_dt.size == 0:
			median_dt = 1 / 30.0
		else:
			median_dt = float(np.median(positive_dt))
		dt_valid = np.where(dt_valid <= 0.0, median_dt, dt_valid)

		if dt_valid.size == 0:
			median_dt = 1 / 30.0
		min_samples_fixation = max(1, int(np.ceil(self.min_fixation_duration / max(median_dt, 1e-3))))
		fixation_count = _count_streaks(on_target_mask, min_samples_fixation)

		gaze_velocity = np.linalg.norm(np.diff(gaze_valid, axis=0) / dt_valid[:, None], axis=1)
		saccade_count = int(np.sum(gaze_velocity > self.saccade_velocity_threshold))

		if self.pursuit_gains:
			smooth_gain = float(np.mean(self.pursuit_gains))
		else:
			smooth_gain = 0.0

		stimulus_velocity = np.linalg.norm(np.diff(stimulus_valid, axis=0) / dt_valid[:, None], axis=1)
		valid_velocity_mask = stimulus_velocity > self.smooth_gain_eps

		if valid_velocity_mask.any():
			latency_seconds = np.divide(
				distance[:-1][valid_velocity_mask],
				np.maximum(stimulus_velocity[valid_velocity_mask], self.smooth_gain_eps),
			)
			avg_latency_ms = float(np.mean(latency_seconds) * 1000.0)
		else:
			avg_latency_ms = 0.0

		blink_rate = self._blink_rate(duration)

		return SessionMetrics(
			session_duration=duration,
			total_fixations=int(fixation_count),
			total_saccades=int(saccade_count),
			blink_rate=float(blink_rate),
			avg_percent_on_target=percent_on_target,
			avg_smooth_pursuit_gain=float(smooth_gain),
			avg_latency_ms=avg_latency_ms,
			avg_gaze_distance=avg_distance,
			valid_samples=int(valid_indices.size),
		)

	def add_pursuit_gain(self, value: float) -> None:
		self.pursuit_gains.append(value)

	def update_blink(self, is_blink: bool, timestamp: float) -> None:
		_ = timestamp
		if is_blink and not self.prev_blink_state:
			self.blink_events += 1
		self.prev_blink_state = is_blink

	def _blink_rate(self, duration: float) -> float:
		if duration <= 0.0:
			return 0.0
		duration_minutes = duration / 60.0
		if duration_minutes <= 0.0:
			return 0.0
		return float(self.blink_events / duration_minutes)

