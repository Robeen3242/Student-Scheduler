"""Explicitly seed an EMPTY loopback test server with fictional ratings and verify inference.

Never imported/executed by the notebook. Start the server in a temporary working
directory; this helper refuses a nonempty ratings store or a non-loopback URL.
"""
import argparse
from datetime import date, datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
from urllib.parse import urlparse

import httpx
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from backend.prediction import DEFAULT_MODEL_PATH, PredictionService
from backend.tests.fixtures import synthetic_ratings
from data_processing.next_day import FEATURE_COLUMNS, build_semester_examples, features_as_of


def verify(base_url, output_dir):
    url = urlparse(base_url)
    if url.hostname not in ['127.0.0.1', 'localhost'] or url.username or url.password:
        raise ValueError('Use an isolated, unauthenticated loopback test server')
    output_dir = Path(output_dir)
    if output_dir.exists():
        raise FileExistsError('Use a fresh verification directory')
    fixture = synthetic_ratings()
    with httpx.Client(base_url=base_url, timeout=20) as client:
        current = client.get('/ratings')
        current.raise_for_status()
        if current.json()['ratings']:
            raise ValueError('Refusing to modify a nonempty application store; start an isolated test server')
        missing = client.get('/predictions/burnout', params={'as_of':'2001-01-10'})
        assert missing.json()['status'] == 'insufficient_history'
        for row in fixture:
            client.post('/ratings', json=row).raise_for_status()
        response = client.get('/predictions/burnout', params={'as_of':'2001-01-10'})
        response.raise_for_status()
        body = response.json()
        assert body['status'] == 'success'
        stale = client.get('/predictions/burnout', params={'as_of':'2001-01-13'})
        assert stale.json()['input_history']['state'] == 'stale'
        invalid = client.get('/predictions/burnout', params={'as_of':'invalid'})
        assert invalid.status_code == 422
    raw = pd.DataFrame(fixture)
    features = features_as_of(raw, 'synthetic', date(2001,1,10))
    training_features = build_semester_examples(raw, 'synthetic').iloc[-1][FEATURE_COLUMNS].to_numpy(dtype=float)
    np.testing.assert_allclose(features.iloc[0].to_numpy(), training_features, rtol=1e-12, atol=1e-12)
    service = PredictionService.load()
    np.testing.assert_allclose(body['predicted_burnout'], float(service.pipeline.predict(features)[0]), rtol=1e-12, atol=1e-12)
    assert body['persistence_prediction'] == 5
    trace = {
        'verified_at_utc': datetime.now(timezone.utc).isoformat(), 'data_origin':'explicit synthetic fixture; no personal/user data',
        'request': 'GET /predictions/burnout?as_of=2001-01-10', 'fixture_ratings': fixture,
        'features': features.iloc[0].to_dict(), 'response': body,
        'frontend_display': f"Tomorrow ({body['target_date']}): {body['displayed_burnout']:.1f} / 10",
        'frontend_persistence': f"Persistence prediction: {body['displayed_persistence']:.1f} / 10",
        'training_inference_features_match': True, 'direct_pipeline_and_http_prediction_match': True,
        'empty_history_response': missing.json(), 'stale_history_response': stale.json(),
        'invalid_date_status': invalid.status_code,
        'bundle_sha256': hashlib.sha256(DEFAULT_MODEL_PATH.read_bytes()).hexdigest(),
        'scope':'Three fixture POSTs affected only the isolated server/temp CSV. No test/holdout scoring or refitting.',
    }
    output_dir.mkdir(parents=True)
    (output_dir/'live_flow.json').write_text(json.dumps(trace, indent=2), encoding='utf-8')
    print(json.dumps({'request':trace['request'], 'raw_prediction':body['predicted_burnout'],
                      'display':trace['frontend_display'], 'persistence':trace['frontend_persistence'],
                      'parity':True, 'artifact':str(output_dir/'live_flow.json')}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', required=True)
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    verify(args.base_url, args.output_dir)
