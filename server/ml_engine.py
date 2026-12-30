import numpy as np
from typing import List, Dict, Any, Tuple

class AdaptiveBiometricEngine:
    """
    Online Incremental Machine Learning Engine for Behavioral Biometrics.
    Uses Welford's multi-variable algorithm and dynamic ridge regularization.
    Zero hardcoded user vectors.
    """
    def __init__(self, calibration_threshold: int = 3, sigma_cutoff: float = 2.8):
        self.calibration_threshold = calibration_threshold
        self.sigma_cutoff = sigma_cutoff
        # Physical variance floor (degrees and milliseconds) to prevent matrix singularity
        self.min_variance = np.array([16.0, 16.0, 400.0, 225.0, 400.0, 225.0])

    def initialize_blank_profile(self, first_vector: List[float]) -> Dict[str, Any]:
        """ Initializes a clean profile dynamically from the user's very first live transaction """
        v = np.array(first_vector, dtype=float)
        return {
            "mean": v.tolist(),
            "cov": np.diag(self.min_variance).tolist(),
            "sample_count": 1,
            "is_calibrated": False,
            "history": [v.tolist()]
        }

    def _update_running_stats(self, profile: Dict[str, Any], vector: np.ndarray, weight: float = 1.0):
        """
        Online Incremental Update using streaming sample statistics.
        Adapts the learned center (mean) and spread (covariance) dynamically.
        """
        count = profile["sample_count"]
        mean = np.array(profile["mean"], dtype=float)
        cov = np.array(profile["cov"], dtype=float)

        new_count = count + 1
        # Streaming mean delta
        delta = vector - mean
        new_mean = mean + (delta * (weight / new_count))
        delta2 = vector - new_mean

        # Incremental outer product covariance update
        cov_update = np.outer(delta, delta2) * weight
        new_cov = ((count - 1) * cov + cov_update) / max(1, (new_count - 1))

        # Enforce minimum physical variance boundary
        for i in range(6):
            if new_cov[i, i] < self.min_variance[i]:
                new_cov[i, i] = self.min_variance[i]

        profile["sample_count"] = new_count
        profile["mean"] = new_mean.tolist()
        profile["cov"] = new_cov.tolist()
        profile["is_calibrated"] = new_count >= self.calibration_threshold

    def evaluate_and_update(self, profile: Dict[str, Any], raw_vector: List[float]) -> Tuple[str, float, float]:
        """
        Evaluates incoming vector against dynamically learned distribution.
        """
        x = np.array(raw_vector, dtype=float)
        mean = np.array(profile["mean"], dtype=float)
        cov = np.array(profile["cov"], dtype=float)
        count = profile["sample_count"]

        # Phase 1: Still learning the baseline
        if count < self.calibration_threshold:
            self._update_running_stats(profile, x, weight=1.0)
            return "ALLOW", 100.0, 0.0

        # Phase 2: Compute Regularized Mahalanobis Distance
        diff = x - mean
        # Add ridge regularization lambda*I to guarantee clean invertibility
        regularized_cov = cov + np.eye(6) * 1.5
        
        try:
            inv_cov = np.linalg.pinv(regularized_cov)
            dm_sq = float(np.dot(np.dot(diff, inv_cov), diff.T))
            dm = float(np.sqrt(max(0.0, dm_sq)))
        except Exception:
            dm = 1.0

        # Bound DM to reasonable mathematical scale (0.0 to 10.0)
        dm = round(min(dm, 10.0), 2)

        # Compute Biometric Confidence Percentage
        confidence = float(np.clip(100.0 * np.exp(-0.5 * (dm / self.sigma_cutoff) ** 2), 5.0, 99.5))
        confidence = round(confidence, 1)

        # Decide Verdict
        if dm <= self.sigma_cutoff:
            verdict = "ALLOW"
            # Self-learning: continuously incorporate authentic usage into profile
            self._update_running_stats(profile, x, weight=0.15)
        else:
            verdict = "STEP_UP_IRIS"

        return verdict, confidence, dm

    def incorporate_verified_session(self, profile: Dict[str, Any], raw_vector: List[float]):
        """
        Called when an anomalous session completes facial iris validation.
        Expands the profile to learn this new legitimate grip style.
        """
        x = np.array(raw_vector, dtype=float)
        self._update_running_stats(profile, x, weight=0.4)


biometric_engine = AdaptiveBiometricEngine()