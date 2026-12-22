import { describe, it, expect } from 'vitest';
import { workspaceBackLink } from '../layouts/WorkspaceLayout';

describe('Back from a design goes to a page the role may open', () => {
  it.each([
    ['customer', '/app/homeowner/projects', 'Projects'],
    ['architect', '/app/architect/reviews', 'Client Designs'],
    ['contractor', '/app/contractor/projects', 'Client Designs'],
    ['provider', '/app/provider/projects', 'Client Designs'],
    ['admin', '/admin/projects', 'Projects'],
  ])('%s -> %s', (role, to, label) => {
    expect(workspaceBackLink(role)).toEqual({ to, label });
  });
});
