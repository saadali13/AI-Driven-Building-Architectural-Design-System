import { describe, it, expect, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import { BriefReviewGate, BriefReading } from '../features/homeowner/BriefReviewGate';

const noop = vi.fn();

describe('R24b BriefReviewGate Rules Applied & Non-standard Plot Note', () => {
  it('renders Rules applied card with plain-English rule, value, source_clause and Non-standard plot note', () => {
    const reading: BriefReading = {
      prompt: 'LDA 36x58, 2 storey, 3 bedrooms, drawing room, TV lounge, kitchen, car porch',
      plot: { width_ft: 36, length_ft: 58, label: '9.28 Marla' },
      storeys: 2,
      understood_as: 'Double-storey 3-bedroom house on 36x58 plot.',
      checklist: ['3 bedrooms', 'Kitchen', 'Car porch'],
      assumptions: [
        'Non-standard plot (36 ft x 58 ft, 9.28 marla): rules for 5 Marla & above but less than 10 marlas applied.',
      ],
      rules_applied: {
        authority: 'LDA',
        authority_name: 'LDA Lahore',
        items: [
          {
            rule: 'Front setback',
            value: '5 ft',
            source_clause: 'LDA Building & Zoning Regulations 2019, Clause 2.1.1',
          },
          {
            rule: 'Ground coverage',
            value: 'At most 75%',
            source_clause: 'LDA Building & Zoning Regulations 2019, Clause 2.1.1',
          },
          {
            rule: 'Storeys',
            value: 'At most 3',
            source_clause: 'LDA Building & Zoning Regulations 2019, Clause 2.1.2',
          },
        ],
      },
    };

    render(
      <BriefReviewGate
        promptText={reading.prompt!}
        reading={reading}
        budgetTier="standard"
        onBudgetTierChange={noop}
        onPromptChange={noop}
        onReAnalyse={noop}
        onBack={noop}
        onApproveAndGenerate={noop}
      />
    );

    const card = screen.getByTestId('brief-rules-applied-card');
    expect(card).toBeTruthy();
    expect(screen.getByText('Rules applied')).toBeTruthy();
    expect(screen.getByText('LDA Lahore')).toBeTruthy();
    expect(screen.getByText('Front setback')).toBeTruthy();
    expect(screen.getByText('5 ft')).toBeTruthy();
    expect(screen.getByText('At most 75%')).toBeTruthy();
    expect(screen.getAllByText(/LDA Building & Zoning Regulations 2019/i).length).toBeGreaterThanOrEqual(2);
    expect(screen.getByTestId('non-standard-plot-note')).toBeTruthy();
    expect(screen.queryByText(/front_setback_ft|max_ground_coverage_pct/)).toBeNull();
  });

  it('omits Non-standard plot note for standard plots while still showing rules', () => {
    const reading: BriefReading = {
      prompt: 'LDA 25x45, 2 storey, 2 bedrooms, kitchen, TV lounge',
      plot: { width_ft: 25, length_ft: 45, label: '5 Marla' },
      storeys: 2,
      assumptions: [],
      feasibility: {
        max_ground_coverage_pct: 75,
        buildable_area_sqft: 875,
      },
    };

    render(
      <BriefReviewGate
        promptText={reading.prompt!}
        reading={reading}
        budgetTier="standard"
        onBudgetTierChange={noop}
        onPromptChange={noop}
        onReAnalyse={noop}
        onBack={noop}
        onApproveAndGenerate={noop}
      />
    );

    expect(screen.getByTestId('brief-rules-applied-card')).toBeTruthy();
    expect(screen.getByText('Ground coverage limit')).toBeTruthy();
    expect(screen.getByText('At most 75%')).toBeTruthy();
    expect(screen.queryByTestId('non-standard-plot-note')).toBeNull();
    // Authority "LDA" was stated in prompt -> no assumed-authority note
    expect(screen.queryByTestId('authority-assumed-note')).toBeNull();
  });

  it('shows yellow Authority assumed note + selector when authority is omitted, and Retry on layout options timeout', () => {
    const onRetry = vi.fn();
    const onAuth = vi.fn();
    const reading: BriefReading = {
      prompt: '36x58, 2 storey, 3 bedrooms, kitchen, TV lounge',
      plot: { width_ft: 36, length_ft: 58 },
      storeys: 2,
      authority_assumed: true,
      rules_applied: {
        authority: 'LDA',
        authority_name: 'LDA Lahore',
        items: [
          { rule: 'Front setback', value: '5 ft', source_clause: 'LDA Clause 2.1.1' },
        ],
      },
    };

    render(
      <BriefReviewGate
        promptText={reading.prompt!}
        reading={reading}
        budgetTier="standard"
        onBudgetTierChange={noop}
        onPromptChange={noop}
        onReAnalyse={noop}
        onBack={noop}
        onApproveAndGenerate={noop}
        layoutOptions={[]}
        onSelectVariant={noop}
        layoutOptionsError="Layout options are taking longer than usual"
        onRetryLayoutOptions={onRetry}
        onAuthorityChange={onAuth}
      />
    );

    expect(screen.getByTestId('authority-assumed-note')).toBeTruthy();
    expect(screen.getByText(/Authority assumed: LDA Lahore\. Please confirm\./i)).toBeTruthy();
    expect(screen.getByText('Layout options are taking longer than usual')).toBeTruthy();
    screen.getByRole('button', { name: 'Retry' }).click();
    expect(onRetry).toHaveBeenCalled();
  });
});
