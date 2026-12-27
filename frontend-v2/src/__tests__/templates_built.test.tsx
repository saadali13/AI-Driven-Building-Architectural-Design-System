import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';

const navigate = vi.fn();
vi.mock('react-router-dom', async (orig) => {
  const mod: any = await orig();
  return { ...mod, useNavigate: () => navigate };
});

let authState: any = { isAuthenticated: true, user: { role: 'customer' } };
vi.mock('../auth/useAuth', () => ({ useAuth: () => authState }));

const getTemplates = vi.fn();
const useTemplate = vi.fn();
vi.mock('../services/apiService', () => ({
  apiService: { getTemplates: (...a: any[]) => getTemplates(...a), useTemplate: (...a: any[]) => useTemplate(...a) },
}));

import { TemplatesPage, formatPkr } from '../features/homeowner/TemplatesPage';

const BUILT = {
  id: 'tpl_5m_modern',
  name: '5 Marla Modern',
  plot_dimensions_ft: '25x45',
  floors: 2,
  bedrooms: 4,
  style: 'Modern',
  built: {
    design_id: 'archi_x',
    previews: [
      { key: 'elevation', url: '/output/web_generated/archi_x/e.png' },
      { key: 'view3d_front_right', url: '/output/web_generated/archi_x/3d.png' },
    ],
    total_cost_pkr: 9_500_000,
    covered_sqft: 1810,
    storeys: 2,
    bedrooms: 3,
    note: 'Built as: 3 bedrooms instead of 4 (the original brief does not fit this plot)',
    style: 'Modern Contemporary',
  },
};
const NOT_BUILT = { id: 'tpl_3m', name: '3 Marla Compact', plot_dimensions_ft: '20x34', prompt: '3 Marla house 20x34', built: null };

const renderPage = () =>
  render(
    <MemoryRouter>
      <TemplatesPage />
    </MemoryRouter>,
  );

describe('Templates are finished designs', () => {
  beforeEach(() => {
    navigate.mockReset();
    useTemplate.mockReset();
    getTemplates.mockResolvedValue([BUILT, NOT_BUILT]);
    authState = { isAuthenticated: true, user: { role: 'customer' } };
  });

  it('shows the built drawings, facts from the design and the honest note', async () => {
    renderPage();
    expect(await screen.findByAltText(/3D view of 5 Marla Modern/)).toBeTruthy();
    expect(screen.getByText('3 bedrooms')).toBeTruthy();         // from the design, not the catalogue's 4
    expect(screen.getByText(/Est\. PKR 95\.0 lakh/)).toBeTruthy();
    expect(screen.getByText(/Built as: 3 bedrooms instead of 4/)).toBeTruthy();
    expect(screen.queryByText('tpl_5m_modern')).toBeNull();      // no internal ids
  });

  it('a template without a design says so and offers only the brief', async () => {
    renderPage();
    expect(await screen.findByText('The drawings of this one are not ready yet')).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Design from this brief' }));
    expect(navigate.mock.calls[0][0]).toContain('/app/homeowner/new-design?templatePrompt=');
  });

  it('"Use this design" copies it and opens the workspace', async () => {
    useTemplate.mockResolvedValue({ ok: true, status: 200, data: { project_id: 'archi_x_u7_abc123' } });
    renderPage();
    fireEvent.click(await screen.findByRole('button', { name: 'Use this design' }));
    await waitFor(() => expect(navigate).toHaveBeenCalledWith('/app/homeowner/workspace/archi_x_u7_abc123'));
    expect(useTemplate).toHaveBeenCalledWith('tpl_5m_modern');
  });

  it('signed-out users are sent to login first, nothing is copied', async () => {
    authState = { isAuthenticated: false, user: null };
    renderPage();
    fireEvent.click(await screen.findByRole('button', { name: 'Use this design' }));
    expect(useTemplate).not.toHaveBeenCalled();
    expect(navigate.mock.calls[0][0]).toMatch(/^\/login\?returnTo=/);
  });

  it('the viewer switches between the drawings', async () => {
    renderPage();
    fireEvent.click(await screen.findByRole('button', { name: 'View design' }));
    const tab = await screen.findByRole('tab', { name: 'Front elevation' });
    fireEvent.click(tab);
    expect(screen.getAllByAltText(/Front elevation of 5 Marla Modern/).length).toBeGreaterThan(0);
  });

  it('formats costs in lakh and crore', () => {
    expect(formatPkr(12_178_929)).toBe('PKR 1.22 crore');
    expect(formatPkr(0)).toBeNull();
  });
});
