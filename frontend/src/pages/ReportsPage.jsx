import { useCallback, useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import apiClient, { extractErrorMessage } from '../api/client';
import EmptyState from '../components/EmptyState';
import LoadingSpinner from '../components/LoadingSpinner';
import StatusBadge from '../components/StatusBadge';
import { useToast } from '../context/ToastContext';
import { formatCurrency, formatDate, formatNumber } from '../utils/formatters';

export default function ReportsPage() {
  const toast = useToast();
  const [period, setPeriod] = useState('monthly');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [loading, setLoading] = useState(true);

  const [salesReport, setSalesReport] = useState(null);
  const [inventoryReport, setInventoryReport] = useState(null);
  const [topProducts, setTopProducts] = useState([]);
  const [customerPurchases, setCustomerPurchases] = useState([]);

  const loadReports = useCallback(async () => {
    setLoading(true);
    try {
      const rangeParams = new URLSearchParams();
      if (startDate) rangeParams.set('start_date', startDate);
      if (endDate) rangeParams.set('end_date', endDate);

      const salesParams = new URLSearchParams(rangeParams);
      salesParams.set('period', period);

      const [salesRes, invRes, topRes, custRes] = await Promise.all([
        apiClient.get(`/reports/sales?${salesParams.toString()}`),
        apiClient.get('/reports/inventory'),
        apiClient.get(`/reports/top-products?${rangeParams.toString()}`),
        apiClient.get(`/reports/customer-purchases?${rangeParams.toString()}`),
      ]);

      setSalesReport(salesRes.data?.data);
      setInventoryReport(invRes.data?.data);
      setTopProducts(topRes.data?.data || []);
      setCustomerPurchases(custRes.data?.data || []);
    } catch (err) {
      toast.error(extractErrorMessage(err, 'Failed to generate reports'));
    } finally {
      setLoading(false);
    }
  }, [period, startDate, endDate]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    loadReports();
  }, [loadReports]);

  const valuation = inventoryReport?.valuation || {};

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
      <div className="card">
        <div className="card-header">
          <div className="filters-row">
            <select
              className="select-control"
              value={period}
              onChange={(e) => setPeriod(e.target.value)}
            >
              <option value="daily">Daily Sales</option>
              <option value="weekly">Weekly Sales</option>
              <option value="monthly">Monthly Sales</option>
              <option value="yearly">Yearly Sales</option>
            </select>
            <input
              type="date"
              className="input-control"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
            />
            <input
              type="date"
              className="input-control"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
            />
            {(startDate || endDate) && (
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => {
                  setStartDate('');
                  setEndDate('');
                }}
              >
                Clear Dates
              </button>
            )}
          </div>
        </div>
      </div>

      {loading ? (
        <LoadingSpinner label="Aggregating SQL business reports..." />
      ) : (
        <>
          <div className="kpi-grid">
            <div className="kpi-card">
              <div>
                <div className="kpi-label">Filtered Revenue</div>
                <div className="kpi-value">{formatCurrency(salesReport?.summary?.total_revenue)}</div>
              </div>
            </div>
            <div className="kpi-card">
              <div>
                <div className="kpi-label">Active Orders</div>
                <div className="kpi-value">{formatNumber(salesReport?.summary?.total_orders)}</div>
              </div>
            </div>
            <div className="kpi-card">
              <div>
                <div className="kpi-label">Inventory Cost Value</div>
                <div className="kpi-value">{formatCurrency(valuation.total_cost_value)}</div>
              </div>
            </div>
            <div className="kpi-card">
              <div>
                <div className="kpi-label">Inventory Retail Value</div>
                <div className="kpi-value">{formatCurrency(valuation.total_retail_value)}</div>
              </div>
            </div>
          </div>

          <div className="grid-2">
            <div className="card">
              <div className="card-header">
                <h3 className="card-title">Sales Breakdown ({period})</h3>
              </div>
              <div className="card-body" style={{ height: 280 }}>
                {salesReport?.series?.length ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={salesReport.series}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="period" tick={{ fontSize: 12 }} />
                      <YAxis tick={{ fontSize: 12 }} />
                      <Tooltip formatter={(val) => formatCurrency(val)} />
                      <Bar dataKey="total_sales" name="Revenue" fill="#2563eb" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                ) : (
                  <EmptyState title="No sales in selected range" description="Adjust dates or place orders." />
                )}
              </div>
            </div>

            <div className="card">
              <div className="card-header">
                <h3 className="card-title">Order Status Summary</h3>
              </div>
              <div className="table-wrap">
                {salesReport?.order_status_summary?.length ? (
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Status</th>
                        <th>Orders</th>
                        <th>Total Amount</th>
                      </tr>
                    </thead>
                    <tbody>
                      {salesReport.order_status_summary.map((row) => (
                        <tr key={row.order_status}>
                          <td><StatusBadge value={row.order_status} /></td>
                          <td>{row.order_count}</td>
                          <td><strong>{formatCurrency(row.total_amount)}</strong></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                ) : (
                  <EmptyState title="No orders in selected range" />
                )}
              </div>
            </div>
          </div>

          <div className="grid-2">
            <div className="card">
              <div className="card-header">
                <h3 className="card-title">Top-Selling Products</h3>
              </div>
              <div className="table-wrap">
                {topProducts.length ? (
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>SKU</th>
                        <th>Product</th>
                        <th>Units Sold</th>
                        <th>Revenue</th>
                      </tr>
                    </thead>
                    <tbody>
                      {topProducts.map((p) => (
                        <tr key={p.product_id}>
                          <td><code>{p.sku}</code></td>
                          <td><strong>{p.product_name}</strong></td>
                          <td>{p.units_sold}</td>
                          <td>{formatCurrency(p.total_revenue)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                ) : (
                  <EmptyState title="No product sales in range" />
                )}
              </div>
            </div>

            <div className="card">
              <div className="card-header">
                <h3 className="card-title">Low-Stock Products</h3>
              </div>
              <div className="table-wrap">
                {inventoryReport?.low_stock_products?.length ? (
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Product</th>
                        <th>Available</th>
                        <th>Reorder</th>
                        <th>Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {inventoryReport.low_stock_products.map((item) => (
                        <tr key={item.product_id}>
                          <td><strong>{item.product_name}</strong></td>
                          <td>{item.available_quantity}</td>
                          <td>{item.reorder_level}</td>
                          <td><StatusBadge value={item.stock_status} /></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                ) : (
                  <EmptyState title="No low-stock items" description="All active items are sufficiently stocked." />
                )}
              </div>
            </div>
          </div>

          <div className="card">
            <div className="card-header">
              <h3 className="card-title">Customer Purchase History</h3>
            </div>
            <div className="table-wrap">
              {customerPurchases.length ? (
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Customer</th>
                      <th>Email</th>
                      <th>Orders</th>
                      <th>Total Spent</th>
                      <th>Last Order Date</th>
                    </tr>
                  </thead>
                  <tbody>
                    {customerPurchases.map((c) => (
                      <tr key={c.customer_id}>
                        <td><strong>{c.customer_name}</strong></td>
                        <td>{c.email}</td>
                        <td>{c.order_count}</td>
                        <td><strong>{formatCurrency(c.total_spent)}</strong></td>
                        <td>{formatDate(c.last_order_date)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : (
                <EmptyState title="No customer purchase records" />
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
