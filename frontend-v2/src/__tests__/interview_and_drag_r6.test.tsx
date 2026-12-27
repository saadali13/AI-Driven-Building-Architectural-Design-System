import React from 'react';
import { describe, expect, it, vi, beforeEach, afterEach } from 'vitest';
import { cleanup, createEvent, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { PlanViewer } from '../features/workspace/PlanViewer';
import { InterviewMethod } from '../features/homeowner/InterviewMethod';
import { PlotPreview } from '../features/homeowner/PlotPreview';
import { apiService } from '../services/apiService';

afterEach(cleanup);
beforeEach(() => sessionStorage.clear());

const sheet = { svg: '<svg viewBox="0 0 100 100"></svg>', width: 100, height: 100, floors: [{ index: 0, label: 'GROUND FLOOR' }], model: { rooms: [], doors: [], windows: [], furniture: [] } };

describe('moving the drawing', () => {
  it('survives a fast drag that ends before the last move is drawn', async () => {
    vi.spyOn(apiService, 'getPlanSheet').mockResolvedValue(sheet as any);
    const { container } = render(<MemoryRouter><PlanViewer projectId="p1" readOnly /></MemoryRouter>);
    const target = await waitFor(() => {
      const el = container.querySelector('svg.cursor-grab');
      if (!el) throw new Error('the drawing is not there yet');
      return el;
    });
    const send = (type: 'pointerDown' | 'pointerMove' | 'pointerUp', x: number) =>
      fireEvent(target, createEvent[type](target, { bubbles: true, clientX: x, clientY: x, button: 0, pointerId: 1 } as any));
    expect(() => {
      React.act(() => {          // all in one batch: the state update runs after the pointer is already up
        send('pointerDown', 10); send('pointerMove', 30); send('pointerMove', 40); send('pointerUp', 40);
      });
    }).not.toThrow();
  });
});

describe('plot sketch', () => {
  it('draws the real edges of an uneven plot and the second road of a corner plot', () => {
    const reading: any = { plot: { width_ft: 42, length_ft: 67.75, outline: [[0, 0], [35, 0], [41.9, 67.6], [0, 65]], road_side: 'left' } };
    const { container } = render(<PlotPreview prompt="" reading={reading} />);
    expect(container.querySelector('polygon')?.getAttribute('points')?.split(' ')).toHaveLength(4);
    expect(screen.getByText('LINK ROAD')).toBeTruthy();
  });
});

describe('interview start', () => {
  it('writes the picked plot and shape into the text that is sent', async () => {
    const turn = vi.spyOn(apiService, 'interviewTurn').mockResolvedValue({ success: true, done: false, can_finish: false, asked: 0, about_left: 9, summary: [], stages: [{ id: 'site', label: 'Plot and rules', state: 'now' }], question: { id: 'corner_road', question: 'Which side?', options: [{ label: 'Left side', value: 'left' }] } } as any);
    const started = vi.fn();
    render(<InterviewMethod onComplete={() => {}} onStarted={started} />);
    fireEvent.click(screen.getByRole('button', { name: /10 marla/ }));
    fireEvent.click(screen.getByRole('button', { name: /7 marla/ }));
    fireEvent.click(screen.getByRole('button', { name: 'Corner plot' }));
    const box = screen.getByLabelText('What do you have in mind?') as HTMLTextAreaElement;
    expect(box.value).toContain('7 marla 30x55');
    expect(box.value).not.toContain('10 marla');
    fireEvent.click(screen.getByRole('button', { name: /Start the interview/ }));
    await waitFor(() => screen.getByText('Which side?'));
    expect(turn.mock.calls[0][0].brief).toContain('corner plot');
    expect(started).toHaveBeenLastCalledWith(true);
  });
});
