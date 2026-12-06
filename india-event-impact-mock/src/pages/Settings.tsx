import { Card, CardHeader, CardTitle, CardDescription, CardContent, Button, Badge, Input, Skeleton } from '@/components';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/Tabs';
import { ArrowLeft, Plus, Trash2, Key, Zap, SlidersHorizontal, RefreshCw } from 'lucide-react';
import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { apiClient } from '@/api/client';
import { useToast } from '@/components/Toast';
import type { KeyStatus, ModelStatus } from '@/types';

export function Settings() {
  const navigate = useNavigate();
  const { addToast } = useToast();
  const [activeTab, setActiveTab] = useState<'keys' | 'models' | 'general'>('keys');
  const [keys, setKeys] = useState<KeyStatus[]>([]);
  const [models, setModels] = useState<ModelStatus[]>([]);
  const [newKeyAlias, setNewKeyAlias] = useState('');
  const [newKeySecret, setNewKeySecret] = useState('');
  const [loading, setLoading] = useState(true);

  const loadData = async () => {
    setLoading(true);
    try {
      const [keysData, modelsRes] = await Promise.all([
        apiClient.fetchKeyStats(),
        apiClient.fetchModels(),
      ]);
      setKeys(keysData || []);
      setModels(modelsRes.models || []);
    } catch (e: any) {
      addToast({ type: 'error', title: 'Backend unreachable', message: e.message || 'Could not load gateway settings' });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleTestKey = async (alias: string) => {
    addToast({ type: 'info', title: 'Testing OpenRouter key...', message: alias, duration: 2000 });
    try {
      const result = await apiClient.testKey(alias);
      if (result.success) {
        addToast({ type: 'success', title: 'Key test passed', message: `${alias} — ${result.latency_ms}ms` });
      } else {
        addToast({ type: 'error', title: 'Key test failed', message: result.error || 'Unknown error' });
      }
    } catch (e: any) {
      addToast({ type: 'error', title: 'Test request error', message: e.message });
    }
  };

  const handleAddKey = async () => {
    if (!newKeyAlias.trim() || !newKeySecret.trim()) {
      addToast({ type: 'error', title: 'Missing fields', message: 'Provide both alias and OpenRouter API key.' });
      return;
    }
    try {
      await apiClient.addKey(newKeyAlias.trim(), newKeySecret.trim());
      setNewKeyAlias('');
      setNewKeySecret('');
      addToast({ type: 'success', title: 'Key added to runtime pool', message: newKeyAlias });
      loadData();
    } catch (e: any) {
      addToast({ type: 'error', title: 'Failed to add key', message: e.message });
    }
  };

  const handleRemoveKey = async (alias: string) => {
    try {
      await apiClient.deleteKey(alias);
      setKeys((prev) => prev.filter((k) => k.alias !== alias));
      addToast({ type: 'success', title: 'Key removed', message: alias });
    } catch (e: any) {
      addToast({ type: 'error', title: 'Failed to remove key', message: e.message });
    }
  };

  const handleClearLocalUiCache = () => {
    sessionStorage.clear();
    addToast({ type: 'success', title: 'Draft state cleared', message: 'Cleared UI session drafts (SQLite reports preserved).' });
  };

  const statusBadges = {
    ok: 'bg-bucket-positive-bg text-bucket-positive',
    cooling_down: 'bg-bucket-negative-bg text-bucket-negative',
    exhausted: 'bg-bucket-danger-bg text-bucket-danger',
    dead: 'bg-surface-2 text-text-muted',
  };

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div className="flex items-center justify-between gap-4 mb-4">
        <div className="flex items-center gap-4">
          <Button variant="ghost" size="icon" onClick={() => navigate(-1)} aria-label="Go back">
            <ArrowLeft className="h-5 w-5" />
          </Button>
          <div>
            <h1 className="text-display text-2xl font-bold text-text">Gateway & System Settings</h1>
            <p className="text-text-muted">Live OpenRouter API key pool, free-tier model catalogue, and local session preferences</p>
          </div>
        </div>
        <Button variant="outline" size="sm" onClick={loadData} disabled={loading}>
          <RefreshCw className={`h-4 w-4 mr-1 ${loading ? 'animate-spin' : ''}`} /> Refresh
        </Button>
      </div>

      <Tabs defaultValue="keys" value={activeTab} onChange={(v) => setActiveTab(v as any)} variant="pills" className="mb-6">
        <TabsList aria-label="Settings tabs">
          <TabsTrigger value="keys"><Key className="h-4 w-4 mr-1" /> API Keys</TabsTrigger>
          <TabsTrigger value="models"><Zap className="h-4 w-4 mr-1" /> Free-Tier Models</TabsTrigger>
          <TabsTrigger value="general"><SlidersHorizontal className="h-4 w-4 mr-1" /> Preferences</TabsTrigger>
        </TabsList>

        <TabsContent value="keys">
          <Card variant="default" padding="lg">
            <CardHeader>
              <CardTitle>Live OpenRouter Key Pool</CardTitle>
              <CardDescription>
                Free-tier API keys rotated automatically via sliding-window RPM & daily cap tracking.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {loading && keys.length === 0 ? (
                <div className="space-y-2 py-2">
                  <Skeleton variant="text" lines={3} />
                </div>
              ) : keys.length === 0 ? (
                <div className="p-4 bg-surface-2 rounded-lg text-sm text-text-muted">
                  No OpenRouter API keys currently configured in <code>backend/.env</code> or runtime pool. The engine operates automatically in Deterministic Indian Macro KB mode, or you can add a free-tier OpenRouter key below.
                </div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b border-border text-left text-text-muted">
                        <th className="px-4 py-2">Alias</th>
                        <th className="px-4 py-2">Status</th>
                        <th className="px-4 py-2">Used / Cap</th>
                        <th className="px-4 py-2">Cooldown</th>
                        <th className="px-4 py-2">Last Error</th>
                        <th className="px-4 py-2">Actions</th>
                      </tr>
                    </thead>
                    <tbody>
                      {keys.map((key) => (
                        <tr key={key.alias} className="border-b border-border">
                          <td className="px-4 py-3 font-mono">{key.alias}</td>
                          <td className="px-4 py-3">
                            <Badge variant="subtle" className={statusBadges[key.status] || ''}>
                              {key.status.replace('_', ' ')}
                            </Badge>
                          </td>
                          <td className="px-4 py-3 font-mono text-nums">{key.used_today} / {key.cap}</td>
                          <td className="px-4 py-3 text-text-muted">
                            {key.cooldown_remaining_sec && key.cooldown_remaining_sec > 0 ? `${key.cooldown_remaining_sec}s` : '—'}
                          </td>
                          <td className="px-4 py-3 text-text-muted text-sm max-w-xs truncate">{key.last_error || '—'}</td>
                          <td className="px-4 py-3">
                            <div className="flex items-center gap-2">
                              <Button variant="ghost" size="icon" onClick={() => handleTestKey(key.alias)} title="Verify key">
                                <Zap className="h-4 w-4" />
                              </Button>
                              <Button variant="ghost" size="icon" onClick={() => handleRemoveKey(key.alias)} className="text-bucket-danger" title="Remove key">
                                <Trash2 className="h-4 w-4" />
                              </Button>
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              <div className="pt-4 border-t border-border grid gap-3 sm:grid-cols-3 items-end">
                <Input
                  placeholder="e.g., key_backup"
                  value={newKeyAlias}
                  onChange={(e) => setNewKeyAlias(e.target.value)}
                  label="Alias"
                />
                <Input
                  type="password"
                  placeholder="sk-or-v1-..."
                  value={newKeySecret}
                  onChange={(e) => setNewKeySecret(e.target.value)}
                  label="OpenRouter Key"
                />
                <Button onClick={handleAddKey}>
                  <Plus className="h-4 w-4 mr-1" /> Add Runtime Key
                </Button>
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="models">
          <Card variant="default" padding="lg">
            <CardHeader>
              <CardTitle>Zero-Cost Model Catalogue</CardTitle>
              <CardDescription>Ranked free-tier OpenRouter models managed dynamically by ModelPicker</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-border text-left text-text-muted">
                      <th className="px-4 py-2">Priority</th>
                      <th className="px-4 py-2">Model ID</th>
                      <th className="px-4 py-2">Health Status</th>
                      <th className="px-4 py-2">Penalties</th>
                      <th className="px-4 py-2">Pricing Tier</th>
                    </tr>
                  </thead>
                  <tbody>
                    {models.map((m) => (
                      <tr key={m.id} className="border-b border-border">
                        <td className="px-4 py-3 font-mono">#{m.priority}</td>
                        <td className="px-4 py-3 font-mono text-xs">{m.id}</td>
                        <td className="px-4 py-3">
                          <Badge
                            variant="subtle"
                            size="sm"
                            className={
                              m.status === 'available'
                                ? 'bg-bucket-positive-bg text-bucket-positive'
                                : m.status === 'degraded'
                                  ? 'bg-bucket-negative-bg text-bucket-negative'
                                  : 'bg-bucket-danger-bg text-bucket-danger'
                            }
                          >
                            {m.status}
                          </Badge>
                        </td>
                        <td className="px-4 py-3 font-mono">{m.penalties}</td>
                        <td className="px-4 py-3">
                          <Badge variant="subtle" size="sm">$0.00 Free Tier</Badge>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="general">
          <Card variant="default" padding="lg">
            <CardHeader>
              <CardTitle>Local UI Draft Preferences</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="pt-2">
                <Button variant="outline" onClick={handleClearLocalUiCache}>
                  <RefreshCw className="h-4 w-4 mr-1" /> Clear Unsubmitted Session Drafts
                </Button>
                <p className="text-sm text-text-muted mt-2">
                  Clears temporary sessionStorage event drafts in the browser without deleting SQLite reports.
                </p>
              </div>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}
