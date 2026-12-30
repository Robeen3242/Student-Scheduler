import { expect, test } from 'vitest';
import { cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import BurnoutPrediction from '../src/components/BurnoutPrediction';
import { API_BASE_URL } from '../src/api/config';

// Explicit opt-in only: run against the isolated server seeded by verify_live_flow.py.
// The test sends read-only GETs; no fixture or user records are mutated here.
test.skipIf(import.meta.env.VITE_VERIFY_LIVE_API !== 'true')('React button renders the actual FastAPI/saved-model response', async () => {
  expect(API_BASE_URL).toBe('http://127.0.0.1:8123');
  const response = await fetch(`${API_BASE_URL}/predictions/burnout?as_of=2001-01-10`);
  expect(response.ok).toBe(true);
  const expected = await response.json();
  expect(expected.status).toBe('success');
  expect(expected.input_history.rows_in_7_day_window).toBe(3);
  const mounted = render(<BurnoutPrediction asOf="2001-01-10" onDateChange={() => {}}
    ratingsSaving={false} ratingSaveError={null} />);
  try {
    await userEvent.click(screen.getByRole('button', { name: 'Predict tomorrow’s burnout' }));
    const shownDate = await screen.findByText(expected.target_date);
    expect(shownDate.closest('strong')?.textContent).toBe(`Tomorrow (${expected.target_date}): ${expected.displayed_burnout.toFixed(1)} / 10`);
    expect(screen.getByText(`Persistence prediction: ${expected.displayed_persistence.toFixed(1)} / 10`)).toBeTruthy();
    expect(screen.getByText(`Model: ${expected.model_version}`)).toBeTruthy();
    expect(screen.getByText('Experimental prediction')).toBeTruthy();
  } finally {
    mounted.unmount();
    cleanup();
  }
});
