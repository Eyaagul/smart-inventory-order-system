import { useCallback, useEffect, useState } from 'react';
import { Edit2, Plus, PowerOff, Search } from 'lucide-react';
import apiClient, { extractErrorMessage } from '../api/client';
import EmptyState from '../components/EmptyState';
import LoadingSpinner from '../components/LoadingSpinner';
import Modal from '../components/Modal';
import Pagination from '../components/Pagination';
import StatusBadge from '../components/StatusBadge';
import { useToast } from '../context/ToastContext';
import { formatDate } from '../utils/formatters';

export default function CategoriesPage() {
  const toast = useToast();
  const [categories, setCategories] = useState([]);
  const [allActiveCategories, setAllActiveCategories] = useState([]);
  const [meta, setMeta] = useState(null);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('true');
  const [page, setPage] = useState(1);

  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [saving, setSaving] = useState(false);

  const [deactivateTarget, setDeactivateTarget] = useState(null);
  const [reassignTo, setReassignTo] = useState('');
  const [deactivating, setDeactivating] = useState(false);

  const loadCategories = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams({ page: String(page), per_page: '10' });
      if (search.trim()) params.set('search', search.trim());
      if (statusFilter) params.set('is_active', statusFilter);

      const [listRes, activeRes] = await Promise.all([
        apiClient.get(`/categories?${params.toString()}`),
        apiClient.get('/categories?is_active=true&per_page=100'),
      ]);
      setCategories(listRes.data?.data || []);
      setMeta(listRes.data?.meta || null);
      setAllActiveCategories(activeRes.data?.data || []);
    } catch (err) {
      toast.error(extractErrorMessage(err, 'Failed to fetch categories'));
    } finally {
      setLoading(false);
    }
  }, [page, search, statusFilter]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    loadCategories();
  }, [loadCategories]);

  const openCreate = () => {
    setEditing(null);
    setName('');
    setDescription('');
    setFormOpen(true);
  };

  const openEdit = (cat) => {
    setEditing(cat);
    setName(cat.category_name);
    setDescription(cat.description || '');
    setFormOpen(true);
  };

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      const payload = {
        category_name: name.trim(),
        description: description.trim() || null,
      };
      if (editing) {
        await apiClient.put(`/categories/${editing.category_id}`, payload);
        toast.success('Category updated successfully');
      } else {
        await apiClient.post('/categories', payload);
        toast.success('Category created successfully');
      }
      setFormOpen(false);
      loadCategories();
    } catch (err) {
      toast.error(extractErrorMessage(err, 'Failed to save category'));
    } finally {
      setSaving(false);
    }
  };

  const openDeactivate = (cat) => {
    setDeactivateTarget(cat);
    const alternatives = allActiveCategories.filter(
      (c) => c.category_id !== cat.category_id
    );
    setReassignTo(alternatives[0] ? String(alternatives[0].category_id) : '');
  };

  const handleDeactivate = async () => {
    if (!deactivateTarget) return;
    setDeactivating(true);
    try {
      const query =
        deactivateTarget.active_product_count > 0 && reassignTo
          ? `?reassign_to=${reassignTo}`
          : '';
      await apiClient.delete(`/categories/${deactivateTarget.category_id}${query}`);
      toast.success('Category deactivated successfully');
      setDeactivateTarget(null);
      loadCategories();
    } catch (err) {
      toast.error(extractErrorMessage(err, 'Failed to deactivate category'));
    } finally {
      setDeactivating(false);
    }
  };

  return (
    <div className="card">
      <div className="card-header">
        <div className="filters-row">
          <div className="search-input-wrap">
            <Search size={15} />
            <input
              type="text"
              className="input-control"
              placeholder="Search categories..."
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
            />
          </div>
          <select
            className="select-control"
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setPage(1);
            }}
          >
            <option value="true">Active Only</option>
            <option value="false">Inactive Only</option>
            <option value="">All Statuses</option>
          </select>
        </div>

        <button type="button" className="btn btn-primary" onClick={openCreate}>
          <Plus size={16} /> Add Category
        </button>
      </div>

      {loading ? (
        <LoadingSpinner label="Loading categories..." />
      ) : categories.length === 0 ? (
        <EmptyState
          title="No categories found"
          description="Create product categories to organize your catalog."
          action={
            <button type="button" className="btn btn-primary" onClick={openCreate}>
              <Plus size={16} /> Add Category
            </button>
          }
        />
      ) : (
        <>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Category Name</th>
                  <th>Description</th>
                  <th>Active Products</th>
                  <th>Status</th>
                  <th>Created</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {categories.map((cat) => (
                  <tr key={cat.category_id}>
                    <td>#{cat.category_id}</td>
                    <td><strong>{cat.category_name}</strong></td>
                    <td style={{ color: 'var(--text-secondary)' }}>
                      {cat.description || '—'}
                    </td>
                    <td>{cat.active_product_count ?? 0}</td>
                    <td>
                      <StatusBadge value={cat.is_active ? 'Active' : 'Inactive'} />
                    </td>
                    <td>{formatDate(cat.created_at)}</td>
                    <td>
                      <div className="actions-cell">
                        <button
                          type="button"
                          className="btn btn-ghost btn-sm"
                          title="Edit"
                          onClick={() => openEdit(cat)}
                        >
                          <Edit2 size={15} />
                        </button>
                        {cat.is_active && (
                          <button
                            type="button"
                            className="btn btn-ghost btn-sm"
                            title="Deactivate"
                            style={{ color: 'var(--danger)' }}
                            onClick={() => openDeactivate(cat)}
                          >
                            <PowerOff size={15} />
                          </button>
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
        open={formOpen}
        onClose={() => setFormOpen(false)}
        title={editing ? 'Edit Category' : 'Add Category'}
        size="sm"
        footer={
          <>
            <button type="button" className="btn btn-secondary" onClick={() => setFormOpen(false)}>
              Cancel
            </button>
            <button type="submit" form="category-form" className="btn btn-primary" disabled={saving}>
              {saving ? 'Saving...' : editing ? 'Save Changes' : 'Create'}
            </button>
          </>
        }
      >
        <form id="category-form" style={{ display: 'flex', flexDirection: 'column', gap: 14 }} onSubmit={handleSave}>
          <div className="form-field">
            <label>Category Name *</label>
            <input
              type="text"
              className="input-control"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
          </div>
          <div className="form-field">
            <label>Description</label>
            <textarea
              rows={3}
              className="textarea-control"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
            />
          </div>
        </form>
      </Modal>

      <Modal
        open={Boolean(deactivateTarget)}
        onClose={() => setDeactivateTarget(null)}
        title="Deactivate Category"
        size="sm"
        footer={
          <>
            <button type="button" className="btn btn-secondary" onClick={() => setDeactivateTarget(null)}>
              Cancel
            </button>
            <button
              type="button"
              className="btn btn-danger"
              disabled={
                deactivating ||
                (deactivateTarget?.active_product_count > 0 && !reassignTo)
              }
              onClick={handleDeactivate}
            >
              {deactivating ? 'Deactivating...' : 'Deactivate'}
            </button>
          </>
        }
      >
        {deactivateTarget && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            <p style={{ margin: 0, color: 'var(--text-secondary)' }}>
              Deactivate category <strong>{deactivateTarget.category_name}</strong>?
            </p>
            {deactivateTarget.active_product_count > 0 && (
              <div className="form-field">
                <label>
                  Reassign {deactivateTarget.active_product_count} active product(s) to *
                </label>
                <select
                  className="select-control"
                  value={reassignTo}
                  onChange={(e) => setReassignTo(e.target.value)}
                >
                  <option value="">Select target category</option>
                  {allActiveCategories
                    .filter((c) => c.category_id !== deactivateTarget.category_id)
                    .map((c) => (
                      <option key={c.category_id} value={c.category_id}>
                        {c.category_name}
                      </option>
                    ))}
                </select>
              </div>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
}
