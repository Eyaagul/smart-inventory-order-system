import { useCallback, useEffect, useState } from 'react';
import { Plus, PowerOff, Search, Shield } from 'lucide-react';
import apiClient, { extractErrorMessage } from '../api/client';
import ConfirmDialog from '../components/ConfirmDialog';
import EmptyState from '../components/EmptyState';
import LoadingSpinner from '../components/LoadingSpinner';
import Modal from '../components/Modal';
import Pagination from '../components/Pagination';
import StatusBadge from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { formatDate } from '../utils/formatters';

export default function UsersPage() {
  const toast = useToast();
  const { user: currentUser } = useAuth();
  const [users, setUsers] = useState([]);
  const [meta, setMeta] = useState(null);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);

  const [createOpen, setCreateOpen] = useState(false);
  const [form, setForm] = useState({ username: '', email: '', password: '', role: 'staff' });
  const [saving, setSaving] = useState(false);
  const [deactivateTarget, setDeactivateTarget] = useState(null);
  const [deactivating, setDeactivating] = useState(false);

  const loadUsers = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams({ page: String(page), per_page: '10' });
      if (search.trim()) params.set('search', search.trim());
      const res = await apiClient.get(`/users?${params.toString()}`);
      setUsers(res.data?.data || []);
      setMeta(res.data?.meta || null);
    } catch (err) {
      toast.error(extractErrorMessage(err, 'Failed to load users'));
    } finally {
      setLoading(false);
    }
  }, [page, search]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    loadUsers();
  }, [loadUsers]);

  const handleCreate = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      await apiClient.post('/users', form);
      toast.success('User account created');
      setCreateOpen(false);
      setForm({ username: '', email: '', password: '', role: 'staff' });
      loadUsers();
    } catch (err) {
      toast.error(extractErrorMessage(err, 'Failed to create user'));
    } finally {
      setSaving(false);
    }
  };

  const toggleRole = async (u) => {
    const nextRole = u.role === 'admin' ? 'staff' : 'admin';
    try {
      await apiClient.patch(`/users/${u.user_id}`, { role: nextRole });
      toast.success(`Updated ${u.username} role to ${nextRole}`);
      loadUsers();
    } catch (err) {
      toast.error(extractErrorMessage(err, 'Failed to update role'));
    }
  };

  const handleDeactivate = async () => {
    if (!deactivateTarget) return;
    setDeactivating(true);
    try {
      await apiClient.delete(`/users/${deactivateTarget.user_id}`);
      toast.success('User deactivated');
      setDeactivateTarget(null);
      loadUsers();
    } catch (err) {
      toast.error(extractErrorMessage(err, 'Failed to deactivate user'));
    } finally {
      setDeactivating(false);
    }
  };

  return (
    <div className="card">
      <div className="card-header">
        <div className="search-input-wrap">
          <Search size={15} />
          <input
            type="text"
            className="input-control"
            placeholder="Search username or email..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
          />
        </div>
        <button type="button" className="btn btn-primary" onClick={() => setCreateOpen(true)}>
          <Plus size={16} /> Add User
        </button>
      </div>

      {loading ? (
        <LoadingSpinner label="Loading user accounts..." />
      ) : users.length === 0 ? (
        <EmptyState title="No users found" />
      ) : (
        <>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Username</th>
                  <th>Email</th>
                  <th>Role</th>
                  <th>Status</th>
                  <th>Created</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {users.map((u) => (
                  <tr key={u.user_id}>
                    <td>#{u.user_id}</td>
                    <td><strong>{u.username}</strong></td>
                    <td>{u.email}</td>
                    <td><StatusBadge value={u.role} /></td>
                    <td><StatusBadge value={u.is_active ? 'Active' : 'Inactive'} /></td>
                    <td>{formatDate(u.created_at)}</td>
                    <td>
                      <div className="actions-cell">
                        {u.user_id !== currentUser?.user_id && (
                          <>
                            <button
                              type="button"
                              className="btn btn-secondary btn-sm"
                              onClick={() => toggleRole(u)}
                            >
                              <Shield size={13} /> Make {u.role === 'admin' ? 'Staff' : 'Admin'}
                            </button>
                            {u.is_active && (
                              <button
                                type="button"
                                className="btn btn-ghost btn-sm"
                                style={{ color: 'var(--danger)' }}
                                onClick={() => setDeactivateTarget(u)}
                              >
                                <PowerOff size={15} />
                              </button>
                            )}
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination meta={meta} onPageChange={setPage} />
        </>
      )}

      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Create User Account"
        size="sm"
        footer={
          <>
            <button type="button" className="btn btn-secondary" onClick={() => setCreateOpen(false)}>
              Cancel
            </button>
            <button type="submit" form="user-form" className="btn btn-primary" disabled={saving}>
              {saving ? 'Creating...' : 'Create User'}
            </button>
          </>
        }
      >
        <form id="user-form" style={{ display: 'flex', flexDirection: 'column', gap: 14 }} onSubmit={handleCreate}>
          <div className="form-field">
            <label>Username *</label>
            <input
              type="text"
              className="input-control"
              required
              value={form.username}
              onChange={(e) => setForm({ ...form, username: e.target.value })}
            />
          </div>
          <div className="form-field">
            <label>Email *</label>
            <input
              type="email"
              className="input-control"
              required
              value={form.email}
              onChange={(e) => setForm({ ...form, email: e.target.value })}
            />
          </div>
          <div className="form-field">
            <label>Password (min 8 chars) *</label>
            <input
              type="password"
              className="input-control"
              required
              minLength={8}
              value={form.password}
              onChange={(e) => setForm({ ...form, password: e.target.value })}
            />
          </div>
          <div className="form-field">
            <label>Role *</label>
            <select
              className="select-control"
              value={form.role}
              onChange={(e) => setForm({ ...form, role: e.target.value })}
            >
              <option value="staff">Staff</option>
              <option value="admin">Admin</option>
            </select>
          </div>
        </form>
      </Modal>

      <ConfirmDialog
        open={Boolean(deactivateTarget)}
        onClose={() => setDeactivateTarget(null)}
        onConfirm={handleDeactivate}
        loading={deactivating}
        title="Deactivate User"
        confirmLabel="Deactivate"
        message={`Deactivate user "${deactivateTarget?.username}"? They will no longer be able to log in.`}
      />
    </div>
  );
}
