import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button, Modal } from '../design-system';
import { useAuth } from '../auth/useAuth';

import { UPGRADE_EVENT, type UpgradeDetail } from '../services/upgrade';

/** One dialog for the whole app: "this needs a paid plan" + a way to the plans, never a red error. */
export const UpgradePrompt: React.FC = () => {
  const [detail, setDetail] = useState<UpgradeDetail | null>(null);
  const navigate = useNavigate();
  const { user } = useAuth();

  useEffect(() => {
    const onUpgrade = (ev: Event) => setDetail((ev as CustomEvent<UpgradeDetail>).detail || { message: '' });
    window.addEventListener(UPGRADE_EVENT, onUpgrade);
    return () => window.removeEventListener(UPGRADE_EVENT, onUpgrade);
  }, []);

  const role = user?.role && user.role !== 'admin' ? user.role : 'homeowner';
  return (
    <Modal
      open={detail !== null}
      onClose={() => setDetail(null)}
      title="Available on a paid plan"
      description={detail?.message || 'This feature is part of a paid plan.'}
      size="sm"
      footer={
        <>
          <Button variant="secondary" size="sm" onClick={() => setDetail(null)}>
            Not now
          </Button>
          <Button
            size="sm"
            onClick={() => {
              setDetail(null);
              navigate(`/app/${role}/billing`);
            }}
          >
            See plans
          </Button>
        </>
      }
    >
      <p className="text-xs text-[var(--muted)]">
        Paid plans also raise your daily design limit and give PDF drawings without the free-plan band.
      </p>
    </Modal>
  );
};

export default UpgradePrompt;
