import React, { useEffect, useState } from 'react';
import { KeyRound, Save, Shield, Wifi } from 'lucide-react';
import { api } from '../services/api';
import type { AppSettings } from '../types/studio';
import { ModeBadge, SectionHeader } from '../components/StatusBadges';

export function SettingsPage({ onRefresh }: { onRefresh: () => Promise<void> }) {
  const [settings, setSettings] = useState<AppSettings | null>(null);
  const [aiProvider, setAiProvider] = useState('auto');
  const [geminiModel, setGeminiModel] = useState('gemini-2.5-flash');
  const [apiKeyInput, setApiKeyInput] = useState('');
  const [sandboxMode, setSandboxMode] = useState('auto');
  const [timeoutSec, setTimeoutSec] = useState(20);
  const [statusMsg, setStatusMsg] = useState('');
  const [busy, setBusy] = useState(false);

  const load = async () => {
    const s = await api.getSettings();
    setSettings(s);
    setAiProvider(s.ai_provider);
    setGeminiModel(s.gemini_model);
    setSandboxMode(s.sandbox_mode);
    setTimeoutSec(s.sandbox_timeout_seconds);
  };

  useEffect(() => {
    load();
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      const updated = await api.updateSettings({
        ai_provider: aiProvider,
        gemini_model: geminiModel,
        gemini_api_key: apiKeyInput.trim() || undefined,
        sandbox_mode: sandboxMode,
        sandbox_timeout_seconds: timeoutSec,
      });
      setSettings(updated);
      setApiKeyInput('');
      await onRefresh();
      setStatusMsg('Settings saved securely to backend database.');
    } catch (err) {
      setStatusMsg(err instanceof Error ? err.message : 'Failed to save settings.');
    } finally {
      setBusy(false);
    }
  };

  const handleClearKey = async () => {
    setBusy(true);
    try {
      const updated = await api.updateSettings({ clear_api_key: true });
      setSettings(updated);
      await onRefresh();
      setStatusMsg('Gemini API key cleared. Switched to explicit DEMO MODE.');
    } finally {
      setBusy(false);
    }
  };

  const handleTestAi = async () => {
    setBusy(true);
    try {
      const res = await api.testAiConnection();
      setStatusMsg(res.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Settings & API Configuration"
        subtitle="Configure Gemini API credentials, Demo Mode fallback, isolated sandbox limits, and database status."
        action={
          <button
            onClick={handleTestAi}
            disabled={busy}
            className="inline-flex items-center gap-2 rounded-xl border border-cyan-500/40 bg-cyan-500/15 px-4 py-2 text-xs font-semibold text-cyan-200 hover:bg-cyan-500/25"
          >
            <Wifi className="h-3.5 w-3.5" /> Test AI Connection
          </button>
        }
      />

      {statusMsg && (
        <div className="rounded-xl border border-cyan-500/30 bg-cyan-500/10 px-4 py-3 text-xs text-cyan-200">
          {statusMsg}
        </div>
      )}

      <form onSubmit={handleSave} className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="glass-card rounded-2xl p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-white flex items-center gap-2">
              <KeyRound className="h-4 w-4 text-cyan-400" /> AI Provider Configuration
            </h3>
            <ModeBadge mode={settings?.effective_ai_mode} />
          </div>

          <div>
            <label className="block text-xs text-slate-400 mb-1">Provider Mode</label>
            <select
              value={aiProvider}
              onChange={(e) => setAiProvider(e.target.value)}
              className="w-full rounded-xl bg-slate-900 border border-slate-700 px-3 py-2 text-xs text-white"
            >
              <option value="auto">Auto (Gemini if API Key configured, else Demo Mode)</option>
              <option value="gemini">Gemini Live</option>
              <option value="demo">Explicit Demo Mode (Deterministic AST)</option>
            </select>
          </div>

          <div>
            <label className="block text-xs text-slate-400 mb-1">Gemini Model</label>
            <input
              type="text"
              value={geminiModel}
              onChange={(e) => setGeminiModel(e.target.value)}
              className="w-full rounded-xl bg-slate-900 border border-slate-700 px-3 py-2 text-xs font-mono text-white"
            />
          </div>

          <div>
            <label className="block text-xs text-slate-400 mb-1">
              Gemini API Key {settings?.has_gemini_key ? `(Stored: ${settings.gemini_key_masked})` : '(Not set)'}
            </label>
            <input
              type="password"
              placeholder="Paste GEMINI_API_KEY (never exposed to browser)"
              value={apiKeyInput}
              onChange={(e) => setApiKeyInput(e.target.value)}
              className="w-full rounded-xl bg-slate-900 border border-slate-700 px-3 py-2 text-xs text-white"
            />
            {settings?.has_gemini_key && (
              <button
                type="button"
                onClick={handleClearKey}
                className="mt-2 text-[11px] text-rose-400 hover:text-rose-300"
              >
                Clear stored API key
              </button>
            )}
          </div>
        </div>

        <div className="glass-card rounded-2xl p-5 space-y-4">
          <h3 className="text-sm font-semibold text-white flex items-center gap-2">
            <Shield className="h-4 w-4 text-emerald-400" /> Sandbox &amp; Database Runtime
          </h3>

          <div>
            <label className="block text-xs text-slate-400 mb-1">Sandbox Engine</label>
            <select
              value={sandboxMode}
              onChange={(e) => setSandboxMode(e.target.value)}
              className="w-full rounded-xl bg-slate-900 border border-slate-700 px-3 py-2 text-xs text-white"
            >
              <option value="auto">Auto (Docker if available, else Isolated Subprocess)</option>
              <option value="docker">Docker Container</option>
              <option value="subprocess">Isolated Subprocess</option>
            </select>
            <p className="text-[11px] text-slate-500 mt-1">
              Host Docker Status: {settings?.docker_available ? 'Available' : 'Not detected (using isolated subprocess)'}
            </p>
          </div>

          <div>
            <label className="block text-xs text-slate-400 mb-1">Execution Timeout (seconds)</label>
            <input
              type="number"
              min={3}
              max={120}
              value={timeoutSec}
              onChange={(e) => setTimeoutSec(Number(e.target.value))}
              className="w-full rounded-xl bg-slate-900 border border-slate-700 px-3 py-2 text-xs text-white"
            />
          </div>

          <div className="rounded-xl bg-slate-900/70 border border-slate-800 p-3 text-xs">
            <div className="text-slate-400">Database Backend</div>
            <div className="font-mono text-slate-200 mt-1">{settings?.database_url_masked || 'sqlite:///./data/team_bsr_studio.db'}</div>
          </div>

          <button
            type="submit"
            disabled={busy}
            className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-cyan-500 py-2.5 text-xs font-semibold text-white hover:brightness-110 disabled:opacity-50"
          >
            <Save className="h-4 w-4" /> Save Configuration
          </button>
        </div>
      </form>
    </div>
  );
}
