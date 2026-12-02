import { useEffect, useState } from 'react';
import { CheckCircle2, RefreshCw } from 'lucide-react';
import apiClient, { extractErrorMessage } from '../api/client';
import StatusBadge from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { formatDateTime } from '../utils/formatters';

export default function SettingsPage() {
  const { user, refreshProfile } = useAuth();
  const toast = useToast();
  const [health, setHealth] = useState(null);
  const [checking, setChecking] = useState(false);

  const checkHealth = async () => {
    setChecking(true);
    try {
      const res = await apiClient.get('/health');
      setHealth(res.data?.data);
    } catch (err) {
      setHealth({ status: 'unreachable', database: extractErrorMessage(err) });
      toast.error('Backend health check failed');
    } finally {
      setChecking(false);
    }
  };

  useEffect(() => {
    checkHealth();
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className="grid-2">
      <div className="card">
        <div className="card-header">
          <h3 className="card-title">Authenticated Account</h3>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={() => {
              refreshProfile();
              toast.info('Profile refreshed');
            }}
          >
            <RefreshCw size={14} /> Refresh
          </button>
        </div>
        <div className="card-body" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          <div><strong>Username:</strong> {user?.username}</div>
          <div><strong>Email:</strong> {user?.email}</div>
          <div><strong>Role:</strong> <StatusBadge value={user?.role} /></div>
          <div><strong>Status:</strong> <StatusBadge value={user?.is_active ? 'Active' : 'Inactive'} /></div>
          <div><strong>Member Since:</strong> {formatDateTime(user?.created_at)}</div>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <h3 className="card-title">System &amp; Database Connectivity</h3>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={checkHealth}
            disabled={checking}
          >
            <RefreshCw size={14} /> {checking ? 'Checking...' : 'Check Status'}
          </button>
        </div>
        <div className="card-body" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <CheckCircle2 size={18} color={health?.status === 'healthy' ? 'var(--success)' : 'var(--danger)'} />
            <span>API Status: <strong>{health?.status || 'Checking...'}</strong></span>
          </div>
          <div>
            Database Connection: <strong>{health?.database || 'Checking...'}</strong>
          </div>
          <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>
            API Endpoint: <code>{import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:5000/api'}</code>
          </div>
        </div>
      </div>
    </div>
  );
}
