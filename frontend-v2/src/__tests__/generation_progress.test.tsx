import React from 'react';
import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import {
  GENERATION_STAGES,
  GenerationProgressCard,
  resolveGenerationStageIndex,
} from '../features/homeowner/GenerationProgressCard';

describe('GenerationProgressCard (F4 / R4)', () => {
  it('maps /api/generate_status payloads to the 6 ordered stages', () => {
    expect(resolveGenerationStageIndex({ progress: 5, stage: 'Submitting your approved brief...' })).toBe(0);
    expect(
      resolveGenerationStageIndex({
        progress: 15,
        stage: 'Evaluating plot boundary envelope, CDA/LDA setbacks & zoning rules...',
        events: [{ stage: 'setback_envelope' }],
      })
    ).toBe(1);
    expect(
      resolveGenerationStageIndex({
        progress: 42,
        stage: 'Synthesizing Floor 0 (Gemini round 1, call 2)...',
        events: [{ stage: 'room_zoning' }],
      })
    ).toBe(2);
    expect(
      resolveGenerationStageIndex({
        progress: 65,
        stage: 'Drawing architectural floor plans...',
      })
    ).toBe(3);
    expect(
      resolveGenerationStageIndex({
        progress: 85,
        stage: 'Rendering architectural front elevation CAD sheet...',
        events: [{ stage: 'elevation' }],
      })
    ).toBe(4);
    expect(
      resolveGenerationStageIndex({
        progress: 98,
        stage: 'Computing BOQ and cost estimate...',
      })
    ).toBe(5);
    expect(resolveGenerationStageIndex({ status: 'completed', progress: 100 })).toBe(6);
  });

  it('renders all 6 stages in order with elapsed time and stage states', () => {
    render(
      <GenerationProgressCard
        activeStageIndex={2}
        jobStage="Synthesizing Floor 0 (Gemini round 1, call 2)..."
        jobProgress={45}
        queuePosition={0}
        elapsedText="0:24"
      />
    );

    expect(screen.getByText('Elapsed 0:24')).toBeTruthy();
    const list = screen.getByRole('list', { name: 'Generation stages' });
    const items = Array.from(list.querySelectorAll('li'));
    expect(items.map((el) => el.getAttribute('data-stage-id'))).toEqual(
      GENERATION_STAGES.map((s) => s.id)
    );
    expect(items.map((el) => el.getAttribute('data-stage-state'))).toEqual([
      'done',
      'done',
      'active',
      'pending',
      'pending',
      'pending',
    ]);
    expect(screen.getByText('Synthesizing Floor 0 (Gemini round 1, call 2)...')).toBeTruthy();
    expect(screen.queryByRole('button', { name: /flip/i })).toBeNull();
  });
});
