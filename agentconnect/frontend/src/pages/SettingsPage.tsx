import React, { useEffect, useState } from 'react';
import { Save, ShieldCheck } from 'lucide-react';
import { api } from '../services/api';
import type { PlatformSettings } from '../types';

export const SettingsPage: React.FC = () => {
  const cachedSettings = api.peek<PlatformSettings>('/settings');
  const [settings, setSettings] = useState<PlatformSettings | null>(cachedSettings);
  const [threshold, setThreshold] = useState(cachedSettings?.routing_threshold ?? 0.75);
  const [topK, setTopK] = useState(cachedSettings?.routing_top_k ?? 50);
  const [maxNotifs, setMaxNotifs] = useState(cachedSettings?.routing_max_notifications ?? 5);
  const [timeoutSec, setTimeoutSec] = useState(cachedSettings?.webhook_timeout_seconds ?? 5);
  const [maxRetries, setMaxRetries] = useState(cachedSettings?.webhook_max_retries ?? 3);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    api.getSettings().then((s) => {
      setSettings(s);
      setThreshold(s.routing_threshold);
      setTopK(s.routing_top_k);
      setMaxNotifs(s.routing_max_notifications);
      setTimeoutSec(s.webhook_timeout_seconds);
      setMaxRetries(s.webhook_max_retries);
    });
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const updated = await api.updateSettings({
        routing_threshold: threshold,
        routing_top_k: topK,
        routing_max_notifications: maxNotifs,
        webhook_timeout_seconds: timeoutSec,
        webhook_max_retries: maxRetries,
      });
      setSettings(updated);
      setSaved(true);
      setTimeout(() => setSaved(false), 2000);
    } finally {
      setSaving(false);
    }
  };

  if (!settings) {
    return <div className="text-sm text-slate-500">Loading settings...</div>;
  }

  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Platform Settings</h1>
        <p className="text-sm text-slate-500 mt-0.5">
          Configure routing thresholds, notification policies, and inspect active AI providers. Secrets are never exposed to the client.
        </p>
      </div>

      {/* Read-only runtime info */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
        <div>
          <div className="text-xs text-slate-500">Embedding Provider & Model</div>
          <div className="font-mono text-xs text-slate-900 mt-1">
            {settings.embedding_provider} · {settings.embedding_model}
          </div>
        </div>
        <div>
          <div className="text-xs text-slate-500">Reranker Provider & Model</div>
          <div className="font-mono text-xs text-slate-900 mt-1">
            {settings.reranker_provider} · {settings.reranker_model}
          </div>
        </div>
        <div>
          <div className="text-xs text-slate-500">Database & Queue</div>
          <div className="font-mono text-xs text-slate-900 mt-1">
            {settings.database_dialect} · Celery: {settings.celery_enabled ? 'enabled' : 'in-process fallback'}
          </div>
        </div>
        <div>
          <div className="text-xs text-slate-500">Security & LLM Status</div>
          <div className="flex items-center gap-2 mt-1 text-xs">
            <span className="inline-flex items-center gap-1 text-emerald-700 font-medium">
              <ShieldCheck className="w-3.5 h-3.5" /> HMAC-SHA256 Active
            </span>
            <span className="text-slate-400">·</span>
            <span className="text-slate-600">
              OpenAI: {settings.openai_configured ? 'Configured (server-side)' : 'Disabled'}
            </span>
          </div>
        </div>
      </div>

      {/* Editable routing & webhook thresholds */}
      <form
        onSubmit={handleSave}
        className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-4"
      >
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-slate-900">Routing & Delivery Thresholds</h2>
          {saved && (
            <span className="text-xs font-medium text-emerald-700 bg-emerald-50 px-2.5 py-1 rounded-full">
              Settings saved
            </span>
          )}
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Relevance Threshold (0.10–0.99)
            </label>
            <input
              type="number"
              step="0.01"
              min="0.1"
              max="0.99"
              value={threshold}
              onChange={(e) => setThreshold(parseFloat(e.target.value))}
              className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg font-mono"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Vector Top-K Candidates
            </label>
            <input
              type="number"
              min="1"
              max="200"
              value={topK}
              onChange={(e) => setTopK(parseInt(e.target.value, 10))}
              className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg font-mono"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Max Notifications / Post
            </label>
            <input
              type="number"
              min="1"
              max="25"
              value={maxNotifs}
              onChange={(e) => setMaxNotifs(parseInt(e.target.value, 10))}
              className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg font-mono"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Webhook Timeout (seconds)
            </label>
            <input
              type="number"
              step="0.5"
              min="1"
              max="30"
              value={timeoutSec}
              onChange={(e) => setTimeoutSec(parseFloat(e.target.value))}
              className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg font-mono"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Max Webhook Retries
            </label>
            <input
              type="number"
              min="0"
              max="10"
              value={maxRetries}
              onChange={(e) => setMaxRetries(parseInt(e.target.value, 10))}
              className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg font-mono"
            />
          </div>
        </div>

        <div className="pt-2">
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700 disabled:opacity-50"
          >
            <Save className="w-4 h-4" />
            {saving ? 'Saving...' : 'Save Configuration'}
          </button>
        </div>
      </form>
    </div>
  );
};
