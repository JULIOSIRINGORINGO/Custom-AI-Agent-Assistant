"""
ml_engine.py — Arunika Machine Learning Engine v4.0
====================================================
Core AI/ML engine that coordinates:
1. Adaptive Brand Predictor (learns from corrections)
2. Smart Confidence Calculator (multi-factor scoring)
3. Learning Metrics Tracker (tracks accuracy over time)
"""

import math
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any
from collections import defaultdict


class AdaptiveBrandPredictor:
    """
    Learns brand preferences from user corrections and order history.
    Uses weighted frequency analysis with recency bias.
    """

    def __init__(self):
        # (product_type, color) -> {brand: weighted_score}
        self.brand_scores: Dict[Tuple[str, str], Dict[str, float]] = defaultdict(lambda: defaultdict(float))
        # color -> {brand: weighted_score}
        self.color_brand_scores: Dict[str, Dict[str, float]] = defaultdict(lambda: defaultdict(float))
        # product_type -> {brand: weighted_score}
        self.type_brand_scores: Dict[str, Dict[str, float]] = defaultdict(lambda: defaultdict(float))
        # Global brand scores
        self.global_brand_scores: Dict[str, float] = defaultdict(float)
        # Correction patterns: tracks what was wrong and what was correct
        self.correction_patterns: List[Dict[str, Any]] = []

    def learn_from_history(self, brand_histories: list):
        """Load learning data from BrandHistory records."""
        for hist in brand_histories:
            brand = hist.brand_name
            product_type = hist.product_type or "BAJU"
            color = hist.color or "BLACK"
            count = hist.usage_count

            self.brand_scores[(product_type, color)][brand] += count
            self.color_brand_scores[color][brand] += count * 0.8
            self.type_brand_scores[product_type][brand] += count * 0.6
            self.global_brand_scores[brand] += count * 0.4

    def learn_from_corrections(self, corrections: list):
        """Learn from CorrectionFeedback records — these carry extra weight."""
        for corr in corrections:
            if corr.corrected_brand:
                # Boost corrected brand heavily (user explicitly chose this)
                self.global_brand_scores[corr.corrected_brand] += 3.0

                if corr.previous_brand and corr.previous_brand != corr.corrected_brand:
                    # Penalize wrong predictions slightly
                    self.global_brand_scores[corr.previous_brand] -= 0.5

                self.correction_patterns.append({
                    "previous": corr.previous_brand,
                    "corrected": corr.corrected_brand,
                    "color": corr.corrected_color or corr.previous_color,
                    "timestamp": corr.created_at.isoformat() if corr.created_at else None
                })

    def predict(self, product_type: Optional[str], color: Optional[str]) -> Tuple[str, float]:
        """
        Predict best brand for given product_type and color.
        Returns (brand_name, confidence).
        """
        candidates: Dict[str, float] = defaultdict(float)

        # Priority 1: Exact match (product_type + color)
        if product_type and color:
            key = (product_type, color)
            if key in self.brand_scores:
                for brand, score in self.brand_scores[key].items():
                    candidates[brand] += score * 3.0  # Highest weight

        # Priority 2: Color match
        if color and color in self.color_brand_scores:
            for brand, score in self.color_brand_scores[color].items():
                candidates[brand] += score * 2.0

        # Priority 3: Product type match
        if product_type and product_type in self.type_brand_scores:
            for brand, score in self.type_brand_scores[product_type].items():
                candidates[brand] += score * 1.5

        # Priority 4: Global popularity
        for brand, score in self.global_brand_scores.items():
            candidates[brand] += score

        if not candidates:
            return "NSA PREMIUM", 0.60

        # Sort by score and return top
        sorted_candidates = sorted(candidates.items(), key=lambda x: x[1], reverse=True)
        top_brand, top_score = sorted_candidates[0]

        # Calculate confidence based on score distribution
        total_score = sum(s for _, s in sorted_candidates)
        if total_score > 0:
            confidence = min(0.95, 0.60 + (top_score / total_score) * 0.35)
        else:
            confidence = 0.60

        return top_brand, round(confidence, 2)

    def get_top_brands(self, product_type: Optional[str], color: Optional[str], limit: int = 3) -> List[Dict[str, Any]]:
        """Get top N brand suggestions with scores."""
        candidates: Dict[str, float] = defaultdict(float)

        if product_type and color:
            key = (product_type, color)
            if key in self.brand_scores:
                for brand, score in self.brand_scores[key].items():
                    candidates[brand] += score * 3.0

        if color and color in self.color_brand_scores:
            for brand, score in self.color_brand_scores[color].items():
                candidates[brand] += score * 2.0

        if product_type and product_type in self.type_brand_scores:
            for brand, score in self.type_brand_scores[product_type].items():
                candidates[brand] += score * 1.5

        for brand, score in self.global_brand_scores.items():
            candidates[brand] += score

        # Fallback defaults
        defaults = {"NSA PREMIUM": 1.0, "GILDAN SOFTSTYLE": 0.8, "NEW STATES APPAREL": 0.6}
        for brand, score in defaults.items():
            if brand not in candidates:
                candidates[brand] = score

        sorted_candidates = sorted(candidates.items(), key=lambda x: x[1], reverse=True)[:limit]
        total = sum(s for _, s in sorted_candidates) or 1

        return [
            {
                "brand": brand,
                "score": round(score / total * 100, 1),
                "source": "learned" if score > defaults.get(brand, 0) else "default"
            }
            for brand, score in sorted_candidates
        ]


class SmartConfidenceCalculator:
    """
    Multi-factor confidence scoring system.
    Combines parser quality, classifier probability, and historical accuracy.
    """

    def __init__(self):
        self.correction_rate: float = 0.0  # How often predictions are corrected
        self.total_predictions: int = 0
        self.total_corrections: int = 0

    def update_stats(self, total_predictions: int, total_corrections: int):
        """Update correction rate stats."""
        self.total_predictions = total_predictions
        self.total_corrections = total_corrections
        if total_predictions > 0:
            self.correction_rate = total_corrections / total_predictions
        else:
            self.correction_rate = 0.0

    def calculate(
        self,
        parser_has_brand: bool,
        parser_has_color: bool,
        parser_has_sizes: bool,
        classifier_confidence: float,
        brand_confidence: float,
        brand_source: str
    ) -> Dict[str, Any]:
        """
        Calculate overall ML confidence with breakdown.
        Returns dict with overall score and per-component breakdown.
        """
        # Component scores (0-1 scale)
        parser_score = 0.0
        if parser_has_sizes:
            parser_score += 0.5
        if parser_has_color:
            parser_score += 0.25
        if parser_has_brand:
            parser_score += 0.25

        classifier_score = classifier_confidence

        brand_score = brand_confidence
        if brand_source == "detected":
            brand_score = min(1.0, brand_score + 0.1)
        elif brand_source == "user_confirmed":
            brand_score = 1.0

        # Correction penalty (if system is frequently wrong, lower confidence)
        correction_penalty = self.correction_rate * 0.15

        # Weighted overall score
        overall = (
            parser_score * 0.35 +
            classifier_score * 0.25 +
            brand_score * 0.30 -
            correction_penalty
        ) * 0.10  # historical accuracy factor
        # Normalize
        overall = (
            parser_score * 0.35 +
            classifier_score * 0.25 +
            brand_score * 0.30 +
            (1 - self.correction_rate) * 0.10
        )
        overall = max(0.10, min(0.99, overall))

        return {
            "overall": round(overall, 2),
            "parser": round(parser_score, 2),
            "classifier": round(classifier_score, 2),
            "brand": round(brand_score, 2),
            "accuracy_factor": round(1 - self.correction_rate, 2),
            "level": self._get_level(overall)
        }

    def _get_level(self, score: float) -> str:
        if score >= 0.85:
            return "high"
        elif score >= 0.65:
            return "medium"
        else:
            return "low"


class LearningMetricsTracker:
    """
    Tracks ML model accuracy and improvement over time.
    Provides analytics data for AI Insights dashboard.
    """

    def __init__(self):
        self.total_predictions: int = 0
        self.total_corrections: int = 0
        self.correct_predictions: int = 0
        self.accuracy_history: List[Dict[str, Any]] = []
        self.brand_accuracy: Dict[str, Dict[str, int]] = defaultdict(
            lambda: {"correct": 0, "corrected": 0}
        )
        self.daily_stats: Dict[str, Dict[str, int]] = defaultdict(
            lambda: {"predictions": 0, "corrections": 0}
        )

    def load_from_db(self, db_session):
        """Load metrics from database records."""
        from models import CanvasOutput, CorrectionFeedback

        # Count total predictions
        self.total_predictions = db_session.query(CanvasOutput).count()

        # Count corrections
        self.total_corrections = db_session.query(CorrectionFeedback).count()

        # Correct predictions = total - corrections
        self.correct_predictions = max(0, self.total_predictions - self.total_corrections)

        # Load brand accuracy
        corrections = db_session.query(CorrectionFeedback).all()
        for corr in corrections:
            if corr.previous_brand:
                self.brand_accuracy[corr.previous_brand]["corrected"] += 1
            if corr.corrected_brand:
                self.brand_accuracy[corr.corrected_brand]["correct"] += 1

        # Load daily stats
        canvases = db_session.query(CanvasOutput).all()
        for c in canvases:
            if c.created_at:
                day_key = c.created_at.strftime("%Y-%m-%d")
                self.daily_stats[day_key]["predictions"] += 1

        for corr in corrections:
            if corr.created_at:
                day_key = corr.created_at.strftime("%Y-%m-%d")
                self.daily_stats[day_key]["corrections"] += 1

    def record_prediction(self):
        """Record a new prediction."""
        self.total_predictions += 1
        today = datetime.utcnow().strftime("%Y-%m-%d")
        self.daily_stats[today]["predictions"] += 1

    def record_correction(self, previous_brand: str = None, corrected_brand: str = None):
        """Record a correction."""
        self.total_corrections += 1
        self.correct_predictions = max(0, self.total_predictions - self.total_corrections)

        today = datetime.utcnow().strftime("%Y-%m-%d")
        self.daily_stats[today]["corrections"] += 1

        if previous_brand:
            self.brand_accuracy[previous_brand]["corrected"] += 1
        if corrected_brand:
            self.brand_accuracy[corrected_brand]["correct"] += 1

    @property
    def accuracy_rate(self) -> float:
        if self.total_predictions == 0:
            return 1.0
        return round(self.correct_predictions / self.total_predictions, 4)

    @property
    def accuracy_percentage(self) -> float:
        return round(self.accuracy_rate * 100, 1)

    def get_learning_curve(self, days: int = 14) -> List[Dict[str, Any]]:
        """Get accuracy over last N days for chart rendering."""
        curve = []
        today = datetime.utcnow()
        for i in range(days - 1, -1, -1):
            day = (today - timedelta(days=i)).strftime("%Y-%m-%d")
            stats = self.daily_stats.get(day, {"predictions": 0, "corrections": 0})
            preds = stats["predictions"]
            corrs = stats["corrections"]
            acc = round(((preds - corrs) / preds * 100), 1) if preds > 0 else None
            curve.append({
                "date": day,
                "predictions": preds,
                "corrections": corrs,
                "accuracy": acc
            })
        return curve

    def get_brand_accuracy_breakdown(self) -> List[Dict[str, Any]]:
        """Get per-brand accuracy for the dashboard."""
        result = []
        for brand, stats in sorted(self.brand_accuracy.items()):
            total = stats["correct"] + stats["corrected"]
            if total > 0:
                acc = round(stats["correct"] / total * 100, 1)
            else:
                acc = 100.0
            result.append({
                "brand": brand,
                "correct": stats["correct"],
                "corrected": stats["corrected"],
                "accuracy": acc
            })
        return result

    def get_summary(self) -> Dict[str, Any]:
        """Full summary for AI Insights panel."""
        return {
            "total_predictions": self.total_predictions,
            "total_corrections": self.total_corrections,
            "correct_predictions": self.correct_predictions,
            "accuracy_percentage": self.accuracy_percentage,
            "learning_curve": self.get_learning_curve(),
            "brand_accuracy": self.get_brand_accuracy_breakdown(),
            "status": self._get_status_message()
        }

    def _get_status_message(self) -> str:
        if self.total_predictions == 0:
            return "Menunggu data pertama untuk mulai belajar..."
        elif self.accuracy_percentage >= 90:
            return f"Performa sangat baik! Akurasi {self.accuracy_percentage}%"
        elif self.accuracy_percentage >= 75:
            return f"Sedang belajar aktif. Akurasi saat ini {self.accuracy_percentage}%"
        elif self.accuracy_percentage >= 50:
            return f"Masih tahap awal pembelajaran. Akurasi {self.accuracy_percentage}%"
        else:
            return f"Butuh lebih banyak data untuk meningkatkan akurasi ({self.accuracy_percentage}%)"


class MLEngine:
    """
    Singleton ML Engine that coordinates all ML components.
    This is the main entry point for all AI/ML operations.
    """

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True

        self.brand_predictor = AdaptiveBrandPredictor()
        self.confidence_calculator = SmartConfidenceCalculator()
        self.metrics_tracker = LearningMetricsTracker()
        self._last_trained = None

    def initialize(self, db_session):
        """Initialize ML engine with data from database."""
        from models import BrandHistory, CorrectionFeedback

        # Load brand history for predictor
        histories = db_session.query(BrandHistory).all()
        self.brand_predictor.learn_from_history(histories)

        # Load corrections for adaptive learning
        corrections = db_session.query(CorrectionFeedback).all()
        self.brand_predictor.learn_from_corrections(corrections)

        # Load metrics
        self.metrics_tracker.load_from_db(db_session)

        # Update confidence calculator stats
        self.confidence_calculator.update_stats(
            self.metrics_tracker.total_predictions,
            self.metrics_tracker.total_corrections
        )

        self._last_trained = datetime.utcnow()

    def predict_brand(self, product_type: str, color: str) -> Tuple[str, float]:
        """Predict brand using adaptive predictor."""
        return self.brand_predictor.predict(product_type, color)

    def get_top_brands(self, product_type: str, color: str, limit: int = 3) -> List[Dict]:
        """Get top brand suggestions with ML scores."""
        return self.brand_predictor.get_top_brands(product_type, color, limit)

    def calculate_confidence(
        self,
        parser_has_brand: bool,
        parser_has_color: bool,
        parser_has_sizes: bool,
        classifier_confidence: float,
        brand_confidence: float,
        brand_source: str
    ) -> Dict[str, Any]:
        """Calculate multi-factor confidence score."""
        return self.confidence_calculator.calculate(
            parser_has_brand, parser_has_color, parser_has_sizes,
            classifier_confidence, brand_confidence, brand_source
        )

    def record_prediction(self):
        """Track a new prediction."""
        self.metrics_tracker.record_prediction()

    def record_correction(self, db_session, previous_brand: str = None, corrected_brand: str = None):
        """Record and learn from a correction."""
        self.metrics_tracker.record_correction(previous_brand, corrected_brand)

        # Re-initialize to learn from the latest correction
        self.initialize(db_session)

    def get_ml_stats(self) -> Dict[str, Any]:
        """Get full ML statistics for the AI Insights dashboard."""
        stats = self.metrics_tracker.get_summary()
        stats["last_trained"] = self._last_trained.isoformat() if self._last_trained else None
        stats["engine_version"] = "4.0"
        return stats

    def generate_learning_feedback(self, previous_brand: str, corrected_brand: str) -> str:
        """Generate human-readable learning feedback after a correction."""
        if previous_brand and corrected_brand and previous_brand != corrected_brand:
            return (
                f"✅ Terima kasih atas koreksinya! Saya sudah belajar bahwa merek yang benar adalah "
                f"**{corrected_brand}** (bukan {previous_brand})."
            )
        elif corrected_brand:
            return (
                f"✅ Koreksi tersimpan dan dipelajari! Merek **{corrected_brand}** sudah dicatat."
            )
        else:
            return f"✅ Koreksi tersimpan."

    def generate_ai_insight(self, product_type: str, color: str, brand: str, db_session=None, user_id=None) -> Optional[str]:
        """Generate contextual AI insight about the current prediction."""
        # Prefer per-user count if db_session is available
        if db_session is not None:
            from models import CanvasOutput, Session as DbSession
            try:
                if user_id is not None:
                    user_preds = (
                        db_session.query(CanvasOutput)
                        .join(DbSession, CanvasOutput.session_id == DbSession.id)
                        .filter(DbSession.user_id == user_id)
                        .count()
                    )
                else:
                    # Guest: count only canvases with no user (guest sessions)
                    user_preds = (
                        db_session.query(CanvasOutput)
                        .join(DbSession, CanvasOutput.session_id == DbSession.id)
                        .filter(DbSession.user_id.is_(None))
                        .count()
                    )
                total_preds = user_preds
            except Exception:
                total_preds = self.metrics_tracker.total_predictions
        else:
            total_preds = self.metrics_tracker.total_predictions

        if total_preds == 0:
            return "Ini adalah prediksi pertama saya untuk Anda. Saya akan terus belajar dari setiap interaksi baru Anda!"

        # Get brand popularity
        top_brands = self.brand_predictor.get_top_brands(product_type, color, 1)
        if top_brands and top_brands[0]["brand"] == brand:
            popularity = top_brands[0]["score"]
            return (
                f"Berdasarkan analisis {total_preds} riwayat pesanan Anda, "
                f"merek **{brand}** adalah pilihan terpopuler ({popularity}%) "
                f"untuk pakaian warna {color}."
            )

        return (
            f"Saya telah mempelajari {total_preds} riwayat pesanan garment Anda "
            f"untuk mengoptimalkan akurasi pencatatan berikutnya."
        )

