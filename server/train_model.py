import os
import numpy as np
from sklearn.ensemble import IsolationForest
import joblib

def generate_synthetic_human_features(n_samples=1000):
    """Generates synthetic human behavioral vector distributions."""
    np.random.seed(42)
    features = []
    for _ in range(n_samples):
        dwell_mean = np.random.uniform(70, 140)
        dwell_std = np.random.uniform(15, 45)
        dwell_skew = np.random.uniform(0.5, 2.5)  # Natural right tail

        flight_mean = np.random.uniform(100, 250)
        flight_std = np.random.uniform(30, 90)
        flight_kurt = np.random.uniform(1.0, 4.0)
        burst_ratio = np.random.uniform(0.0, 0.05)

        path_efficiency = np.random.uniform(0.35, 0.70)  # Curved human paths
        velocity_mean = np.random.uniform(200, 800)
        velocity_std = np.random.uniform(100, 400)
        accel_std = np.random.uniform(500, 2000)
        jerk_std = np.random.uniform(1000, 5000)
        angular_velocity = np.random.uniform(0.5, 2.0)
        pointer_count = np.random.randint(20, 150)

        vec = [
            dwell_mean, dwell_std, dwell_skew,
            flight_mean, flight_std, flight_kurt, burst_ratio,
            path_efficiency, velocity_mean, velocity_std,
            accel_std, jerk_std, angular_velocity, pointer_count
        ]
        features.append(vec)
    return np.array(features)

def train_and_save_model():
    print("⚡ [TRAINING PIPELINE] Generating synthetic training datasets...")
    human_data = generate_synthetic_human_features(n_samples=2000)

    print("🤖 [TRAINING PIPELINE] Training Unsupervised IsolationForest model...")
    # Train IsolationForest strictly on expected normal human baseline distribution
    model = IsolationForest(
        n_estimators=150,
        contamination=0.03,  # Expect 3% baseline noise
        random_state=42,
        n_jobs=-1
    )
    model.fit(human_data)

    models_dir = os.path.join(os.path.dirname(__file__), "models")
    os.makedirs(models_dir, exist_ok=True)
    model_path = os.path.join(models_dir, "isolation_forest.joblib")

    joblib.dump(model, model_path)
    print(f"✅ [TRAINING COMPLETE] ML Model trained and compiled to: {model_path}")

if __name__ == "__main__":
    train_and_save_model()