import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, expect, it, vi } from 'vitest';
import { DesignResultView } from '../features/homeowner/DesignResultView';
import { NewDesignPage } from '../features/homeowner/NewDesignPage';
import { apiService } from '../services/apiService';

vi.mock('../auth/useAuth', () => ({ useAuth: () => ({ user: { id: 'u1', role: 'customer' }, refreshMe: async () => {} }) }));
vi.mock('../features/workspace/FloorPlan2DViewer', () => ({ FloorPlan2DViewer: () => <div>the plans</div> }));
vi.mock('../components/architectural/House3DViewer', () => ({ default: () => <div>the 3D house</div> }));
afterEach(() => { vi.restoreAllMocks(); localStorage.clear(); });

const D = { project_id: 'p1', project_title: "30' x 55' - 2-storey house", scene3d_url: '/s.json', images: { ground: '/g.png', elevation: '/e.png' }, floors_detail: [], rules_applied: { items: [] } };
const show = () => render(<MemoryRouter><DesignResultView design={D} projectId="p1" readOnly={false} busy={false} onRefine={() => {}} onNewVariation={() => {}} onShare={() => {}} /></MemoryRouter>);

it('opens on the floor plans; the elevation and the 3D house come when asked for', async () => {
  show();
  expect(await screen.findByText('the plans')).toBeTruthy();
  expect(screen.queryByText('the 3D house')).toBeNull();
  fireEvent.click(screen.getByRole('tab', { name: 'Front elevation' }));
  expect((screen.getByAltText('Front elevation') as HTMLImageElement).src).toContain('/e.png');
  fireEvent.click(screen.getByRole('tab', { name: '3D model' }));
  expect(await screen.findByText('the 3D house')).toBeTruthy();
  expect(screen.getByRole('link', { name: 'See each clause' }).getAttribute('href')).toContain('tab=rag');
});

it('a refresh shows the finished design again', async () => {
  const get = vi.spyOn(apiService, 'getProject').mockResolvedValue({ design: D });
  render(<MemoryRouter initialEntries={['/app/homeowner/new-design?projectId=p1']}><NewDesignPage /></MemoryRouter>);
  expect(await screen.findByText(D.project_title)).toBeTruthy();
  await waitFor(() => expect(get).toHaveBeenCalledWith('p1'));
  expect(screen.getByText('Your design is ready')).toBeTruthy();
});
