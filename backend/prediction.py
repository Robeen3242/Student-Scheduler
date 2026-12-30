"""Read-only inference against a trusted local, versioned model bundle."""
from datetime import date, timedelta
import hashlib
from importlib.metadata import version
import math
from pathlib import Path
import sys
from typing import Literal

import joblib
import pandas as pd
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[1]
PROCESSING = ROOT / 'Models and Motivations' / 'Data Processing'
if str(PROCESSING) not in sys.path:
    sys.path.insert(0, str(PROCESSING))
from data_processing.next_day import FEATURE_COLUMNS, WELLNESS, features_as_of, prepare_semester_inputs

DEFAULT_MODEL_PATH = Path(__file__).resolve().parent / 'model_artifacts' / 'provisional_linear_v1' / 'bundle.joblib'


class HistoryStatus(BaseModel):
    state: Literal['current', 'carried_forward', 'insufficient', 'stale']
    semester_start: date
    latest_rating_date: date | None
    age_days: int | None
    rows_in_7_day_window: int
    partial_history: bool
    imputed_fields: list[str]
    missing_fields: list[str]
    stale_fields: list[str]


class PredictionBase(BaseModel):
    as_of: date
    target_date: date
    model_version: str
    experimental: Literal[True] = True
    input_history: HistoryStatus


class PredictionSuccess(PredictionBase):
    status: Literal['success'] = 'success'
    predicted_burnout: float
    displayed_burnout: float
    persistence_prediction: float
    displayed_persistence: float
    prediction_was_clipped: bool
    display_decimals: Literal[1] = 1


class InsufficientHistory(PredictionBase):
    status: Literal['insufficient_history'] = 'insufficient_history'
    message: str


def semester_start(as_of):
    """Match the application's Winter/Spring/Summer/Fall calendar boundaries."""
    month = 1 if as_of.month <= 4 else 5 if as_of.month <= 6 else 7 if as_of.month <= 8 else 9
    return date(as_of.year, month, 1)


def display_prediction(raw):
    if not math.isfinite(raw):
        raise ValueError('Model produced a non-finite output')
    bounded = min(10., max(0., float(raw)))
    return round(bounded, 1), bounded != raw


class PredictionService:
    def __init__(self, bundle):
        if bundle.get('artifact_schema_version') != 1:
            raise ValueError('Unsupported model artifact schema')
        if bundle.get('feature_schema') != FEATURE_COLUMNS:
            raise ValueError('Saved model feature schema differs from feature builder')
        self.pipeline = bundle['pipeline']
        self.metadata = bundle['metadata']
        if list(self.pipeline.feature_names_in_) != FEATURE_COLUMNS:
            raise ValueError('Fitted pipeline feature order differs from schema')
        if self.metadata['target'] != 'target_burnout_tomorrow':
            raise ValueError('Bundle does not predict next-day burnout')
        if self.metadata['packages']['scikit-learn'] != version('scikit-learn'):
            raise ValueError('Saved estimator/runtime scikit-learn versions differ; rebuild the bundle')
        for name, expected in self.metadata['feature_code_sha256'].items():
            actual = hashlib.sha256((PROCESSING / 'data_processing' / name).read_bytes()).hexdigest()
            if actual != expected:
                raise ValueError('Feature implementation changed; rebuild and verify the bundle')

    @classmethod
    def load(cls, path=DEFAULT_MODEL_PATH):
        # Only a deployment-controlled local path is loaded. The API never accepts
        # a path or uploaded pickle, and inference never fits an estimator.
        return cls(joblib.load(path))

    def predict(self, ratings, as_of):
        start = semester_start(as_of)
        frame = pd.DataFrame(list(ratings), columns=['date', *WELLNESS])
        frame['date'] = pd.to_datetime(frame['date'])
        frame = frame.loc[(frame.date.dt.date >= start) & (frame.date.dt.date <= as_of)].sort_values('date')
        latest = frame.date.max().date() if len(frame) else None
        anchors = {}
        rows_in_window = 0
        if len(frame):
            prepared = prepare_semester_inputs(frame, f'app_{start.isoformat()}')
            for feature in WELLNESS:
                anchor = prepared[f'prov_{feature}_source_date'].iloc[-1]
                anchors[feature] = None if pd.isna(anchor) else anchor.date()
            # Only source rows count; inserted missing calendar dates are not observations.
            rows_in_window = int(((prepared.date.dt.date >= as_of-timedelta(days=6)) & ~prepared.row_inserted).sum())
        missing = [name for name in WELLNESS if anchors.get(name) is None]
        stale = [name for name, day in anchors.items() if day is not None and (as_of-day).days > 2]
        imputed = [name for name, day in anchors.items() if day is not None and day < as_of]
        state = 'insufficient' if missing else 'stale' if stale else 'carried_forward' if imputed else 'current'
        history = HistoryStatus(state=state, semester_start=start, latest_rating_date=latest,
                                age_days=(as_of-latest).days if latest else None,
                                rows_in_7_day_window=rows_in_window, partial_history=rows_in_window < 7,
                                imputed_fields=imputed, missing_fields=missing, stale_fields=stale)
        common = dict(as_of=as_of, target_date=as_of+timedelta(days=1),
                      model_version=self.metadata['model_version'], input_history=history)
        if missing or stale:
            return InsufficientHistory(**common, message=(
                'Add a complete rating in the current semester before predicting.' if missing else
                'Rating history is too old for the three-day features. Add a recent complete rating.'))
        # This is the same target-free function used to verify training features.
        features = features_as_of(frame, f'app_{start.isoformat()}', as_of)
        if list(features.columns) != self.metadata['feature_schema']:
            raise ValueError('Inference feature schema/order does not match saved model')
        raw = float(self.pipeline.predict(features)[0])
        displayed, clipped = display_prediction(raw)
        persistence = float(features.burnout.iloc[0])
        return PredictionSuccess(**common, predicted_burnout=raw, displayed_burnout=displayed,
                                 persistence_prediction=persistence, displayed_persistence=round(persistence, 1),
                                 prediction_was_clipped=clipped)
