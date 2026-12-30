"""Repository paths, independent of the process working directory."""
from pathlib import Path

SOURCE_DIR = Path(__file__).resolve().parent
PROCESSING_DIR = SOURCE_DIR.parent
MODELS_DIR = PROCESSING_DIR.parent
REPOSITORY_ROOT = MODELS_DIR.parent
RAW_RATINGS_DIR = PROCESSING_DIR / 'data' / 'raw' / 'ratings'
RAW_TASKS_DIR = PROCESSING_DIR / 'data' / 'raw' / 'tasks'
BATCHES_DIR = PROCESSING_DIR / 'data' / 'processed' / 'batches'
NEXT_DAY_BATCHES_DIR = PROCESSING_DIR / 'data' / 'processed' / 'next_day'
REPORTS_DIR = PROCESSING_DIR / 'reports'
SNAPSHOT_DIR = MODELS_DIR / 'Burnout Score Prediction' / 'baseline_initial_inputs' / 'Batches'


def resolve_recorded_path(recorded):
    """Locate an old recorded input without rewriting historical experiment JSON."""
    relative = str(recorded).replace('\\', '/')
    old_prefix = 'Models and Motivations/Data Processing/Data/'
    if relative.startswith(old_prefix):
        suffix = relative[len(old_prefix):]
        if suffix.startswith('Batches/'):
            return BATCHES_DIR / suffix[len('Batches/'):]
        modules = {'META_Data_Cleaning.py': 'cleaning.py', 'Data_FeaTuring.py': 'features.py',
                   'Semester_HeapAndStack.py': 'batches.py',
                   'audit_feature_missingness.py': 'validation/audit.py'}
        if suffix in modules:
            return SOURCE_DIR / modules[suffix]
        if suffix.endswith('_ratings.csv'):
            return RAW_RATINGS_DIR / suffix
        if suffix.endswith('_tasks.csv'):
            return RAW_TASKS_DIR / suffix
        if suffix == 'feature_missingness_audit.json':
            return REPORTS_DIR / suffix
    return REPOSITORY_ROOT / relative
