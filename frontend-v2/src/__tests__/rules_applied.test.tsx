import React from 'react';
import { describe, it, expect } from 'vitest';
import { MemoryRouter } from 'react-router-dom';
import { render, screen, fireEvent } from '@testing-library/react';
import { RulesAppliedPanel, type RulesAppliedReport } from '../features/workspace/RulesAppliedPanel';

const SAMPLE_REPORT: RulesAppliedReport = {
  authority: 'CDA',
  city: 'Islamabad',
  source_quality: '2 of 3 verified',
  items: [
    {
      label: 'Front setback',
      required: 20,
      design: 20,
      unit: 'ft',
      met: true,
      rule_id: 'cda_front_1k',
      document: 'CDA Residential Building Regulations',
      clause: 'Clause 4.2',
      page: 12,
      quote: 'Minimum front open space shall be 20 feet for 1 Kanal plots.',
      status: 'verified',
      status_label: 'Verified',
      verified: true,
      links: {
        official: 'https://www.cda.gov.pk/bylaws.pdf',
        search: 'https://www.google.com/search?q=cda+front+setback',
      },
    },
    {
      label: 'Rear setback',
      required: 10,
      design: 10,
      unit: 'ft',
      met: true,
      rule_id: 'cda_rear_1k',
      document: 'CDA Table Row 7',
      clause: 'Table 2',
      page: 14,
      quote: 'Rear setback 10 ft from boundary.',
      status: 'needs_check',
      status_label: 'Needs check',
      verified: false,
      links: {
        search: 'https://www.google.com/search?q=cda+rear+setback',
      },
    },
    {
      label: 'Minimum stair width',
      required: 3.5,
      design: 3.5,
      unit: 'ft',
      met: true,
      rule_id: 'eng_stair_min',
      document: 'Engineering default',
      status: 'engineering_default',
      status_label: 'Engineering default',
      verified: false,
      links: {
        search: 'https://www.google.com/search?q=stair+width',
      },
    },
  ],
  note: 'Some CDA table rows were parsed automatically and need human verification.',
  warnings: ['Verify corner plot chamfer before final submission.'],
};

describe('RulesAppliedPanel (R3h)', () => {
  it('renders verified, needs-check, and engineering default lines with badges, quotes, and links', () => {
    render(
      <MemoryRouter>
        <RulesAppliedPanel initialReport={SAMPLE_REPORT} isAdmin />
      </MemoryRouter>
    );

    expect(screen.getByText('Front setback')).toBeTruthy();
    expect(screen.getByText('Rear setback')).toBeTruthy();
    expect(screen.getByText('Minimum stair width')).toBeTruthy();

    expect(screen.getByText('Verified')).toBeTruthy();
    expect(screen.getByText('Needs check')).toBeTruthy();
    expect(screen.getAllByText('Engineering default').length).toBeGreaterThanOrEqual(1);

    const official = screen.getByRole('link', { name: /official document/i });
    expect(official.getAttribute('href')).toBe('https://www.cda.gov.pk/bylaws.pdf');
    expect(official.getAttribute('target')).toBe('_blank');

    expect(screen.getAllByRole('link', { name: /search online/i }).length).toBe(3);

    const adminLinks = screen.getAllByRole('link', { name: /open in admin console/i });
    expect(adminLinks[0].getAttribute('href')).toBe('/admin/regulations?q=cda_front_1k&authority=CDA');

    fireEvent.click(screen.getAllByRole('button', { name: /show quote/i })[0]);
    expect(screen.getByText(/Minimum front open space shall be 20 feet/)).toBeTruthy();

    expect(screen.getByText(/Some CDA table rows were parsed automatically/)).toBeTruthy();
    expect(screen.getByText(/Verify corner plot chamfer/)).toBeTruthy();
  });
});
