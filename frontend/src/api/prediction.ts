import { API_BASE_URL } from "./config";

export type InputHistory = {
  state: "current" | "carried_forward" | "insufficient" | "stale";
  semester_start: string;
  latest_rating_date: string | null;
  age_days: number | null;
  rows_in_7_day_window: number;
  partial_history: boolean;
  imputed_fields: string[];
  missing_fields: string[];
  stale_fields: string[];
};

type PredictionBase = {
  as_of: string;
  target_date: string;
  model_version: string;
  experimental: true;
  input_history: InputHistory;
};

export type PredictionResult =
  | (PredictionBase & {
      status: "success";
      predicted_burnout: number;
      displayed_burnout: number;
      persistence_prediction: number;
      displayed_persistence: number;
      prediction_was_clipped: boolean;
      display_decimals: 1;
    })
  | (PredictionBase & { status: "insufficient_history"; message: string });

export async function requestPrediction(asOf: string, signal: AbortSignal): Promise<PredictionResult> {
  const response = await fetch(`${API_BASE_URL}/predictions/burnout?${new URLSearchParams({ as_of: asOf })}`, { signal });
  const body = await response.json();
  if (!response.ok) {
    throw new Error(typeof body.detail === "string" ? body.detail : "Prediction request failed. Please try again.");
  }
  if (body.status === "success" && Number.isFinite(body.predicted_burnout) && Number.isFinite(body.displayed_burnout)) {
    return body as PredictionResult;
  }
  if (body.status === "insufficient_history" && typeof body.message === "string") {
    return body as PredictionResult;
  }
  throw new Error("The prediction service returned an unexpected response.");
}
