"""Optional: install mlflow, then run python -m labs.track from project root."""
import mlflow
from sklearn.metrics import average_precision_score, brier_score_loss

from src.ml.cutoff_risk import estimator

model, features, y = estimator()
p = model.predict_proba(features)[:, 1]
mlflow.set_experiment("sugar-load-cutoff")
with mlflow.start_run():
    mlflow.log_params({"seed": 17, "train_cases": 640, "holdout_cases": len(y)})
    mlflow.log_metrics({"average_precision": average_precision_score(y, p),
                        "brier": brier_score_loss(y, p), "prevalence": y.mean()})
