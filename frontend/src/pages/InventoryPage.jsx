import { useCallback, useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { ArrowDownCircle, ArrowUpCircle, History, Search, Sliders } from 'lucide-react';
import apiClient, { extractErrorMessage } from '../api/client';
import EmptyState from '../components/EmptyState';
import LoadingSpinner from '../components/LoadingSpinner';
import Modal from '../components/Modal';
import Pagination from '../components/Pagination';
import StatusBadge from '../components/StatusBadge';
import { useToast } from '../context/ToastContext';
import { formatDateTime } from '../utils/formatters';

export default function InventoryPage() {
  const toast = useToast();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  const [rows, setRows] = useState([]);
  const [meta, setMeta] = useState(null);
  const [loading, setLoading] = useState(true);

  const [search, setSearch] = useState('');
  const [stockStatus, setStockStatus] = useState(searchParams.get('stock_status') || '');
  const [page, setPage] = useState(1);

  const [actionModal, setActionModal] = useState(null); // { type: 'stock-in'|'stock-out'|'adjustment', item }
  const [quantity, setQuantity] = useState('');
  const [reason, setReason] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const loadInventory = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams({
        page: String(page),
        per_page: '12',
        is_active: 'true',
      });
      if (search.trim()) params.set('search', search.trim());
      if (stockStatus) params.set('stock_status', stockStatus);

      const res = await apiClient.get(`/inventory?${params.toString()}`);
      setRows(res.data?.data || []);
      setMeta(res.data?.meta || null);
    } catch (err) {
      toast.error(extractErrorMessage(err, 'Failed to load inventory'));
    } finally {
      setLoading(false);
    }
  }, [page, search, stockStatus]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    loadInventory();
  }, [loadInventory]);

  const openAction = (type, item) => {
    setActionModal({ type, item });
    setQuantity(type === 'adjustment' ? String(item.available_quantity) : '');
    setReason('');
  };

  const handleSubmitAction = async (e) => {
    e.preventDefault();
    if (!actionModal) return;

    const { type, item } = actionModal;
    setSubmitting(true);
    try {
      if (type === 'stock-in') {
        await apiClient.post('/inventory/stock-in', {
          product_id: item.product_id,
          quantity: Number(quantity),
          reason: reason.trim() || 'Incoming stock replenishment',
        });
        toast.success(`Added ${quantity} unit(s) to ${item.product_name}`);
      } else if (type === 'stock-out') {
        await apiClient.post('/inventory/stock-out', {
          product_id: item.product_id,
          quantity: Number(quantity),
          reason: reason.trim(),
        });
        toast.success(`Removed ${quantity} unit(s) from ${item.product_name}`);
      } else {
        await apiClient.post('/inventory/adjustment', {
          product_id: item.product_id,
          new_quantity: Number(quantity),
          reason: reason.trim(),
        });
        toast.success(`Adjusted ${item.product_name} stock to ${quantity}`);
      }
      setActionModal(null);
      loadInventory();
    } catch (err) {
      toast.error(extractErrorMessage(err, 'Inventory update failed'));
    } finally {
      setSubmitting(false);
    }
  };

  const modalTitleMap = {
    'stock-in': 'Record Incoming Stock',
    'stock-out': 'Record Outgoing Stock',
    adjustment: 'Manual Stock Adjustment',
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
              placeholder="Search product or SKU..."
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
            />
          </div>
          <select
            className="select-control"
            value={stockStatus}
            onChange={(e) => {
              setStockStatus(e.target.value);
              setPage(1);
            }}
          >
            <option value="">All Stock Statuses</option>
            <option value="in_stock">In Stock</option>
            <option value="low_stock">Low Stock</option>
            <option value="out_of_stock">Out of Stock</option>
          </select>
        </div>

        <button
          type="button"
          className="btn btn-secondary"
          onClick={() => navigate('/stock-movements')}
        >
          <History size={16} /> Movement History
        </button>
      </div>

      {loading ? (
        <LoadingSpinner label="Loading inventory..." />
      ) : rows.length === 0 ? (
        <EmptyState
          title="No inventory records found"
          description="Add active products to start tracking stock."
        />
      ) : (
        <>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Product Name</th>
                  <th>SKU</th>
                  <th>Category</th>
                  <th>Available Qty</th>
                  <th>Reorder Level</th>
                  <th>Stock Status</th>
                  <th>Last Updated</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((item) => (
                  <tr key={item.inventory_id}>
                    <td><strong>{item.product_name}</strong></td>
                    <td><code>{item.sku}</code></td>
                    <td>{item.category_name}</td>
                    <td><strong>{item.available_quantity}</strong></td>
                    <td>{item.reorder_level}</td>
                    <td><StatusBadge value={item.stock_status} /></td>
                    <td>{formatDateTime(item.updated_at)}</td>
                    <td>
                      <div className="actions-cell">
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => openAction('stock-in', item)}
                        >
                          <ArrowUpCircle size={14} /> In
                        </button>
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => openAction('stock-out', item)}
                        >
                          <ArrowDownCircle size={14} /> Out
                        </button>
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => openAction('adjustment', item)}
                        >
                          <Sliders size={14} /> Adjust
                        </button>
                        <button
                          type="button"
                          className="btn btn-ghost btn-sm"
                          title="View Stock History"
                          onClick={() =>
                            navigate(`/stock-movements?product_id=${item.product_id}`)
                          }
                        >
                          <History size={15} />
                        </button>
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
        open={Boolean(actionModal)}
        onClose={() => setActionModal(null)}
        title={actionModal ? modalTitleMap[actionModal.type] : ''}
        size="sm"
        footer={
          <>
            <button type="button" className="btn btn-secondary" onClick={() => setActionModal(null)}>
              Cancel
            </button>
            <button type="submit" form="inventory-action-form" className="btn btn-primary" disabled={submitting}>
              {submitting ? 'Updating...' : 'Confirm'}
            </button>
          </>
        }
      >
        {actionModal && (
          <form id="inventory-action-form" style={{ display: 'flex', flexDirection: 'column', gap: 14 }} onSubmit={handleSubmitAction}>
            <div style={{ fontSize: 13, color: 'var(--text-secondary)' }}>
              Product: <strong>{actionModal.item.product_name}</strong> ({actionModal.item.sku})<br />
              Current available quantity: <strong>{actionModal.item.available_quantity}</strong>
            </div>
            <div className="form-field">
              <label>
                {actionModal.type === 'adjustment' ? 'New Physical Stock Count *' : 'Quantity *'}
              </label>
              <input
                type="number"
                className="input-control"
                required
                min={actionModal.type === 'adjustment' ? '0' : '1'}
                value={quantity}
                onChange={(e) => setQuantity(e.target.value)}
              />
            </div>
            <div className="form-field">
              <label>
                Reason {actionModal.type === 'stock-in' ? '(optional)' : '*'}
              </label>
              <input
                type="text"
                className="input-control"
                required={actionModal.type !== 'stock-in'}
                placeholder="e.g. Supplier shipment, cycle count, damaged goods"
                value={reason}
                onChange={(e) => setReason(e.target.value)}
              />
            </div>
          </form>
        )}
      </Modal>
    </div>
  );
}
