import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';

let currentRole = 'customer';
vi.mock('../auth/useAuth', () => ({
  useAuth: () => ({
    user: { id: '1', role: currentRole },
  }),
}));

const secureFetchMock = vi.fn();
vi.mock('../services/csrf', () => ({
  secureFetch: (...args: any[]) => secureFetchMock(...args),
}));

import { AiVisualisationCard } from '../features/workspace/AiVisualisationCard';

describe('AiVisualisationCard (F3)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    currentRole = 'customer';
  });

  it('auto-triggers on mount, shows loading skeleton, then renders result with chip and Try again', async () => {
    let resolveFetch!: (val: Response) => void;
    secureFetchMock.mockImplementationOnce(
      () =>
        new Promise<Response>((res) => {
          resolveFetch = res;
        })
    );

    render(<AiVisualisationCard projectId="proj-1" kind="elevation" beforeImageUrl="/elev.png" />);
    expect(screen.getByText(/creating a realistic picture, 10-40 seconds/i)).toBeTruthy();

    resolveFetch(
      new Response(
        JSON.stringify({ success: true, url: '/output/web_generated/proj-1/photoreal_elev.png', cached: false }),
        { status: 200 }
      )
    );

    expect(await screen.findByText(/AI visualisation - for ideas only; the drawings are the design/i)).toBeTruthy();
    expect(screen.getByLabelText(/before and after comparison slider/i)).toBeTruthy();
    expect(screen.getByText(/download/i)).toBeTruthy();

    secureFetchMock.mockResolvedValueOnce(
      new Response(
        JSON.stringify({ success: true, url: '/output/web_generated/proj-1/photoreal_elev_2.png', cached: false }),
        { status: 200 }
      )
    );
    fireEvent.click(screen.getByRole('button', { name: /try again/i }));
    await waitFor(() =>
      expect(secureFetchMock).toHaveBeenLastCalledWith(
        '/api/design/photoreal',
        expect.objectContaining({
          body: JSON.stringify({ project_id: 'proj-1', kind: 'elevation', regenerate: true, cached_only: false }),
        })
      )
    );
  });

  it('shows generic unavailable message on quota_problem=true for normal users, and real message for admins', async () => {
    secureFetchMock.mockResolvedValueOnce(
      new Response(
        JSON.stringify({ success: false, quota_problem: true, error: 'Gemini image quota exceeded on project 123' }),
        { status: 503 }
      )
    );

    const { rerender } = render(<AiVisualisationCard projectId="proj-q1" kind="3d" />);
    const userAlert = await screen.findByRole('alert');
    expect(userAlert.textContent).toContain('AI pictures are not available right now');
    expect(userAlert.textContent).not.toContain('Gemini image quota exceeded');

    currentRole = 'admin';
    secureFetchMock.mockResolvedValueOnce(
      new Response(
        JSON.stringify({ success: false, quota_problem: true, error: 'Gemini image quota exceeded on project 123' }),
        { status: 503 }
      )
    );
    rerender(<AiVisualisationCard projectId="proj-q2" kind="3d" />);
    const adminAlert = await screen.findByRole('alert');
    expect(adminAlert.textContent).toContain('Gemini image quota exceeded on project 123');
  });

  it('stays idle without RefineFrame on not_cached, and preserves server error message on failing Generate', async () => {
    secureFetchMock.mockResolvedValueOnce(
      new Response(JSON.stringify({ success: true, not_cached: true }), { status: 200 })
    );

    render(<AiVisualisationCard projectId="proj-nc" kind="elevation" />);
    await waitFor(() => expect(secureFetchMock).toHaveBeenCalledTimes(1));
    expect(screen.queryByRole('alert')).toBeNull();
    expect(screen.queryByText('Ready')).toBeNull();
    expect(screen.getByRole('button', { name: /ai visualisation/i })).toBeTruthy();

    secureFetchMock.mockResolvedValueOnce(
      new Response(JSON.stringify({ success: false, error: 'Daily limit reached (10/10)' }), { status: 429 })
    );
    fireEvent.click(screen.getByRole('button', { name: /ai visualisation/i }));
    const alert = await screen.findByRole('alert');
    expect(alert.textContent).toContain('Daily limit reached (10/10)');
  });
});
