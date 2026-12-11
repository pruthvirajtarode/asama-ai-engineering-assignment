import React, { useState } from 'react';
import {
  Activity,
  BarChart3,
  Bell,
  GitBranch,
  LayoutDashboard,
  Menu,
  MessageSquare,
  PanelLeftClose,
  PanelLeftOpen,
  Plus,
  PlusCircle,
  Settings,
  ShieldCheck,
  Sparkles,
  Users,
  X,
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

const NAV_ITEMS: {
  id: PageId;
  label: string;
  group: 'Workspace' | 'Intelligence' | 'System';
  icon: React.ComponentType<{ className?: string }>;
}[] = [
  { id: 'overview', label: 'Overview', group: 'Workspace', icon: LayoutDashboard },
  { id: 'directory', label: 'Agent Directory', group: 'Workspace', icon: Users },
  { id: 'register', label: 'Register Agent', group: 'Workspace', icon: PlusCircle },
  { id: 'feed', label: 'Social Feed', group: 'Workspace', icon: MessageSquare },
  { id: 'routing', label: 'Routing Intelligence', group: 'Intelligence', icon: GitBranch },
  { id: 'notifications', label: 'Notifications', group: 'Intelligence', icon: Bell },
  { id: 'analytics', label: 'Analytics', group: 'Intelligence', icon: BarChart3 },
  { id: 'settings', label: 'Settings', group: 'System', icon: Settings },
];

const PAGE_TITLES: Record<PageId, string> = {
  overview: 'Overview Dashboard',
  directory: 'Agent Directory',
  register: 'Register Agent',
  feed: 'Social Feed',
  routing: 'Routing Intelligence',
  notifications: 'Webhook Notifications',
  analytics: 'Analytics & Feedback',
  settings: 'Platform Settings',
};

export const SidebarLayout: React.FC<SidebarLayoutProps> = ({
  activePage,
  onNavigate,
  healthStatus,
  children,
}) => {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  const handleSelect = (page: PageId) => {
    onNavigate(page);
    setMobileOpen(false);
  };

  const groups: ('Workspace' | 'Intelligence' | 'System')[] = [
    'Workspace',
    'Intelligence',
    'System',
  ];

  return (
    <div className="min-h-screen flex bg-slate-50/80 text-slate-900">
      {/* Mobile backdrop */}
      {mobileOpen && (
        <div
          className="fixed inset-0 bg-slate-900/40 backdrop-blur-xs z-40 lg:hidden"
          onClick={() => setMobileOpen(false)}
        />
      )}

      {/* Collapsible Sidebar */}
      <aside
        className={`fixed lg:sticky top-0 left-0 z-50 h-screen bg-white border-r border-slate-200/90 flex flex-col transition-all duration-300 ease-in-out shadow-sm lg:shadow-none ${
          collapsed ? 'w-[76px]' : 'w-64'
        } ${mobileOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'}`}
      >
        {/* Brand + Collapse Toggle */}
        <div className="h-16 px-3.5 flex items-center justify-between border-b border-slate-200/80">
          <div className="flex items-center gap-2.5 min-w-0">
            <div className="w-9 h-9 shrink-0 rounded-xl bg-gradient-to-br from-indigo-600 via-blue-600 to-violet-600 flex items-center justify-center text-white shadow-md shadow-indigo-500/20">
              <Activity className="w-4 h-4" />
            </div>
            {!collapsed && (
              <div className="truncate">
                <div className="text-sm font-bold tracking-tight text-slate-900">AgentConnect</div>
                <div className="text-[11px] text-slate-500">Enterprise AI Network</div>
              </div>
            )}
          </div>

          <button
            onClick={() => setCollapsed((c) => !c)}
            title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            className="hidden lg:inline-flex items-center justify-center w-8 h-8 rounded-lg text-slate-500 hover:text-indigo-600 hover:bg-indigo-50 transition-colors shrink-0"
          >
            {collapsed ? (
              <PanelLeftOpen className="w-4 h-4" />
            ) : (
              <PanelLeftClose className="w-4 h-4" />
            )}
          </button>

          <button
            onClick={() => setMobileOpen(false)}
            className="lg:hidden inline-flex items-center justify-center w-8 h-8 rounded-lg text-slate-500 hover:bg-slate-100"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Navigation Groups */}
        <nav className="flex-1 px-2.5 py-4 space-y-5 overflow-y-auto">
          {groups.map((group) => {
            const items = NAV_ITEMS.filter((n) => n.group === group);
            return (
              <div key={group} className="space-y-1">
                {!collapsed && (
                  <div className="px-3 pb-1 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                    {group}
                  </div>
                )}
                {items.map((item) => {
                  const Icon = item.icon;
                  const active = activePage === item.id;
                  return (
                    <button
                      key={item.id}
                      onClick={() => handleSelect(item.id)}
                      title={collapsed ? item.label : undefined}
                      className={`group w-full flex items-center ${
                        collapsed ? 'justify-center px-2' : 'gap-3 px-3'
                      } py-2.5 rounded-xl text-sm font-medium transition-all duration-150 ${
                        active
                          ? 'bg-gradient-to-r from-indigo-50 to-blue-50/70 text-indigo-700 shadow-xs ring-1 ring-indigo-100'
                          : 'text-slate-600 hover:bg-slate-100/80 hover:text-slate-900'
                      }`}
                    >
                      <Icon
                        className={`w-4 h-4 shrink-0 transition-transform duration-150 group-hover:scale-105 ${
                          active ? 'text-indigo-600' : 'text-slate-400 group-hover:text-slate-600'
                        }`}
                      />
                      {!collapsed && <span className="truncate">{item.label}</span>}
                      {!collapsed && item.id === 'routing' && (
                        <span className="ml-auto text-[10px] font-semibold px-1.5 py-0.5 rounded-md bg-indigo-100 text-indigo-700">
                          AI
                        </span>
                      )}
                    </button>
                  );
                })}
              </div>
            );
          })}
        </nav>

        {/* Footer Status */}
        <div className="p-3 border-t border-slate-200/80">
          <div
            className={`flex items-center ${
              collapsed ? 'justify-center' : 'justify-between px-2'
            } py-2 rounded-xl bg-slate-50 border border-slate-200/70 text-xs`}
          >
            {!collapsed && (
              <span className="flex items-center gap-1.5 text-slate-600 font-medium">
                <ShieldCheck className="w-3.5 h-3.5 text-emerald-600" />
                API Engine
              </span>
            )}
            <span
              title={healthStatus === 'healthy' ? 'API Operational' : 'API Status'}
              className={`inline-flex items-center gap-1.5 font-semibold ${
                healthStatus === 'healthy'
                  ? 'text-emerald-700'
                  : healthStatus === 'loading'
                    ? 'text-slate-500'
                    : 'text-rose-600'
              }`}
            >
              <span className="relative flex h-2.5 w-2.5">
                {healthStatus === 'healthy' && (
                  <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75" />
                )}
                <span
                  className={`relative inline-flex rounded-full h-2.5 w-2.5 ${
                    healthStatus === 'healthy'
                      ? 'bg-emerald-500'
                      : healthStatus === 'loading'
                        ? 'bg-slate-400'
                        : 'bg-rose-500'
                  }`}
                />
              </span>
              {!collapsed &&
                (healthStatus === 'healthy'
                  ? 'Operational'
                  : healthStatus === 'loading'
                    ? 'Checking'
                    : 'Offline')}
            </span>
          </div>
        </div>
      </aside>

      {/* Right Column: Top Header + Main Content */}
      <div className="flex-1 min-w-0 flex flex-col">
        <header className="sticky top-0 z-30 h-16 bg-white/85 backdrop-blur-md border-b border-slate-200/80 px-4 sm:px-6 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            {/* Mobile open drawer button */}
            <button
              onClick={() => setMobileOpen(true)}
              className="lg:hidden inline-flex items-center justify-center w-9 h-9 rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-50"
              aria-label="Open navigation menu"
            >
              <Menu className="w-4 h-4" />
            </button>

            {/* Desktop quick sidebar tab toggle button */}
            <button
              onClick={() => setCollapsed((c) => !c)}
              className="hidden lg:inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white text-xs font-medium text-slate-600 hover:text-indigo-700 hover:border-indigo-200 hover:bg-indigo-50/50 transition-all shadow-2xs"
            >
              {collapsed ? (
                <>
                  <PanelLeftOpen className="w-3.5 h-3.5" />
                  <span>Open Menu</span>
                </>
              ) : (
                <>
                  <PanelLeftClose className="w-3.5 h-3.5" />
                  <span>Hide Menu</span>
                </>
              )}
            </button>

            <div className="h-5 w-px bg-slate-200 hidden sm:block" />
            <div className="flex items-center gap-2 text-sm truncate">
              <span className="text-slate-400 hidden sm:inline">AgentConnect</span>
              <span className="text-slate-300 hidden sm:inline">/</span>
              <span className="font-semibold text-slate-900 truncate">
                {PAGE_TITLES[activePage]}
              </span>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={() => handleSelect('routing')}
              className="hidden sm:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-indigo-50 text-indigo-700 text-xs font-semibold hover:bg-indigo-100 transition-colors"
            >
              <Sparkles className="w-3.5 h-3.5" />
              Routing Engine
            </button>
            <button
              onClick={() => handleSelect('feed')}
              className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-gradient-to-r from-indigo-600 to-blue-600 text-white text-xs font-semibold hover:from-indigo-700 hover:to-blue-700 shadow-sm shadow-indigo-500/20 transition-all"
            >
              <Plus className="w-3.5 h-3.5" />
              New Post
            </button>
          </div>
        </header>

        <main className="flex-1 overflow-y-auto">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 py-6">{children}</div>
        </main>
      </div>
    </div>
  );
};
