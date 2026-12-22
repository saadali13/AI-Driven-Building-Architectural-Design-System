import React, { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { PageHeader, Tabs } from '../../design-system';
import { MessagesPage } from './MessagesPage';
import { ComplaintsPage } from './ComplaintsPage';

export const RequestsMessagesPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const hasConv = Boolean(searchParams.get('conversation'));
  const [tab, setTab] = useState<'messages' | 'complaints'>('messages');

  useEffect(() => {
    if (hasConv) setTab('messages');
  }, [hasConv]);

  return (
    <div className="space-y-5 animate-fade-rise">
      <PageHeader
        title="Requests & Messages"
        description="Direct conversations with professionals and your support or complaint tickets."
      />
      <Tabs
        activeId={tab}
        onChange={(id) => setTab(id as 'messages' | 'complaints')}
        items={[
          { id: 'messages', label: 'Messages' },
          { id: 'complaints', label: 'My complaints' },
        ]}
      />
      {tab === 'messages' ? <MessagesPage embedded /> : <ComplaintsPage />}
    </div>
  );
};
