import { afterEach, expect, test, vi } from 'vitest';
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import BurnoutPrediction from '../src/components/BurnoutPrediction';

const success = {
  status: 'success', as_of: '2001-01-10', target_date: '2001-01-11',
  model_version: 'synthetic-test-model', experimental: true,
  predicted_burnout: 5.678, displayed_burnout: 5.7, persistence_prediction: 5,
  displayed_persistence: 5, prediction_was_clipped: false, display_decimals: 1,
  input_history: { state: 'current', semester_start: '2001-01-01', latest_rating_date: '2001-01-10',
    age_days: 0, rows_in_7_day_window: 3, partial_history: true,
    imputed_fields: [], missing_fields: [], stale_fields: [] },
};

function response(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
}

function mount(props = {}) {
  return render(<BurnoutPrediction asOf="2001-01-10" onDateChange={vi.fn()}
    ratingsSaving={false} ratingSaveError={null} {...props} />);
}

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

test('shows loading, then the server-rounded result and persistence without changing the date', async () => {
  let finish!: (value: Response) => void;
  const fetch = vi.fn().mockImplementation(() => new Promise<Response>((resolve) => { finish = resolve; }));
  vi.stubGlobal('fetch', fetch);
  mount();
  await userEvent.click(screen.getByRole('button', { name: 'Predict tomorrow’s burnout' }));
  expect(screen.getByRole('status').textContent).toContain('Calculating');
  expect((screen.getByRole('button') as HTMLButtonElement).disabled).toBe(true);
  expect(fetch.mock.calls[0][0]).toContain('/predictions/burnout?as_of=2001-01-10');
  finish(response(success));
  expect((await screen.findByText('2001-01-11')).closest('strong')?.textContent).toBe('Tomorrow (2001-01-11): 5.7 / 10');
  expect(screen.getByText('Persistence prediction: 5.0 / 10')).toBeTruthy();
  expect(screen.getByText(/Experimental prediction/)).toBeTruthy();
  expect(screen.getByText(/Partial history/)).toBeTruthy();
});

test('displays insufficient history without fabricating a numeric prediction', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(response({ ...success, status: 'insufficient_history',
    message: 'Add a complete rating in the current semester before predicting.' })));
  mount();
  await userEvent.click(screen.getByRole('button'));
  expect(await screen.findByText(/Add a complete rating/)).toBeTruthy();
  expect(screen.queryByText(/Persistence prediction:/)).toBeNull();
});

test('shows server errors and allows a retry', async () => {
  const fetch = vi.fn().mockResolvedValueOnce(response({ detail: 'Prediction model unavailable.' }, 503))
    .mockResolvedValueOnce(response(success));
  vi.stubGlobal('fetch', fetch);
  mount();
  await userEvent.click(screen.getByRole('button'));
  expect((await screen.findByRole('alert')).textContent).toContain('unavailable');
  expect((screen.getByRole('button') as HTMLButtonElement).disabled).toBe(false);
  await userEvent.click(screen.getByRole('button'));
  expect(await screen.findByText('2001-01-11')).toBeTruthy();
});

test('shows a network error instead of leaving a loading indicator', async () => {
  vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('Network unavailable')));
  mount();
  await userEvent.click(screen.getByRole('button'));
  expect((await screen.findByRole('alert')).textContent).toContain('Network unavailable');
  expect(screen.queryByText(/Calculating/)).toBeNull();
});

test('does not predict while a rating is being saved or failed to save', async () => {
  const fetch = vi.fn();
  vi.stubGlobal('fetch', fetch);
  const mounted = mount({ ratingsSaving: true });
  expect((screen.getByRole('button') as HTMLButtonElement).disabled).toBe(true);
  expect(screen.getByRole('status').textContent).toContain('Saving');
  mounted.rerender(<BurnoutPrediction asOf="2001-01-10" onDateChange={vi.fn()}
    ratingsSaving={false} ratingSaveError="Save failed. Retry your rating." />);
  expect((screen.getByRole('button') as HTMLButtonElement).disabled).toBe(true);
  expect(screen.getByRole('alert').textContent).toContain('Save failed');
  expect(fetch).not.toHaveBeenCalled();
});

test('explains clipping when the server returns a value outside the display scale', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(response({ ...success, predicted_burnout: 11.234,
    displayed_burnout: 10, prediction_was_clipped: true })));
  mount();
  await userEvent.click(screen.getByRole('button'));
  expect((await screen.findByText('2001-01-11')).closest('strong')?.textContent).toBe('Tomorrow (2001-01-11): 10.0 / 10');
  expect(screen.getByText(/outside this range/)).toBeTruthy();
});

test('aborts an old request when the parent resets the component after history/date changes', async () => {
  let finish!: (value: Response) => void;
  const fetch = vi.fn().mockImplementation(() => new Promise<Response>((resolve) => { finish = resolve; }));
  vi.stubGlobal('fetch', fetch);
  const mounted = mount();
  await userEvent.click(screen.getByRole('button'));
  const signal = fetch.mock.calls[0][1].signal as AbortSignal;
  mounted.unmount();
  expect(signal.aborted).toBe(true);
  finish(response(success));
  await waitFor(() => expect(screen.queryByRole('status')).toBeNull());
});
