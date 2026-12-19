"""
VitalOptima Unified NLP Intent Classifier, Slot Schema Validator & SQL Safety Guard
Provides:
1. Offline-safe TF-IDF + LogisticRegression intent classifier trained on curated hospital queries.
2. Strict schema validation (WhatIfParameters) for LLM and regex parameter extraction.
3. Read-only SQL AST/statement validator (validate_readonly_sql) for NL2SQL execution safety.
"""
from __future__ import annotations

import logging
import re
import uuid
from dataclasses import dataclass
from typing import Dict, Any, Tuple, List, Optional, Set
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression


# =============================================================================
# 0. Structured NLP Logging & Safe API Key Validation
# =============================================================================

_NLP_LOGGER: Optional[logging.Logger] = None


def get_nlp_logger() -> logging.Logger:
    """Returns a configured structured logger for VitalOptima NLP pipelines (zero PII/secrets)."""
    global _NLP_LOGGER
    if _NLP_LOGGER is None:
        logger = logging.getLogger("vitaloptima.nlp")
        if not logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter(
                "%(asctime)s [%(levelname)s] [%(name)s] %(message)s",
                datefmt="%Y-%m-%d %H:%M:%S",
            )
            handler.setFormatter(formatter)
            logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
        _NLP_LOGGER = logger
    return _NLP_LOGGER


def new_request_id() -> str:
    """Generates a short correlation ID for tracing an NLP request lifecycle."""
    return uuid.uuid4().hex[:10]


def is_valid_llm_key(api_key: Optional[str]) -> bool:
    """
    Validates that an API key is a genuine provider key prefix (xai-, AIza, sk-)
    and not a placeholder, UUID, or dummy string.
    """
    if not api_key or not isinstance(api_key, str):
        return False
    k = api_key.strip()
    if len(k) <= 10:
        return False
    low = k.lower()
    if low.startswith("your_") or low.startswith("dummy_") or low.startswith("test_"):
        return False
    return k.startswith("xai-") or k.startswith("AIza") or k.startswith("sk-")


# =============================================================================
# 1. Read-Only SQL Safety Validator (NL2SQL Guardrail)
# =============================================================================

ALLOWED_SQL_TABLES: Set[str] = {
    "hospital_census_daily",
    "hospital_daily_data",
    "department_resources",
    "hospital_resources",
    "staffing_roster",
    "staff_availability",
    "inventory_supplies",
    "medical_inventory",
    "blood_bank_inventory",
    "system_alerts",
    "decision_log",
    "scenarios",
    "scenario_simulations",
    "patient_admissions",
    "demand_forecast_hourly",
}

_FORBIDDEN_SQL_KEYWORDS = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|REPLACE|ATTACH|DETACH|PRAGMA|GRANT|REVOKE|EXEC|EXECUTE|VACUUM|COPY|INTO\s+OUTFILE)\b",
    re.IGNORECASE,
)


def validate_readonly_sql(sql: str) -> Tuple[bool, str]:
    """
    Validates that a generated SQL query is strictly a single read-only SELECT/WITH
    statement referencing only allowlisted hospital operational tables.
    Returns (is_safe, reason).
    """
    if not sql or not isinstance(sql, str):
        return False, "Empty SQL query."

    # Strip SQL comments
    cleaned = re.sub(r"--[^\n]*", " ", sql)
    cleaned = re.sub(r"/\*[\s\S]*?\*/", " ", cleaned).strip()
    if not cleaned:
        return False, "Empty SQL after comment removal."

    # Strip trailing semicolon and reject multiple statements
    no_trailing = cleaned.rstrip(";").strip()
    # Remove single-quoted string literals before checking for semicolons or keywords
    without_strings = re.sub(r"'(?:''|[^'])*'", "''", no_trailing)
    if ";" in without_strings:
        return False, "Multiple SQL statements are not permitted."

    upper_head = without_strings.lstrip().upper()
    if not (upper_head.startswith("SELECT ") or upper_head.startswith("WITH ")):
        return False, "Only read-only SELECT or WITH queries are permitted."

    bad_kw = _FORBIDDEN_SQL_KEYWORDS.search(without_strings)
    if bad_kw:
        return False, f"Forbidden SQL keyword detected: {bad_kw.group(1).upper()}"

    # Extract CTE names defined in WITH clauses so they are not flagged as unknown tables
    cte_names = {
        m.group(1).lower()
        for m in re.finditer(r"(?:WITH|,)\s*([a-zA-Z_][a-zA-Z0-9_]*)\s+AS\s*\(", without_strings, re.IGNORECASE)
    }

    # Verify FROM / JOIN table identifiers against allowlist
    referenced_tables = [
        m.group(1).lower()
        for m in re.finditer(r"\b(?:FROM|JOIN)\s+([a-zA-Z_][a-zA-Z0-9_]*)", without_strings, re.IGNORECASE)
    ]
    for tbl in referenced_tables:
        if tbl not in ALLOWED_SQL_TABLES and tbl not in cte_names:
            return False, f"Table '{tbl}' is not in the hospital analytics allowlist."

    return True, "OK"


# =============================================================================
# 2. Structured Parameter Validation (What-If Simulation Slots)
# =============================================================================

@dataclass(frozen=True)
class WhatIfParameters:
    """Validated, bounded parameters for hospital crisis simulation."""
    surge: float = 0.0
    icu_outage: float = 0.0
    staff_loss: float = 0.0
    matched_intent: str = "overview"

    @classmethod
    def validate(
        cls,
        surge: Any = 0.0,
        icu_outage: Any = 0.0,
        staff_loss: Any = 0.0,
        matched_intent: str = "overview",
    ) -> "WhatIfParameters":
        valid_intents = {"staffing", "mitigations", "vulnerability", "icu", "emergency", "beds", "overview"}
        intent_clean = matched_intent if matched_intent in valid_intents else "overview"

        def _clamp(val: Any, lo: float, hi: float) -> float:
            try:
                num = float(val)
            except (TypeError, ValueError):
                return lo
            if num != num:  # NaN guard
                return lo
            return max(lo, min(hi, round(num, 1)))

        return cls(
            surge=_clamp(surge, 0.0, 150.0),
            icu_outage=_clamp(icu_outage, 0.0, 100.0),
            staff_loss=_clamp(staff_loss, 0.0, 60.0),
            matched_intent=intent_clean,
        )

    def to_int_dict(self) -> Dict[str, int]:
        return {
            "surge": int(round(self.surge)),
            "icu_outage": int(round(self.icu_outage)),
            "staff_loss": int(round(self.staff_loss)),
        }


# =============================================================================
# 3. Offline TF-IDF + LogisticRegression Hospital Intent Classifier
# =============================================================================

_INTENT_TRAINING_SAMPLES: List[Tuple[str, str]] = [
    # blood_bank
    ("How much blood is available in our blood bank reserves?", "blood_bank"),
    ("Show O negative universal donor blood availability", "blood_bank"),
    ("Which blood groups have critical shortages or low stock?", "blood_bank"),
    ("How is O- blood stock?", "blood_bank"),
    ("Check platelet and FFP plasma reserves", "blood_bank"),
    ("Are we running low on PRBC transfusion units?", "blood_bank"),
    ("Blood bank inventory status for AB positive", "blood_bank"),
    ("Which blood components expire soon?", "blood_bank"),
    # inventory
    ("Which medical supplies are running low or out of stock?", "inventory"),
    ("Show N95 respirator stockout status", "inventory"),
    ("Which consumables have a supplier lead time over 5 days?", "inventory"),
    ("Check PPE, gloves, and IV saline inventory", "inventory"),
    ("What items are below reorder threshold?", "inventory"),
    ("Audit pharmacy and medical supply stock", "inventory"),
    ("Are any surgical consumables out of stock?", "inventory"),
    # staffing
    ("Show staff shortages and nurse deficits for night shifts", "staffing"),
    ("How many additional nurses will we need?", "staffing"),
    ("Are there any staff shortages today?", "staffing"),
    ("Which shifts have nurse or doctor deficits?", "staffing"),
    ("Show clinical staffing roster availability", "staffing"),
    ("How many registered nurses are on duty right now?", "staffing"),
    ("Do we need float pool nurses for emergency triage?", "staffing"),
    # icu_capacity
    ("What is our ICU occupancy?", "icu_capacity"),
    ("Will we have sufficient ICU beds tomorrow?", "icu_capacity"),
    ("Which hospital departments currently have highest occupancy?", "icu_capacity"),
    ("Show general bed and ICU bed capacity for Pediatrics", "icu_capacity"),
    ("How many vacant critical care beds are available?", "icu_capacity"),
    ("Show department bed utilization and capacity bottlenecks", "icu_capacity"),
    ("Check operating room and ward bed availability", "icu_capacity"),
    # forecast
    ("What is the 24h peak demand?", "forecast"),
    ("What is the current forecast accuracy?", "forecast"),
    ("Show model MAE RMSE and WAPE benchmarks", "forecast"),
    ("Compare Random Forest vs Ridge forecast error", "forecast"),
    ("What are the predicted emergency arrivals for the next 7 days?", "forecast"),
    ("Show demand forecast and confidence intervals", "forecast"),
    # what_if
    ("What happens if patient admissions increase by 30%?", "what_if"),
    ("What happens if 20% of nurses become unavailable?", "what_if"),
    ("What if ICU capacity decreases by 10 beds?", "what_if"),
    ("Simulate a mass casualty trauma surge", "what_if"),
    ("Can we handle a 20% increase in emergency cases?", "what_if"),
    ("What happens if hospital demand doubles?", "what_if"),
    ("Show saved what-if disaster simulation scenarios", "what_if"),
    # alerts
    ("List all active high severity hospital alerts", "alerts"),
    ("what are the high alerts currently?", "alerts"),
    ("Show current high alerts and critical warnings", "alerts"),
    ("Are there any critical safety alerts right now?", "alerts"),
    ("Show unacknowledged operational warnings", "alerts"),
    ("What incident alerts are active?", "alerts"),
    # surgeries
    ("What is the total number of surgeries scheduled?", "surgeries"),
    ("Show surgical schedule volume and peak surgery days", "surgeries"),
    ("How many operations are planned?", "surgeries"),
    # decisions
    ("What administrative decisions were recently accepted or modified?", "decisions"),
    ("Show recent audit trail and optimizer approvals", "decisions"),
    ("List leadership decision log entries", "decisions"),
    # census
    ("How many patients arrived on Mondays?", "census"),
    ("Compare emergency arrivals vs inpatient admissions", "census"),
    ("What is the average length of stay by day of week?", "census"),
    ("Show busiest arrival days and weekend census", "census"),
    ("Show recent daily hospital census records", "census"),
    # overview
    ("Which department needs the most attention right now?", "overview"),
    ("Give me an overall hospital operational summary", "overview"),
    ("What are our top operational priorities today?", "overview"),
]


class HospitalIntentClassifier:
    """
    Fast, offline-safe TF-IDF + LogisticRegression intent classifier for hospital queries.
    """

    def __init__(self):
        texts = [t for t, _ in _INTENT_TRAINING_SAMPLES]
        labels = [lbl for _, lbl in _INTENT_TRAINING_SAMPLES]
        self.vectorizer = TfidfVectorizer(
            lowercase=True,
            ngram_range=(1, 2),
            sublinear_tf=True,
            max_features=2000,
        )
        X = self.vectorizer.fit_transform(texts)
        self.classifier = LogisticRegression(C=3.0, max_iter=500, random_state=42)
        self.classifier.fit(X, labels)
        self.classes_ = list(self.classifier.classes_)

    def predict(self, query: str, min_confidence: float = 0.22) -> Tuple[str, float]:
        """
        Predicts (intent_label, confidence_score).
        Returns ('out_of_domain', score) if max probability is below min_confidence.
        """
        q = (query or "").strip()
        if not q:
            return "out_of_domain", 0.0
        vec = self.vectorizer.transform([q])
        if vec.nnz == 0:
            return "out_of_domain", 0.0
        probs = self.classifier.predict_proba(vec)[0]
        best_idx = int(probs.argmax())
        best_score = float(probs[best_idx])
        best_label = str(self.classes_[best_idx])
        if best_score < min_confidence:
            return "out_of_domain", round(best_score, 3)
        return best_label, round(best_score, 3)


_CLASSIFIER_INSTANCE: Optional[HospitalIntentClassifier] = None


def get_intent_classifier() -> HospitalIntentClassifier:
    """Returns a cached singleton HospitalIntentClassifier."""
    global _CLASSIFIER_INSTANCE
    if _CLASSIFIER_INSTANCE is None:
        _CLASSIFIER_INSTANCE = HospitalIntentClassifier()
    return _CLASSIFIER_INSTANCE


def classify_hospital_intent(query: str, min_confidence: float = 0.22) -> Tuple[str, float]:
    """Convenience helper returning (intent, confidence) for any hospital query."""
    return get_intent_classifier().predict(query, min_confidence=min_confidence)
