# Experimental next-day burnout prediction

The repository contains a provisional Linear Regression bundle at
`backend/model_artifacts/provisional_linear_v1/bundle.joblib`. It includes the
fitted StandardScaler + LinearRegression pipeline, ordered 13-feature schema and
training metadata. It is a trusted local artifact, never an uploaded/requested
pickle. The readable metadata mirror is `metadata.json` in that directory.

## Run

From the repository root, using the project environment that built the model:

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

In another terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open Calendar, submit a rating and select the desired **Ratings through** date.
Click **Predict tomorrow’s burnout**. Predictions are marked experimental. The
frontend defaults to `http://127.0.0.1:8000`; `VITE_API_BASE_URL` can select a
different backend when starting Vite.

The existing backend keeps ratings in memory and saves CSVs; it does not restore
them on startup. Prediction reads the same in-memory store as `/ratings`. There
is no silent fallback to research CSVs or a demo profile. Startup loads the model
once; missing/incompatible models make prediction return 503 while existing
scheduling/rating routes remain available.

## Request and response

`GET /predictions/burnout?as_of=YYYY-MM-DD` performs read-only inference. Dates are
calendar dates, not UTC timestamps. The browser sends its explicit local date
string; the server adds one calendar day and returns that string without timezone
conversion. Historical dates are supported. Invalid dates return 422.

Only application ratings from the requested semester and dated at or before
`as_of` can enter the feature builder. Semester starts match the app's existing
Jan/May/Jul/Sep boundaries. The shared builder is
`data_processing.next_day.features_as_of`; its input preparation does not construct
or require a future target. The training builder attaches labels separately.

A success response includes `target_date`, full-precision `predicted_burnout`,
`displayed_burnout`, `persistence_prediction`, `displayed_persistence`,
`model_version`, `experimental` and `input_history`. History reports recent row
count, partial windows, fill anchors' status, and missing/stale fields. One complete
day may suffice because the existing moving averages normalize partial windows.
Inputs can carry forward one or two days; history older than the three-day feature
window returns `status: insufficient_history` with HTTP 200 and a message, not a
fabricated prediction. No rating/default zero is inserted.

Raw model output is preserved in the response. Display clips to [0, 10], then uses
Python `round(value, 1)`; React formats that already-rounded number with one decimal.
`prediction_was_clipped` distinguishes clipping from ordinary rounding. In the
synthetic verification example, raw 4.4536489623 is displayed as 4.5 without clipping;
persistence is 5.0. No clipped values replace experimental evaluation metrics.

## Training boundary and rebuilding

The unchanged Linear Regression pipeline was fitted once on **373 unique
pre-holdout examples**, not concatenated overlapping Heap/Stack batches. Original
semester ratings are truncated before feature/label construction. Last training
as-of date: **2026-02-09**; last allowed label: **2026-02-10**. Labels on or after
the reserved Heap 5 final-holdout as-of boundary **2026-02-11** are excluded.
Earlier experiment overlaps prevent claiming that this is a retrospectively
pristine global holdout. No holdout predictions or metrics were produced by this fit.

`Models/fit_provisional.py` under `Models and Motivations/Burnout Score Prediction`
records parameters, data/code hashes, package versions, revision and cutoff. It
refuses to overwrite a model directory or train labels into the reserved period.
For an explicit later rebuild, choose a new directory and restart the backend:

```powershell
.\.venv\Scripts\python.exe -B "Models and Motivations/Burnout Score Prediction/Models/fit_provisional.py" --output-dir "backend/model_artifacts/provisional_linear_rebuild"
$env:BURNOUT_MODEL_PATH = "$PWD/backend/model_artifacts/provisional_linear_rebuild/bundle.joblib"
.\.venv\Scripts\python.exe -m uvicorn backend.main:app
```

No fitting happens in an HTTP request, React effect or notebook. Serving checks
the ordered schema, feature-code hashes and scikit-learn version before using a
bundle. A new compatible bundle must be explicitly loaded after a restart.

## Verification

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend/requirements-dev.txt
.\.venv\Scripts\python.exe -B -m unittest discover -s backend/tests -p test_prediction.py -v
.\.venv\Scripts\python.exe -B -m unittest discover -s "Models and Motivations/Data Processing/tests" -v
cd frontend
npm test
npm run build
```

`backend/integration_artifacts/provisional_linear_v1/` contains the actual synthetic
HTTP trace, all-row feature-parity report and frontend test JSON. The live React
test requires explicit opt-in (`VITE_VERIFY_LIVE_API=true`,
`VITE_API_BASE_URL=http://127.0.0.1:8123`) against the isolated fixture server.
`backend/tests/verify_live_flow.py` explicitly seeds only an empty loopback test
server; run that server in a temporary working directory so its CSV is isolated.
The integration notebook never invokes this state-changing setup.

Full-project lint currently reports an existing `TaskForm.tsx` set-state-in-effect
error; affected integration files pass lint. Interactive visual browser inspection
is pending because the browser helper could not start. These limitations are
separate from the passing real HTTP + React DOM flow.

See [05_Model_Integration.ipynb](../Models%20and%20Motivations/Burnout%20Score%20Prediction/05_Model_Integration.ipynb)
for the decision table and verification evidence. Model performance belongs in
the validation notebook. This is an experimental research model: ratings have
unknown real/synthetic provenance, and the app is currently a single-user,
in-memory prototype rather than a deployment-ready multi-user service.
