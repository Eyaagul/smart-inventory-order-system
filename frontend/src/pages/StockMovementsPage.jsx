import { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import apiClient, { extractErrorMessage } from '../api/client';
import EmptyState from '../components/EmptyState';
import LoadingSpinner from '../components/LoadingSpinner';
import Pagination from '../components/Pagination';
import StatusBadge from '../components/StatusBadge';
import { useToast } from '../context/ToastContext';
import { formatDateTime } from '../utils/formatters';

export default function StockMovementsPage() {
  const toast = useToast();
  const [searchParams] = useSearchParams();

  const [movements, setMovements] = useState([]);
  const [products, setProducts] = useState([]);
  const [meta, setMeta] = useState(null);
  const [loading, setLoading] = useState(true);

  const [productId, setProductId] = useState(searchParams.get('product_id') || '');
  const [movementType, setMovementType] = useState('');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [page, setPage] = useState(1);

  useEffect(() => {
    apiClient
      .get('/products?per_page=100')
      .then((res) => setProducts(res.data?.data || []))
      .catch(() => {});
  }, []);

  const loadMovements = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams({ page: String(page), per_page: '15' });
      if (productId) params.set('product_id', productId);
      if (movementType) params.set('movement_type', movementType);
      if (startDate) params.set('start_date', startDate);
      if (endDate) params.set('end_date', endDate);

      const res = await apiClient.get(`/inventory/movements?${params.toString()}`);
      setMovements(res.data?.data || []);
      setMeta(res.data?.meta || null);
    } catch (err) {
      toast.error(extractErrorMessage(err, 'Failed to fetch stock movements'));
    } finally {
      setLoading(false);
    }
  }, [page, productId, movementType, startDate, endDate]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    loadMovements();
  }, [loadMovements]);

  return (
    <div className="card">
      <div className="card-header">
        <div className="filters-row">
          <select
            className="select-control"
            value={productId}
            onChange={(e) => {
              setProductId(e.target.value);
              setPage(1);
            }}
          >
            <option value="">All Products</option>
            {products.map((p) => (
              <option key={p.product_id} value={p.product_id}>
                {p.product_name} ({p.sku})
              </option>
            ))}
          </select>

          <select
            className="select-control"
            value={movementType}
            onChange={(e) => {
              setMovementType(e.target.value);
              setPage(1);
            }}
          >
            <option value="">All Movement Types</option>
            <option value="STOCK_IN">STOCK_IN</option>
            <option value="STOCK_OUT">STOCK_OUT</option>
            <option value="SALE">SALE</option>
            <option value="SALE_RETURN">SALE_RETURN</option>
            <option value="ADJUSTMENT">ADJUSTMENT</option>
          </select>

          <input
            type="date"
            className="input-control"
            value={startDate}
            onChange={(e) => {
              setStartDate(e.target.value);
              setPage(1);
            }}
            aria-label="Start date"
          />
          <input
            type="date"
            className="input-control"
            value={endDate}
            onChange={(e) => {
              setEndDate(e.target.value);
              setPage(1);
            }}
            aria-label="End date"
          />
        </div>
      </div>

      {loading ? (
        <LoadingSpinner label="Loading stock movements..." />
      ) : movements.length === 0 ? (
        <EmptyState
          title="No stock movements recorded"
          description="Stock changes from orders or manual adjustments appear here."
        />
      ) : (
        <>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Product</th>
                  <th>Type</th>
                  <th>Qty</th>
                  <th>Previous</th>
                  <th>New</th>
                  <th>Reason</th>
                  <th>Reference Order</th>
                  <th>Date &amp; Time</th>
                </tr>
              </thead>
              <tbody>
                {movements.map((m) => (
                  <tr key={m.movement_id}>
                    <td>#{m.movement_id}</td>
                    <td><strong>{m.product_name}</strong></td>
                    <td><StatusBadge value={m.movement_type} /></td>
                    <td>{m.quantity}</td>
                    <td>{m.previous_stock}</td>
                    <td><strong>{m.new_stock}</strong></td>
                    <td>{m.reason}</td>
                    <td>{m.reference_order_number || '—'}</td>
                    <td>{formatDateTime(m.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination meta={meta} onPageChange={setPage} />
        </>
      )}
    </div>
  );
}
