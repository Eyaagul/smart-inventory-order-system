import { useCallback, useEffect, useState } from 'react';
import { Eye, Plus, Search, Trash2, XCircle } from 'lucide-react';
import apiClient, { extractErrorMessage } from '../api/client';
import ConfirmDialog from '../components/ConfirmDialog';
import EmptyState from '../components/EmptyState';
import LoadingSpinner from '../components/LoadingSpinner';
import Modal from '../components/Modal';
import Pagination from '../components/Pagination';
import StatusBadge from '../components/StatusBadge';
import { useToast } from '../context/ToastContext';
import { formatCurrency, formatDateTime } from '../utils/formatters';

export default function OrdersPage() {
  const toast = useToast();
  const [orders, setOrders] = useState([]);
  const [meta, setMeta] = useState(null);
  const [loading, setLoading] = useState(true);

  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [page, setPage] = useState(1);

  const [createOpen, setCreateOpen] = useState(false);
  const [customers, setCustomers] = useState([]);
  const [products, setProducts] = useState([]);
  const [selectedCustomer, setSelectedCustomer] = useState('');
  const [lineItems, setLineItems] = useState([{ product_id: '', quantity: '1' }]);
  const [submitting, setSubmitting] = useState(false);

  const [detailOrder, setDetailOrder] = useState(null);
  const [cancelTarget, setCancelTarget] = useState(null);
  const [cancelling, setCancelling] = useState(false);

  const loadOrders = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams({ page: String(page), per_page: '10' });
      if (search.trim()) params.set('search', search.trim());
      if (statusFilter) params.set('order_status', statusFilter);

      const res = await apiClient.get(`/orders?${params.toString()}`);
      setOrders(res.data?.data || []);
      setMeta(res.data?.meta || null);
    } catch (err) {
      toast.error(extractErrorMessage(err, 'Failed to fetch orders'));
    } finally {
      setLoading(false);
    }
  }, [page, search, statusFilter]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    loadOrders();
  }, [loadOrders]);

  const openCreateModal = async () => {
    try {
      const [custRes, prodRes] = await Promise.all([
        apiClient.get('/customers?is_active=true&per_page=100'),
        apiClient.get('/products?is_active=true&per_page=100'),
      ]);
      const custList = custRes.data?.data || [];
      const prodList = prodRes.data?.data || [];
      setCustomers(custList);
      setProducts(prodList);
      setSelectedCustomer(custList[0] ? String(custList[0].customer_id) : '');
      setLineItems([{ product_id: prodList[0] ? String(prodList[0].product_id) : '', quantity: '1' }]);
      setCreateOpen(true);
    } catch (err) {
      toast.error(extractErrorMessage(err, 'Failed to load customers and products'));
    }
  };

  const productMap = Object.fromEntries(products.map((p) => [String(p.product_id), p]));

  const addLine = () => {
    setLineItems((prev) => [
      ...prev,
      { product_id: products[0] ? String(products[0].product_id) : '', quantity: '1' },
    ]);
  };

  const updateLine = (idx, field, val) => {
    setLineItems((prev) =>
      prev.map((row, i) => (i === idx ? { ...row, [field]: val } : row))
    );
  };

  const removeLine = (idx) => {
    setLineItems((prev) => prev.filter((_, i) => i !== idx));
  };

  const computedTotal = lineItems.reduce((sum, item) => {
    const prod = productMap[item.product_id];
    const qty = Number(item.quantity || 0);
    if (!prod || qty <= 0) return sum;
    return sum + Number(prod.selling_price) * qty;
  }, 0);

  const handleCreateOrder = async (e) => {
    e.preventDefault();
    if (!selectedCustomer) {
      toast.error('Please select a customer.');
      return;
    }
    const validItems = lineItems.filter((l) => l.product_id && Number(l.quantity) > 0);
    if (validItems.length === 0) {
      toast.error('Add at least one product with quantity > 0.');
      return;
    }

    setSubmitting(true);
    try {
      await apiClient.post('/orders', {
        customer_id: Number(selectedCustomer),
        items: validItems.map((l) => ({
          product_id: Number(l.product_id),
          quantity: Number(l.quantity),
        })),
      });
      toast.success('Order created and stock deducted');
      setCreateOpen(false);
      loadOrders();
    } catch (err) {
      toast.error(extractErrorMessage(err, 'Failed to create order'));
    } finally {
      setSubmitting(false);
    }
  };

  const openDetailModal = async (order) => {
    try {
      const res = await apiClient.get(`/orders/${order.order_id}`);
      setDetailOrder(res.data?.data);
    } catch (err) {
      toast.error(extractErrorMessage(err, 'Failed to load order details'));
    }
  };

  const handleStatusChange = async (orderId, newStatus) => {
    try {
      const res = await apiClient.patch(`/orders/${orderId}/status`, {
        order_status: newStatus,
      });
      toast.success(`Order status updated to ${newStatus}`);
      setDetailOrder(res.data?.data);
      loadOrders();
    } catch (err) {
      toast.error(extractErrorMessage(err, 'Failed to update status'));
    }
  };

  const handleCancelOrder = async () => {
    if (!cancelTarget) return;
    setCancelling(true);
    try {
      await apiClient.post(`/orders/${cancelTarget.order_id}/cancel`, {
        reason: 'Cancelled by operator',
      });
      toast.success('Order cancelled and stock restored');
      setCancelTarget(null);
      if (detailOrder?.order_id === cancelTarget.order_id) {
        setDetailOrder(null);
      }
      loadOrders();
    } catch (err) {
      toast.error(extractErrorMessage(err, 'Failed to cancel order'));
    } finally {
      setCancelling(false);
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
              placeholder="Search order # or customer..."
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
            <option value="">All Statuses</option>
            <option value="Pending">Pending</option>
            <option value="Processing">Processing</option>
            <option value="Completed">Completed</option>
            <option value="Cancelled">Cancelled</option>
          </select>
        </div>

        <button type="button" className="btn btn-primary" onClick={openCreateModal}>
          <Plus size={16} /> Create Order
        </button>
      </div>

      {loading ? (
        <LoadingSpinner label="Loading orders..." />
      ) : orders.length === 0 ? (
        <EmptyState
          title="No orders found"
          description="Create your first customer order to process stock automatically."
          action={
            <button type="button" className="btn btn-primary" onClick={openCreateModal}>
              <Plus size={16} /> Create Order
            </button>
          }
        />
      ) : (
        <>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Order #</th>
                  <th>Customer</th>
                  <th>Items</th>
                  <th>Total Amount</th>
                  <th>Status</th>
                  <th>Order Date</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {orders.map((o) => (
                  <tr key={o.order_id}>
                    <td><strong>{o.order_number}</strong></td>
                    <td>{o.customer_name}</td>
                    <td>{o.item_count}</td>
                    <td><strong>{formatCurrency(o.total_amount)}</strong></td>
                    <td><StatusBadge value={o.order_status} /></td>
                    <td>{formatDateTime(o.order_date)}</td>
                    <td>
                      <div className="actions-cell">
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => openDetailModal(o)}
                        >
                          <Eye size={14} /> Details
                        </button>
                        {(o.order_status === 'Pending' || o.order_status === 'Processing') && (
                          <button
                            type="button"
                            className="btn btn-ghost btn-sm"
                            style={{ color: 'var(--danger)' }}
                            title="Cancel Order"
                            onClick={() => setCancelTarget(o)}
                          >
                            <XCircle size={15} />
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
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Create Customer Order"
        size="lg"
        footer={
          <>
            <div style={{ marginRight: 'auto', fontWeight: 700, fontSize: 16 }}>
              Order Total: {formatCurrency(computedTotal)}
            </div>
            <button type="button" className="btn btn-secondary" onClick={() => setCreateOpen(false)}>
              Cancel
            </button>
            <button type="submit" form="order-form" className="btn btn-primary" disabled={submitting}>
              {submitting ? 'Placing Order...' : 'Place Order'}
            </button>
          </>
        }
      >
        <form id="order-form" style={{ display: 'flex', flexDirection: 'column', gap: 16 }} onSubmit={handleCreateOrder}>
          <div className="form-field">
            <label>Customer *</label>
            <select
              className="select-control"
              required
              value={selectedCustomer}
              onChange={(e) => setSelectedCustomer(e.target.value)}
            >
              <option value="">Select customer</option>
              {customers.map((c) => (
                <option key={c.customer_id} value={c.customer_id}>
                  {c.customer_name} ({c.email})
                </option>
              ))}
            </select>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <strong style={{ fontSize: 13 }}>Order Items</strong>
            <button type="button" className="btn btn-secondary btn-sm" onClick={addLine}>
              <Plus size={14} /> Add Product
            </button>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            {lineItems.map((line, idx) => {
              const prod = productMap[line.product_id];
              const subtotal = prod ? Number(prod.selling_price) * Number(line.quantity || 0) : 0;
              return (
                <div
                  key={idx}
                  style={{
                    display: 'grid',
                    gridTemplateColumns: '1fr 110px 110px auto',
                    gap: 10,
                    alignItems: 'center',
                  }}
                >
                  <select
                    className="select-control"
                    required
                    value={line.product_id}
                    onChange={(e) => updateLine(idx, 'product_id', e.target.value)}
                  >
                    <option value="">Select product</option>
                    {products.map((p) => (
                      <option key={p.product_id} value={p.product_id}>
                        {p.product_name} ({p.sku}) — {formatCurrency(p.selling_price)} [Stock: {p.available_quantity}]
                      </option>
                    ))}
                  </select>
                  <input
                    type="number"
                    min="1"
                    className="input-control"
                    required
                    value={line.quantity}
                    onChange={(e) => updateLine(idx, 'quantity', e.target.value)}
                  />
                  <div style={{ fontWeight: 600, textAlign: 'right' }}>
                    {formatCurrency(subtotal)}
                  </div>
                  <button
                    type="button"
                    className="btn btn-ghost btn-sm"
                    disabled={lineItems.length === 1}
                    onClick={() => removeLine(idx)}
                  >
                    <Trash2 size={15} />
                  </button>
                </div>
              );
            })}
          </div>
        </form>
      </Modal>

      <Modal
        open={Boolean(detailOrder)}
        onClose={() => setDetailOrder(null)}
        title={detailOrder ? `Order ${detailOrder.order_number}` : ''}
        size="lg"
        footer={
          detailOrder && (
            <>
              {detailOrder.order_status === 'Pending' && (
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => handleStatusChange(detailOrder.order_id, 'Processing')}
                >
                  Mark Processing
                </button>
              )}
              {(detailOrder.order_status === 'Pending' || detailOrder.order_status === 'Processing') && (
                <>
                  <button
                    type="button"
                    className="btn btn-success"
                    onClick={() => handleStatusChange(detailOrder.order_id, 'Completed')}
                  >
                    Mark Completed
                  </button>
                  <button
                    type="button"
                    className="btn btn-danger"
                    onClick={() => setCancelTarget(detailOrder)}
                  >
                    Cancel Order
                  </button>
                </>
              )}
              <button type="button" className="btn btn-secondary" onClick={() => setDetailOrder(null)}>
                Close
              </button>
            </>
          )
        }
      >
        {detailOrder && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            <div className="form-grid">
              <div><strong>Customer:</strong> {detailOrder.customer_name}</div>
              <div><strong>Status:</strong> <StatusBadge value={detailOrder.order_status} /></div>
              <div><strong>Order Date:</strong> {formatDateTime(detailOrder.order_date)}</div>
              <div><strong>Total Amount:</strong> {formatCurrency(detailOrder.total_amount)}</div>
            </div>

            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>SKU</th>
                    <th>Product</th>
                    <th>Qty</th>
                    <th>Unit Price</th>
                    <th>Subtotal</th>
                  </tr>
                </thead>
                <tbody>
                  {detailOrder.items?.map((item) => (
                    <tr key={item.item_id}>
                      <td><code>{item.sku}</code></td>
                      <td>{item.product_name}</td>
                      <td>{item.quantity}</td>
                      <td>{formatCurrency(item.unit_price)}</td>
                      <td><strong>{formatCurrency(item.subtotal)}</strong></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </Modal>

      <ConfirmDialog
        open={Boolean(cancelTarget)}
        onClose={() => setCancelTarget(null)}
        onConfirm={handleCancelOrder}
        loading={cancelling}
        title="Cancel Order & Restore Stock"
        confirmLabel="Cancel Order"
        message={`Cancel order ${cancelTarget?.order_number}? All deducted stock will be restored automatically.`}
      />
    </div>
  );
}
