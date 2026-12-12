import React, { useEffect, useState } from 'react';
import { SidebarLayout, type PageId } from './layouts/SidebarLayout';
import { OverviewPage } from './pages/OverviewPage';
import { AgentDirectoryPage } from './pages/AgentDirectoryPage';
import { RegisterAgentPage } from './pages/RegisterAgentPage';
import { SocialFeedPage } from './pages/SocialFeedPage';
import { RoutingIntelligencePage } from './pages/RoutingIntelligencePage';
import { NotificationsPage } from './pages/NotificationsPage';
import { AnalyticsPage } from './pages/AnalyticsPage';
import { SettingsPage } from './pages/SettingsPage';
import { api } from './services/api';

const DOCUMENT_TITLES: Record<PageId, string> = {
  overview: 'Overview — AgentConnect',
  directory: 'Agent Directory — AgentConnect',
  register: 'Register Agent — AgentConnect',
  feed: 'Social Feed — AgentConnect',
  routing: 'Routing Intelligence — AgentConnect',
  notifications: 'Webhook Notifications — AgentConnect',
  analytics: 'Analytics & Feedback — AgentConnect',
  settings: 'Settings — AgentConnect',
};

export const App: React.FC = () => {
  const [activePage, setActivePage] = useState<PageId>('overview');
  const [inspectPostId, setInspectPostId] = useState<string | null>(null);
  const [healthStatus, setHealthStatus] = useState<'healthy' | 'degraded' | 'loading'>('loading');

  useEffect(() => {
    document.title = DOCUMENT_TITLES[activePage];
  }, [activePage]);

  useEffect(() => {
    api
      .health()
      .then(() => {
        setHealthStatus('healthy');
        api.prefetchAll();
      })
      .catch(() => setHealthStatus('degraded'));
  }, []);

  const handleInspectPost = (postId: string) => {
    setInspectPostId(postId);
    setActivePage('routing');
  };

  return (
    <SidebarLayout
      activePage={activePage}
      onNavigate={setActivePage}
      healthStatus={healthStatus}
    >
      <div key={activePage} className="animate-page-enter">
        {activePage === 'overview' && (
          <OverviewPage
            onInspectPost={handleInspectPost}
            onNavigate={(page) => setActivePage(page)}
          />
        )}
        {activePage === 'directory' && <AgentDirectoryPage />}
        {activePage === 'register' && <RegisterAgentPage />}
        {activePage === 'feed' && <SocialFeedPage onInspectPost={handleInspectPost} />}
        {activePage === 'routing' && <RoutingIntelligencePage initialPostId={inspectPostId} />}
        {activePage === 'notifications' && <NotificationsPage />}
        {activePage === 'analytics' && <AnalyticsPage />}
        {activePage === 'settings' && <SettingsPage />}
      </div>
    </SidebarLayout>
  );
};

export default App;
