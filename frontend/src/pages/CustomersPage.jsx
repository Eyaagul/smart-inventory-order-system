import { useCallback, useEffect, useState } from 'react';
import { Edit2, Eye, Plus, PowerOff, Search } from 'lucide-react';
import apiClient, { extractErrorMessage } from '../api/client';
import ConfirmDialog from '../components/ConfirmDialog';
import EmptyState from '../components/EmptyState';
import LoadingSpinner from '../components/LoadingSpinner';
import Modal from '../components/Modal';
import Pagination from '../components/Pagination';
import StatusBadge from '../components/StatusBadge';
import { useToast } from '../context/ToastContext';
import { formatCurrency, formatDate } from '../utils/formatters';

const INITIAL_FORM = {
  customer_name: '',
  email: '',
  phone: '',
  address: '',
};

export default function CustomersPage() {
  const toast = useToast();
  const [customers, setCustomers] = useState([]);
  const [meta, setMeta] = useState(null);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('true');
  const [page, setPage] = useState(1);

  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState(INITIAL_FORM);
  const [saving, setSaving] = useState(false);

  const [detailData, setDetailData] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [confirmDeactivate, setConfirmDeactivate] = useState(null);
  const [deactivating, setDeactivating] = useState(false);

  const loadCustomers = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams({ page: String(page), per_page: '10' });
      if (search.trim()) params.set('search', search.trim());
      if (statusFilter) params.set('is_active', statusFilter);

      const res = await apiClient.get(`/customers?${params.toString()}`);
      setCustomers(res.data?.data || []);
      setMeta(res.data?.meta || null);
    } catch (err) {
      toast.error(extractErrorMessage(err, 'Failed to fetch customers'));
    } finally {
      setLoading(false);
    }
  }, [page, search, statusFilter]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    loadCustomers();
  }, [loadCustomers]);

  const openCreate = () => {
    setEditing(null);
    setForm(INITIAL_FORM);
    setFormOpen(true);
  };

  const openEdit = (c) => {
    setEditing(c);
    setForm({
      customer_name: c.customer_name,
      email: c.email,
      phone: c.phone,
      address: c.address || '',
    });
    setFormOpen(true);
  };

  const openDetails = async (c) => {
    setDetailLoading(true);
    setDetailData({ customer_name: c.customer_name });
    try {
      const res = await apiClient.get(`/customers/${c.customer_id}`);
      setDetailData(res.data?.data);
    } catch (err) {
      toast.error(extractErrorMessage(err, 'Failed to load customer history'));
      setDetailData(null);
    } finally {
      setDetailLoading(false);
    }
  };

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      const payload = {
        customer_name: form.customer_name.trim(),
        email: form.email.trim(),
        phone: form.phone.trim(),
        address: form.address.trim() || null,
      };
      if (editing) {
        await apiClient.put(`/customers/${editing.customer_id}`, payload);
        toast.success('Customer updated successfully');
      } else {
        await apiClient.post('/customers', payload);
        toast.success('Customer created successfully');
      }
      setFormOpen(false);
      loadCustomers();
    } catch (err) {
      toast.error(extractErrorMessage(err, 'Failed to save customer'));
    } finally {
      setSaving(false);
    }
  };

  const handleDeactivate = async () => {
    if (!confirmDeactivate) return;
    setDeactivating(true);
    try {
      await apiClient.delete(`/customers/${confirmDeactivate.customer_id}`);
      toast.success('Customer deactivated (order history preserved)');
      setConfirmDeactivate(null);
      loadCustomers();
    } catch (err) {
      toast.error(extractErrorMessage(err, 'Failed to deactivate customer'));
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
              placeholder="Search name, email, phone..."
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
          <Plus size={16} /> Add Customer
        </button>
      </div>

      {loading ? (
        <LoadingSpinner label="Loading customers..." />
      ) : customers.length === 0 ? (
        <EmptyState
          title="No customers found"
          description="Add customers to start creating sales orders."
          action={
            <button type="button" className="btn btn-primary" onClick={openCreate}>
              <Plus size={16} /> Add Customer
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
                  <th>Name</th>
                  <th>Email</th>
                  <th>Phone</th>
                  <th>Status</th>
                  <th>Created</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {customers.map((c) => (
                  <tr key={c.customer_id}>
                    <td>#{c.customer_id}</td>
                    <td><strong>{c.customer_name}</strong></td>
                    <td>{c.email}</td>
                    <td>{c.phone}</td>
                    <td><StatusBadge value={c.is_active ? 'Active' : 'Inactive'} /></td>
                    <td>{formatDate(c.created_at)}</td>
                    <td>
                      <div className="actions-cell">
                        <button
                          type="button"
                          className="btn btn-ghost btn-sm"
                          title="Purchase History"
                          onClick={() => openDetails(c)}
                        >
                          <Eye size={15} />
                        </button>
                        <button
                          type="button"
                          className="btn btn-ghost btn-sm"
                          title="Edit"
                          onClick={() => openEdit(c)}
                        >
                          <Edit2 size={15} />
                        </button>
                        {c.is_active && (
                          <button
                            type="button"
                            className="btn btn-ghost btn-sm"
                            title="Deactivate"
                            style={{ color: 'var(--danger)' }}
                            onClick={() => setConfirmDeactivate(c)}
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
        title={editing ? 'Edit Customer' : 'Add Customer'}
        footer={
          <>
            <button type="button" className="btn btn-secondary" onClick={() => setFormOpen(false)}>
              Cancel
            </button>
            <button type="submit" form="customer-form" className="btn btn-primary" disabled={saving}>
              {saving ? 'Saving...' : editing ? 'Save Changes' : 'Create Customer'}
            </button>
          </>
        }
      >
        <form id="customer-form" className="form-grid" onSubmit={handleSave}>
          <div className="form-field full">
            <label>Customer Name *</label>
            <input
              type="text"
              className="input-control"
              required
              value={form.customer_name}
              onChange={(e) => setForm({ ...form, customer_name: e.target.value })}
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
            <label>Phone *</label>
            <input
              type="text"
              className="input-control"
              required
              placeholder="+1 555-010-2030"
              value={form.phone}
              onChange={(e) => setForm({ ...form, phone: e.target.value })}
            />
          </div>
          <div className="form-field full">
            <label>Address</label>
            <textarea
              rows={2}
              className="textarea-control"
              value={form.address}
              onChange={(e) => setForm({ ...form, address: e.target.value })}
            />
          </div>
        </form>
      </Modal>

      <Modal
        open={Boolean(detailData)}
        onClose={() => setDetailData(null)}
        title={detailData ? `Customer Profile — ${detailData.customer_name}` : ''}
        size="lg"
      >
        {detailLoading ? (
          <LoadingSpinner label="Loading customer summary..." />
        ) : (
          detailData && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
              <div className="kpi-grid">
                <div className="kpi-card">
                  <div>
                    <div className="kpi-label">Total Orders</div>
                    <div className="kpi-value">{detailData.purchase_summary?.total_orders ?? 0}</div>
                  </div>
                </div>
                <div className="kpi-card">
                  <div>
                    <div className="kpi-label">Total Spent</div>
                    <div className="kpi-value">{formatCurrency(detailData.purchase_summary?.total_spent ?? 0)}</div>
                  </div>
                </div>
                <div className="kpi-card">
                  <div>
                    <div className="kpi-label">Last Order</div>
                    <div className="kpi-value" style={{ fontSize: 16 }}>
                      {formatDate(detailData.purchase_summary?.last_order_date)}
                    </div>
                  </div>
                </div>
              </div>

              <div>
                <h4 style={{ margin: '0 0 8px' }}>Order History</h4>
                {detailData.order_history?.length ? (
                  <div className="table-wrap">
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>Order #</th>
                          <th>Date</th>
                          <th>Items</th>
                          <th>Total</th>
                          <th>Status</th>
                        </tr>
                      </thead>
                      <tbody>
                        {detailData.order_history.map((o) => (
                          <tr key={o.order_id}>
                            <td><strong>{o.order_number}</strong></td>
                            <td>{formatDate(o.order_date)}</td>
                            <td>{o.item_count}</td>
                            <td>{formatCurrency(o.total_amount)}</td>
                            <td><StatusBadge value={o.order_status} /></td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <EmptyState title="No orders yet" description="This customer has not placed any orders." />
                )}
              </div>
            </div>
          )
        )}
      </Modal>

      <ConfirmDialog
        open={Boolean(confirmDeactivate)}
        onClose={() => setConfirmDeactivate(null)}
        onConfirm={handleDeactivate}
        loading={deactivating}
        title="Deactivate Customer"
        confirmLabel="Deactivate"
        message={`Deactivate "${confirmDeactivate?.customer_name}"? Historical orders remain intact.`}
      />
    </div>
  );
}
