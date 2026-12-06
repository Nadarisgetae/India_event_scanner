import { Card, Button, Badge, EmptyStates, ConfirmModal, useToast } from '@/components';
import { ArrowLeft, Search, Download, Trash2, Building2, TrendingUp, ExternalLink, AlertCircle } from 'lucide-react';
import { useState, useEffect, useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import { apiClient } from '@/api/client';
import type { SavedReport } from '@/types';

export function ReportsHistory() {
  const navigate = useNavigate();
  const { addToast } = useToast();
  const [reports, setReports] = useState<SavedReport[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState('');
  const [typeFilter, setTypeFilter] = useState<'all' | 'market' | 'company'>('all');
  const [depthFilter, setDepthFilter] = useState<string>('all');
  const [pendingDeleteId, setPendingDeleteId] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);

  const loadReports = async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await apiClient.fetchReports(100);
      setReports(
        (list || []).map((r: any) => ({
          id: r.id,
          type: r.type,
          title: r.title,
          symbol: r.symbol,
          created_at: r.created_at || '',
          date: r.created_at ? String(r.created_at).split(/[T ]/)[0] : 'Recent',
          depth: r.depth || 'standard',
        }))
      );
    } catch (err: any) {
      setError(err.message || 'Failed to load reports from FastAPI SQLite storage.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadReports();
  }, []);

  const handleRequestDelete = (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    setPendingDeleteId(id);
  };

  const confirmDelete = async () => {
    if (!pendingDeleteId) return;
    setDeleting(true);
    try {
      await apiClient.deleteReport(pendingDeleteId);
      setReports((prev) => prev.filter((r) => r.id !== pendingDeleteId));
      addToast({ type: 'success', title: 'Report deleted', message: `${pendingDeleteId} removed from database.` });
      setPendingDeleteId(null);
    } catch (err: any) {
      addToast({ type: 'error', title: 'Delete failed', message: err.message || 'Failed to delete report.' });
    } finally {
      setDeleting(false);
    }
  };

  const handleExportAll = () => {
    const dataStr = 'data:text/json;charset=utf-8,' + encodeURIComponent(JSON.stringify(reports, null, 2));
    const downloadAnchor = document.createElement('a');
    downloadAnchor.setAttribute('href', dataStr);
    downloadAnchor.setAttribute('download', `india-event-reports-${new Date().toISOString().split('T')[0]}.json`);
    document.body.appendChild(downloadAnchor);
    downloadAnchor.click();
    downloadAnchor.remove();
  };

  const filteredReports = useMemo(() => {
    return reports.filter((r) => {
      const matchesSearch =
        !search.trim() ||
        r.title.toLowerCase().includes(search.toLowerCase()) ||
        r.id.toLowerCase().includes(search.toLowerCase()) ||
        (r.symbol && r.symbol.toLowerCase().includes(search.toLowerCase()));

      const matchesType = typeFilter === 'all' || r.type.toLowerCase() === typeFilter;
      const matchesDepth = depthFilter === 'all' || r.depth.toLowerCase() === depthFilter;
      return matchesSearch && matchesType && matchesDepth;
    });
  }, [reports, search, typeFilter, depthFilter]);

  return (
    <div className="max-w-5xl mx-auto space-y-6 pb-12">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <Button variant="ghost" size="icon" onClick={() => navigate(-1)} aria-label="Go back">
            <ArrowLeft className="h-5 w-5" />
          </Button>
          <div>
            <h1 className="text-display text-2xl font-bold text-text">Saved Reports History</h1>
            <p className="text-text-muted">Browse, inspect, and export reports persisted in backend SQLite</p>
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" onClick={() => navigate('/market')} className="text-xs">
            <TrendingUp className="h-3.5 w-3.5 mr-1" /> New Market Analysis
          </Button>
          <Button variant="outline" onClick={() => navigate('/company')} className="text-xs">
            <Building2 className="h-3.5 w-3.5 mr-1" /> New Company Analysis
          </Button>
        </div>
      </div>

      {error && (
        <div className="flex items-start gap-2.5 p-3.5 rounded-lg bg-bucket-danger-bg border border-bucket-danger-border text-bucket-danger text-sm">
          <AlertCircle className="h-4 w-4 flex-shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      <Card variant="outlined" padding="md">
        <div className="flex flex-col sm:flex-row gap-4 items-center justify-between">
          <div className="relative flex-1 w-full">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-text-muted" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search reports by title, ticker, or ID..."
              className="w-full px-3.5 py-2 pl-9 text-sm rounded-md border border-border bg-surface text-text placeholder-text-muted focus:outline-none focus:ring-2 focus:ring-brand"
            />
          </div>

          <div className="flex flex-wrap items-center gap-2 w-full sm:w-auto">
            <select
              value={typeFilter}
              onChange={(e) => setTypeFilter(e.target.value as any)}
              className="px-3 py-2 text-xs font-medium rounded-md border border-border bg-surface text-text focus:outline-none focus:ring-1 focus:ring-brand"
              aria-label="Filter by report type"
            >
              <option value="all">All Types</option>
              <option value="market">Market Reports (Mode A)</option>
              <option value="company">Company Reports (Mode B)</option>
            </select>

            <select
              value={depthFilter}
              onChange={(e) => setDepthFilter(e.target.value)}
              className="px-3 py-2 text-xs font-medium rounded-md border border-border bg-surface text-text focus:outline-none focus:ring-1 focus:ring-brand"
              aria-label="Filter by depth"
            >
              <option value="all">All Depths</option>
              <option value="quick">Quick</option>
              <option value="standard">Standard</option>
              <option value="deep">Deep</option>
            </select>

            <Button variant="outline" size="sm" onClick={handleExportAll} className="text-xs" disabled={reports.length === 0}>
              <Download className="h-3.5 w-3.5 mr-1" /> Export Index JSON
            </Button>
          </div>
        </div>
      </Card>

      {loading ? (
        <Card variant="outlined" padding="lg">
          <p className="text-sm text-text-muted text-center">Loading reports from FastAPI SQLite...</p>
        </Card>
      ) : filteredReports.length === 0 ? (
        reports.length > 0
          ? EmptyStates.noSearchResults(search || `${typeFilter} / ${depthFilter}`)
          : EmptyStates.noReports()
      ) : (
        <div className="space-y-3">
          {filteredReports.map((report) => (
            <Card
              key={report.id}
              variant="outlined"
              padding="md"
              className="hover:border-brand/50 hover:bg-surface-2 transition-colors cursor-pointer"
              onClick={() => navigate(report.type === 'market' ? `/market/report/${encodeURIComponent(report.id)}` : `/company/report/${encodeURIComponent(report.id)}`)}
            >
              <div className="flex items-center justify-between gap-4">
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2 mb-1 flex-wrap">
                    <Badge variant="outline" size="sm" className="capitalize">{report.type}</Badge>
                    <Badge variant="subtle" size="sm" className="capitalize">{report.depth}</Badge>
                    {report.symbol && <Badge variant="subtle" size="sm">{report.symbol}</Badge>}
                    <span className="text-xs font-mono text-text-muted">{report.id}</span>
                    <span className="text-xs text-text-muted">· {report.date}</span>
                  </div>
                  <h3 className="font-medium text-text truncate">{report.title}</h3>
                </div>
                <div className="flex items-center gap-2 flex-shrink-0">
                  <Button
                    variant="ghost"
                    size="icon"
                    onClick={(e) => handleRequestDelete(report.id, e)}
                    className="text-bucket-danger hover:bg-bucket-danger-bg"
                    aria-label={`Delete ${report.id}`}
                  >
                    <Trash2 className="h-4 w-4" />
                  </Button>
                  <ExternalLink className="h-4 w-4 text-text-muted" />
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}

      <ConfirmModal
        isOpen={pendingDeleteId !== null}
        onClose={() => setPendingDeleteId(null)}
        onConfirm={confirmDelete}
        title="Delete Saved Report?"
        message={`This will permanently remove report ${pendingDeleteId} from SQLite storage.`}
        confirmLabel="Delete Report"
        variant="danger"
        loading={deleting}
      />
    </div>
  );
}
