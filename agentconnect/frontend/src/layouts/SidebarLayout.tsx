import React from 'react';
import {
  Activity,
  BarChart3,
  Bell,
  GitBranch,
  LayoutDashboard,
  MessageSquare,
  PlusCircle,
  Settings,
  ShieldCheck,
  Users,
} from 'lucide-react';

export type PageId =
  | 'overview'
  | 'directory'
  | 'register'
  | 'feed'
  | 'routing'
  | 'notifications'
  | 'analytics'
  | 'settings';

interface SidebarLayoutProps {
  activePage: PageId;
  onNavigate: (page: PageId) => void;
  healthStatus: 'healthy' | 'degraded' | 'loading';
  children: React.ReactNode;
}

const NAV_ITEMS: { id: PageId; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'directory', label: 'Agent Directory', icon: Users },
  { id: 'register', label: 'Register Agent', icon: PlusCircle },
  { id: 'feed', label: 'Social Feed', icon: MessageSquare },
  { id: 'routing', label: 'Routing Intelligence', icon: GitBranch },
  { id: 'notifications', label: 'Notifications', icon: Bell },
  { id: 'analytics', label: 'Analytics', icon: BarChart3 },
  { id: 'settings', label: 'Settings', icon: Settings },
];

export const SidebarLayout: React.FC<SidebarLayoutProps> = ({
  activePage,
  onNavigate,
  healthStatus,
  children,
}) => {
  return (
    <div className="min-h-screen flex bg-slate-50 text-slate-900">
      {/* Sidebar */}
      <aside className="w-64 shrink-0 bg-white border-r border-slate-200 flex flex-col">
        <div className="h-16 px-5 flex items-center gap-2.5 border-b border-slate-200">
          <div className="w-8 h-8 rounded-lg bg-indigo-600 flex items-center justify-center text-white font-semibold shadow-sm">
            <Activity className="w-4 h-4" />
          </div>
          <div>
            <div className="text-sm font-semibold tracking-tight text-slate-900">AgentConnect</div>
            <div className="text-[11px] text-slate-500">Enterprise AI Agent Network</div>
          </div>
        </div>

        <nav className="flex-1 p-3 space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activePage === item.id;
            return (
              <button
                key={item.id}
                onClick={() => onNavigate(item.id)}
                className={`w-full flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
                  active
                    ? 'bg-indigo-50 text-indigo-700'
                    : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                }`}
              >
                <Icon className={`w-4 h-4 ${active ? 'text-indigo-600' : 'text-slate-400'}`} />
                {item.label}
              </button>
            );
          })}
        </nav>

        <div className="p-4 border-t border-slate-200">
          <div className="flex items-center justify-between text-xs">
            <span className="flex items-center gap-1.5 text-slate-600">
              <ShieldCheck className="w-3.5 h-3.5 text-emerald-600" />
              API Status
            </span>
            <span
              className={`inline-flex items-center gap-1.5 font-medium ${
                healthStatus === 'healthy'
                  ? 'text-emerald-700'
                  : healthStatus === 'loading'
                    ? 'text-slate-500'
                    : 'text-rose-600'
              }`}
            >
              <span
                className={`w-2 h-2 rounded-full ${
                  healthStatus === 'healthy'
                    ? 'bg-emerald-500'
                    : healthStatus === 'loading'
                      ? 'bg-slate-400'
                      : 'bg-rose-500'
                }`}
              />
              {healthStatus === 'healthy'
                ? 'Operational'
                : healthStatus === 'loading'
                  ? 'Checking'
                  : 'Offline'}
            </span>
          </div>
        </div>
      </aside>

      {/* Main content */}
      <main className="flex-1 min-w-0 overflow-y-auto">
        <div className="max-w-7xl mx-auto px-6 py-7">{children}</div>
      </main>
    </div>
  );
};
