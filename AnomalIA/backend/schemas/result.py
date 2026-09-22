import numpy as np

class Result:
    def __init__(self, name: str, isAnomaly: bool, confidence: float, heatmap: np.array = None):
        self._name = name
        self._isAnomaly = isAnomaly
        self._confidence = confidence
        self._heatmap = heatmap

    def get_name(self):
        return self._name

    def get_is_anomaly(self):
        return self._isAnomaly

    def get_confidence(self):
        return self._confidence

    def get_heatmap(self):
        return self._heatmap

    def str(self):
        return f"Result(name='{self._name}', isAnomaly={self._isAnomaly}, confidence={self._confidence:.2f})"