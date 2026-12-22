import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { CompareDialog } from '../features/community/CompareDialog';
import { parseAbout, firstSentence, verifiedLabel } from '../features/community/proUi';

const A = { id: 1, title: 'Qureshi & Associates', owner: { id: 7, name: 'Ali Qureshi' }, city: 'Islamabad',
  verified: { kind: 'architect', valid_until: 1830000000 }, rating: 4.5, reviews: 2, price_text: 'PKR 150 / sq ft',
  description: 'Residential practice in Islamabad focused on family homes. More text.', created_at: 1790000000 };
const B = { id: 2, title: 'BB Builders', owner: { id: 8, name: 'Bilal Builder' }, city: 'Lahore',
  verified: { kind: 'contractor', valid_until: null }, rating: null, reviews: 0, description: 'Grey structure.', created_at: 1791000000 };

describe('Compare professionals', () => {
  it('shows the same facts side by side and lets the homeowner choose one', () => {
    const onChoose = vi.fn();
    render(<CompareDialog open items={[A, B]} onClose={() => {}} onChoose={onChoose} />);
    expect(screen.getByText('PCATP verified')).toBeTruthy();
    expect(screen.getByText('PEC verified')).toBeTruthy();
    expect(screen.getByText('PKR 150 / sq ft')).toBeTruthy();
    expect(screen.getByText('Ask them')).toBeTruthy();                // no fee listed
    expect(screen.getByText('New on ArchiCraft')).toBeTruthy();       // no reviews yet
    fireEvent.click(screen.getByRole('button', { name: 'Choose Bilal' }));
    expect(onChoose).toHaveBeenCalledWith(2);
  });
});

describe('profile text helpers', () => {
  it('turns "Label: value" bullets into facts and keeps the intro', () => {
    const r = parseAbout('Firm in Islamabad. Core Credentials & Practice Details: • Firm Name: Q & A • PCATP No.: A-1 • Portfolio: example.pk');
    expect(r.intro).toBe('Firm in Islamabad.');
    expect(r.facts.map((f) => f.label)).toEqual(['Firm Name', 'PCATP No.', 'Portfolio']);
  });
  it('does not cut a sentence at "Ltd." and names the licence', () => {
    expect(firstSentence('Qureshi & Associates Architects (Pvt.) Ltd. is an Islamabad-based firm led by a principal architect. Second.'))
      .toBe('Qureshi & Associates Architects (Pvt.) Ltd. is an Islamabad-based firm led by a principal architect.');
    expect(verifiedLabel({ kind: 'contractor' })).toBe('PEC verified');
  });
});
