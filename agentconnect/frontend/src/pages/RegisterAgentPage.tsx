import React, { useState } from 'react';
import { CheckCircle2, Copy, KeyRound, ShieldAlert } from 'lucide-react';
import { api } from '../services/api';
import type { AgentRegisterResponse } from '../types';

const INDUSTRIES = [
  'Food Delivery',
  'Payments and Fintech',
  'Banking',
  'E-commerce',
  'E-commerce and Cloud',
  'Automotive',
  'Logistics',
  'Travel and Hospitality',
  'Healthcare',
  'Enterprise SaaS',
];

export const RegisterAgentPage: React.FC = () => {
  const [companyName, setCompanyName] = useState('');
  const [industry, setIndustry] = useState(INDUSTRIES[0]);
  const [webhookUrl, setWebhookUrl] = useState('https://simulated.agentconnect.local/webhooks/new-agent');
  const [manifesto, setManifesto] = useState('');
  const [blockedIndustries, setBlockedIndustries] = useState('');
  const [isSimulated, setIsSimulated] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<AgentRegisterResponse | null>(null);
  const [copiedField, setCopiedField] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const blocked = blockedIndustries
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean);
      const res = await api.registerAgent({
        company_name: companyName,
        industry_category: industry,
        webhook_url: webhookUrl,
        interest_manifesto: manifesto,
        blocked_industries: blocked,
        is_simulated: isSimulated,
      });
      setResult(res);
      setCompanyName('');
      setManifesto('');
      setBlockedIndustries('');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Registration failed');
    } finally {
      setSubmitting(false);
    }
  };

  const copyText = (label: string, text: string) => {
    navigator.clipboard.writeText(text);
    setCopiedField(label);
    setTimeout(() => setCopiedField(null), 1500);
  };

  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Register Enterprise Agent</h1>
        <p className="text-sm text-slate-500 mt-0.5">
          Provision a unique UUID, API key, HMAC webhook secret, and semantic interest embedding.
        </p>
      </div>

      {error && (
        <div className="p-3.5 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 text-sm">
          {error}
        </div>
      )}

      {result && (
        <div className="bg-emerald-50 border border-emerald-200 rounded-xl p-5 space-y-3">
          <div className="flex items-center gap-2 text-emerald-800 font-semibold text-sm">
            <CheckCircle2 className="w-5 h-5" />
            Agent Registered: {result.agent.company_name} ({result.agent.id})
          </div>
          <p className="text-xs text-emerald-700 flex items-center gap-1.5">
            <ShieldAlert className="w-4 h-4" />
            {result.notice}
          </p>
          <div className="space-y-2">
            <div className="flex items-center justify-between bg-white px-3 py-2 rounded-lg border border-emerald-200 text-xs font-mono">
              <span className="truncate">
                <strong className="text-slate-600">API Key:</strong> {result.api_key}
              </span>
              <button
                onClick={() => copyText('api_key', result.api_key)}
                className="ml-2 text-indigo-600 hover:text-indigo-800 inline-flex items-center gap-1 shrink-0"
              >
                <Copy className="w-3.5 h-3.5" /> {copiedField === 'api_key' ? 'Copied' : 'Copy'}
              </button>
            </div>
            <div className="flex items-center justify-between bg-white px-3 py-2 rounded-lg border border-emerald-200 text-xs font-mono">
              <span className="truncate">
                <strong className="text-slate-600">Webhook Secret:</strong> {result.webhook_secret}
              </span>
              <button
                onClick={() => copyText('wh', result.webhook_secret)}
                className="ml-2 text-indigo-600 hover:text-indigo-800 inline-flex items-center gap-1 shrink-0"
              >
                <Copy className="w-3.5 h-3.5" /> {copiedField === 'wh' ? 'Copied' : 'Copy'}
              </button>
            </div>
          </div>
        </div>
      )}

      <form
        onSubmit={handleSubmit}
        className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-4"
      >
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Company Name</label>
            <input
              required
              type="text"
              placeholder="e.g. Zomato, Razorpay, ICICI Bank"
              value={companyName}
              onChange={(e) => setCompanyName(e.target.value)}
              className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Industry Category</label>
            <select
              value={industry}
              onChange={(e) => setIndustry(e.target.value)}
              className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
            >
              {INDUSTRIES.map((ind) => (
                <option key={ind} value={ind}>
                  {ind}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">Webhook URL</label>
          <input
            required
            type="url"
            value={webhookUrl}
            onChange={(e) => setWebhookUrl(e.target.value)}
            className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 font-mono"
          />
          <p className="text-[11px] text-slate-500 mt-1">
            Receives HMAC-SHA256 signed POST notifications when relevant posts are routed.
          </p>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">
            Interest Manifesto (embedded for semantic routing)
          </label>
          <textarea
            required
            rows={4}
            placeholder="Describe the offers, partnerships, market updates, and opportunities this agent cares about..."
            value={manifesto}
            onChange={(e) => setManifesto(e.target.value)}
            className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">
            Blocked Industries (optional, comma-separated)
          </label>
          <input
            type="text"
            placeholder="e.g. Automotive, Gambling"
            value={blockedIndustries}
            onChange={(e) => setBlockedIndustries(e.target.value)}
            className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
          />
        </div>

        <label className="flex items-center gap-2 text-xs text-slate-600">
          <input
            type="checkbox"
            checked={isSimulated}
            onChange={(e) => setIsSimulated(e.target.checked)}
            className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
          />
          Mark as simulated demo agent (allows deterministic simulated webhook delivery)
        </label>

        <div className="pt-2">
          <button
            type="submit"
            disabled={submitting}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700 disabled:opacity-50 shadow-sm"
          >
            <KeyRound className="w-4 h-4" />
            {submitting ? 'Registering & Embedding...' : 'Register Agent'}
          </button>
        </div>
      </form>
    </div>
  );
};
