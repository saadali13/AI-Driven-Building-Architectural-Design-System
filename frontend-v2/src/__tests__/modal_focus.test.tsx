import { describe, it, expect } from 'vitest';
import React, { useState } from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { ConfirmActionModal } from '../features/admin/components/ConfirmActionModal';

function Page() {
  const [msg, setMsg] = useState('');
  return (
    <ConfirmActionModal open onClose={() => {}} title="Listing decision: approve" description="Provide an audit reason."
      confirmLabel="Confirm" onConfirm={async () => {}}
      extraContent={<textarea aria-label="owner message" value={msg} onChange={(e) => setMsg(e.target.value)} />} />
  );
}

describe('Modal keeps focus while typing', () => {
  it('the field being typed in keeps focus after every keystroke', () => {
    render(<Page />);
    const reason = screen.getByLabelText('Audit reason (required)') as HTMLTextAreaElement;
    reason.focus();
    for (const v of ['a', 'ap', 'app', 'appro', 'approved']) {
      fireEvent.change(reason, { target: { value: v } });
      expect(document.activeElement).toBe(reason);
    }
    const msg = screen.getByLabelText('owner message');
    msg.focus();
    fireEvent.change(msg, { target: { value: 'Welcome' } });
    fireEvent.change(msg, { target: { value: 'Welcome aboard' } });
    expect(document.activeElement).toBe(msg);
  });
});
