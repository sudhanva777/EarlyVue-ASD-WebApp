"""Gaze smoothing utilities used by the manual eye tracker."""

from __future__ import annotations

import numpy as np


class GazeSmoother:
	"""Simple exponential moving average smoother."""

	def __init__(self, method: str = "ema", alpha: float = 0.25):
		self.method = method
		self.alpha = alpha
		self.prev: np.ndarray | None = None

	def smooth(self, point: tuple[float, float]) -> tuple[float, float]:
		if self.prev is None:
			self.prev = np.array(point, dtype=float)
			return point
		new_point = self.alpha * np.array(point, dtype=float) + (1 - self.alpha) * self.prev
		self.prev = new_point
		return tuple(new_point.tolist())

