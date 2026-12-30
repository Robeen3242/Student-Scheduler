import { useEffect, useRef, useState } from "react";
import { requestPrediction } from "../api/prediction";
import type { PredictionResult } from "../api/prediction";

type Props = {
  asOf: string;
  onDateChange: (date: string) => void;
  ratingsSaving: boolean;
  ratingSaveError: string | null;
};

type State = { status: "idle" | "loading" } | { status: "result"; result: PredictionResult } | { status: "error"; message: string };

export default function BurnoutPrediction({ asOf, onDateChange, ratingsSaving, ratingSaveError }: Props) {
  const [state, setState] = useState<State>({ status: "idle" });
  const activeRequest = useRef<AbortController | null>(null);
  useEffect(() => () => activeRequest.current?.abort(), []);

  async function predict() {
    const controller = new AbortController();
    activeRequest.current = controller;
    const timeout = setTimeout(() => controller.abort("timeout"), 15000);
    setState({ status: "loading" });
    try {
      const result = await requestPrediction(asOf, controller.signal);
      if (!controller.signal.aborted) setState({ status: "result", result });
    } catch (error) {
      if (controller.signal.aborted && controller.signal.reason !== "timeout") return;
      setState({ status: "error", message: controller.signal.reason === "timeout"
        ? "Prediction timed out. Please try again."
        : error instanceof Error ? error.message : "Prediction unavailable. Please try again." });
    } finally {
      clearTimeout(timeout);
    }
  }

  return (
    <section className="burnout-prediction" aria-labelledby="burnout-prediction-title">
      <h3 id="burnout-prediction-title">Tomorrow’s burnout</h3>
      <p className="prediction-experimental">Experimental prediction</p>
      <div className="prediction-controls">
        <label htmlFor="prediction-date">Ratings through</label>
        <input id="prediction-date" type="date" value={asOf} onChange={(event) => onDateChange(event.target.value)} />
        <button className="app-button app-button-primary" type="button" onClick={predict}
          disabled={!asOf || ratingsSaving || Boolean(ratingSaveError) || state.status === "loading"}>
          Predict tomorrow’s burnout
        </button>
      </div>
      {ratingsSaving && <p role="status">Saving your rating before predicting…</p>}
      {ratingSaveError && <p role="alert">{ratingSaveError}</p>}
      {state.status === "loading" && <p role="status">Calculating tomorrow’s prediction…</p>}
      {state.status === "error" && <p role="alert">{state.message}</p>}
      {state.status === "result" && state.result.status === "insufficient_history" && (
        <p role="status">{state.result.message}</p>
      )}
      {state.status === "result" && state.result.status === "success" && (
        <div className="prediction-result" role="status">
          <p><strong>Tomorrow (<time dateTime={state.result.target_date}>{state.result.target_date}</time>): {state.result.displayed_burnout.toFixed(1)} / 10</strong></p>
          <p>Persistence prediction: {state.result.displayed_persistence.toFixed(1)} / 10</p>
          <p>{state.result.input_history.partial_history ? "Partial history" : "History ready"}: {state.result.input_history.rows_in_7_day_window} recorded days in the last week.
            {state.result.input_history.state === "carried_forward" && " Missing inputs use earlier known ratings."}</p>
          <p className="prediction-detail">Model: {state.result.model_version}</p>
          <p className="prediction-detail">Shown on a 0–10 scale, rounded to one decimal.
            {state.result.prediction_was_clipped && " The raw prediction was outside this range and has been limited for display."}</p>
        </div>
      )}
    </section>
  );
}
