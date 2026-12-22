import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import DesignCostPanel from '../components/architectural/DesignCostPanel';

const cost = {
  city: 'Lahore', tier: 'standard', quantities: {}, notes: [],
  boq: [{ group: 'Grey structure', item: 'Bricks', quantity: 1000, unit: 'nos', rate_pkr: 18, amount_pkr: 18000,
    rate_source: 'cost_001', quantity_basis: 'walls' }],
  summary: { grey_structure_materials_pkr: 1e6, labour_pkr: 5e5, finishing_pkr: 2e6, contingency_pct: 5,
    contingency_pkr: 1e5, grand_total_pkr: 39_300_000, covered_sqft: 2430, per_sqft_pkr: 6000,
    basement_pkr: 18_200_000, basement_sqft: 2430 },
  cross_check: { market_turnkey_rate_pkr_per_sqft: 8000, market_turnkey_total_pkr: 2e7, rate_source: 'cost_010',
    difference_pct: -10, range_pkr: [19_300_000, 25_900_000] as [number, number], median_pkr: 22_000_000,
    sources_note: 'No live scraping.',
    sources: [
      { source: 'Zameen construction calculator', url: 'https://www.zameen.com/construction-calculator.html',
        city: 'Lahore', tier: 'standard', rate_date: '2026-10', rate_pkr_per_sqft: 7950, total_pkr: 19_300_000,
        formula: '2,430 sq ft x PKR 7,950 per sq ft', exact_match: true },
      { source: 'Bad link site', url: 'javascript:alert(1)', rate_pkr_per_sqft: 9000, total_pkr: 21_870_000,
        formula: '2,430 sq ft x PKR 9,000 per sq ft' },
    ] },
};

describe('DesignCostPanel', () => {
  it('lists every market website with its formula, and shows the basement', () => {
    render(<DesignCostPanel cost={cost} />);
    expect(screen.getByText('Estimated cost from construction websites')).toBeTruthy();
    const link = screen.getByRole('link', { name: /Zameen construction calculator/ });
    expect(link.getAttribute('href')).toBe('https://www.zameen.com/construction-calculator.html');
    expect(link.getAttribute('rel')).toContain('noopener');
    expect(screen.getByText('2,430 sq ft x PKR 7,950 per sq ft')).toBeTruthy();
    expect(screen.getByText('same city and finish')).toBeTruthy();
    // a non-https link is shown as text, never as a link
    expect(screen.queryByRole('link', { name: /Bad link site/ })).toBeNull();
    expect(screen.getByText('Basement')).toBeTruthy();
  });
});
