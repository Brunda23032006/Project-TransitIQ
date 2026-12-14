"""Comment -> category classification, plus the training routine for the model.

Three tiers, tried in order:

    1. the trained TF-IDF + Logistic Regression model, if AI is enabled, the
       model file exists, and the winning probability clears AI_MIN_CONFIDENCE
    2. the keyword rules in category_mapping.py
    3. "Other"

Every public function here swallows its own errors and falls through to the
next tier. Classifying a comment must never be the reason a passenger cannot
submit feedback.

Training:

    python -m app.ai.classifier --train [--test-size 0.25] [--no-save]

Character n-grams (3-5) rather than word tokens: on 360 short comments a word
vocabulary is too sparse, and "crowd", "crowded" and "overcrowding" share the
same character runs where a word vectoriser sees three unrelated features.
The accuracy printed is measured on a stratified hold-out split of the
hand-written corpus in data/processed/training_comments.csv, so it describes
how separable the six categories are on that data - not accuracy on real
passenger comments, which use vocabulary the corpus has never seen.
"""

import argparse
import threading
from dataclasses import dataclass
from pathlib import Path

from app.ai.category_mapping import classify_by_rules
from app.core.config import REPO_ROOT, settings
from app.core.logging import get_logger
from app.models.feedback import ClassificationSource, FeedbackCategory

logger = get_logger(__name__)

TRAINING_DATA_PATH = Path(REPO_ROOT) / "data" / "processed" / "training_comments.csv"
RANDOM_SEED = 42

_model = None
_model_load_attempted = False
_lock = threading.Lock()


# ---------------------------------------------------------------------------
# Classification
# ---------------------------------------------------------------------------


@dataclass
class ClassificationResult:
    category: FeedbackCategory
    source: ClassificationSource
    confidence: float | None = None

    def as_dict(self) -> dict:
        return {
            "category": self.category.value,
            "label": self.category.label,
            "source": self.source.value,
            "confidence": self.confidence,
        }


def _load_model():
    """Load the joblib pipeline once. Returns None if unavailable."""
    global _model, _model_load_attempted
    with _lock:
        if _model_load_attempted:
            return _model
        _model_load_attempted = True

        path = Path(settings.AI_MODEL_PATH)
        if not path.exists():
            logger.warning(
                "AI model not found at %s - falling back to keyword rules. "
                "Run: python -m app.ai.classifier --train",
                path,
            )
            return None
        try:
            import joblib

            _model = joblib.load(path)
            logger.info("Loaded comment classifier from %s", path)
        except Exception:
            logger.exception("Failed to load AI model - falling back to keyword rules")
            _model = None
        return _model


def reset_model_cache() -> None:
    """Forget the cached model so the next call reloads it. Used after training."""
    global _model, _model_load_attempted
    with _lock:
        _model = None
        _model_load_attempted = False


def model_is_available() -> bool:
    return _load_model() is not None


def _classify_with_model(comment: str) -> ClassificationResult | None:
    model = _load_model()
    if model is None:
        return None
    try:
        probabilities = model.predict_proba([comment])[0]
        best_index = probabilities.argmax()
        confidence = float(probabilities[best_index])
        if confidence < settings.AI_MIN_CONFIDENCE:
            logger.debug("Model confidence %.3f below threshold - deferring", confidence)
            return None
        return ClassificationResult(
            category=FeedbackCategory(model.classes_[best_index]),
            source=ClassificationSource.MODEL,
            confidence=round(confidence, 4),
        )
    except Exception:
        logger.exception("Model prediction failed - falling back to keyword rules")
        return None


def classify_comment(comment: str | None) -> ClassificationResult:
    """Classify a free-text comment. Always returns a result, never raises."""
    if not comment or not comment.strip():
        return ClassificationResult(FeedbackCategory.OTHER, ClassificationSource.RULES)

    if settings.AI_ENABLED:
        result = _classify_with_model(comment)
        if result is not None:
            return result

    rule_category = classify_by_rules(comment)
    if rule_category is not None:
        return ClassificationResult(rule_category, ClassificationSource.RULES)

    return ClassificationResult(FeedbackCategory.OTHER, ClassificationSource.RULES)


def classifier_status() -> dict:
    """Reported by GET /ai/status so the UI can show what is actually running."""
    available = model_is_available()
    return {
        "ai_enabled": settings.AI_ENABLED,
        "model_available": available,
        "model_path": settings.AI_MODEL_PATH,
        "min_confidence": settings.AI_MIN_CONFIDENCE,
        "active_strategy": "model" if (settings.AI_ENABLED and available) else "keyword_rules",
    }


# ---------------------------------------------------------------------------
# Training
# ---------------------------------------------------------------------------


def build_pipeline():
    # Imported here so the API can serve feedback with scikit-learn absent;
    # only training and model inference need it.
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import Pipeline

    return Pipeline(
        [
            (
                "tfidf",
                TfidfVectorizer(
                    analyzer="char_wb",
                    lowercase=True,
                    ngram_range=(3, 5),
                    min_df=1,
                    sublinear_tf=True,
                    strip_accents="unicode",
                ),
            ),
            (
                "clf",
                LogisticRegression(
                    max_iter=1000,
                    C=5.0,
                    class_weight="balanced",
                    random_state=RANDOM_SEED,
                ),
            ),
        ]
    )


def load_training_data():
    import pandas as pd

    if not TRAINING_DATA_PATH.exists():
        raise FileNotFoundError(f"training data not found at {TRAINING_DATA_PATH}")
    frame = pd.read_csv(TRAINING_DATA_PATH)
    missing = {"comment", "category"} - set(frame.columns)
    if missing:
        raise ValueError(f"training data is missing columns: {sorted(missing)}")
    return frame.dropna(subset=["comment", "category"])


def train(test_size: float = 0.25, save: bool = True) -> dict:
    from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
    from sklearn.model_selection import cross_val_score, train_test_split

    frame = load_training_data()
    comments = frame["comment"].astype(str)
    labels = frame["category"].astype(str)

    x_train, x_test, y_train, y_test = train_test_split(
        comments,
        labels,
        test_size=test_size,
        random_state=RANDOM_SEED,
        stratify=labels,
    )

    pipeline = build_pipeline()
    pipeline.fit(x_train, y_train)

    predictions = pipeline.predict(x_test)
    holdout_accuracy = accuracy_score(y_test, predictions)

    # 5-fold CV over the whole corpus gives a less split-dependent number than
    # a single hold-out on a few hundred rows.
    cv_scores = cross_val_score(build_pipeline(), comments, labels, cv=5)

    print(f"Training rows: {len(x_train)}   Hold-out rows: {len(x_test)}")
    print(f"Hold-out accuracy: {holdout_accuracy:.3f}")
    print(f"5-fold CV accuracy: {cv_scores.mean():.3f} (+/- {cv_scores.std():.3f})")
    print()
    print(classification_report(y_test, predictions, zero_division=0))
    print("Confusion matrix (rows = actual, cols = predicted)")
    print(f"labels: {sorted(labels.unique())}")
    print(confusion_matrix(y_test, predictions, labels=sorted(labels.unique())))

    if save:
        import joblib

        # Refit on the full corpus before saving: the hold-out existed to
        # measure the model, not to be thrown away from the shipped one.
        final = build_pipeline()
        final.fit(comments, labels)

        model_path = Path(settings.AI_MODEL_PATH)
        model_path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(final, model_path)
        reset_model_cache()
        print(f"\nSaved model to {model_path}")

    return {
        "holdout_accuracy": round(float(holdout_accuracy), 4),
        "cv_accuracy_mean": round(float(cv_scores.mean()), 4),
        "cv_accuracy_std": round(float(cv_scores.std()), 4),
        "training_rows": int(len(x_train)),
        "holdout_rows": int(len(x_test)),
        "total_rows": int(len(frame)),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Train or inspect the feedback comment classifier")
    parser.add_argument("--train", action="store_true", help="train the model from the corpus")
    parser.add_argument("--test-size", type=float, default=0.25)
    parser.add_argument("--no-save", action="store_true", help="evaluate without writing the model")
    args = parser.parse_args()

    if args.train:
        train(test_size=args.test_size, save=not args.no_save)
    else:
        for key, value in classifier_status().items():
            print(f"{key}: {value}")
        print("\nRun with --train to (re)build the model.")


if __name__ == "__main__":
    main()
