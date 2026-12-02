import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  Clock,
  DollarSign,
  Package,
  ShoppingCart,
  Users,
  Warehouse,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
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
import { formatCurrency, formatDateTime, formatNumber } from '../utils/formatters';

const STATUS_COLORS = {
  Pending: '#d97706',
  Processing: '#2563eb',
  Completed: '#059669',
  Cancelled: '#dc2626',
};

export default function DashboardPage() {
  const toast = useToast();
  const [loading, setLoading] = useState(true);
  const [summary, setSummary] = useState(null);
  const [salesData, setSalesData] = useState(null);
  const [topProducts, setTopProducts] = useState([]);
  const [lowStockData, setLowStockData] = useState(null);

  useEffect(() => {
    let active = true;
    const loadDashboard = async () => {
      setLoading(true);
      try {
        const [sumRes, salesRes, topRes, lowRes] = await Promise.all([
          apiClient.get('/dashboard/summary'),
          apiClient.get('/dashboard/sales?period=monthly'),
          apiClient.get('/dashboard/top-products?limit=6'),
          apiClient.get('/dashboard/low-stock'),
        ]);
        if (!active) return;
        setSummary(sumRes.data?.data);
        setSalesData(salesRes.data?.data);
        setTopProducts(topRes.data?.data || []);
        setLowStockData(lowRes.data?.data);
      } catch (err) {
        if (active) toast.error(extractErrorMessage(err, 'Failed to load dashboard'));
      } finally {
        if (active) setLoading(false);
      }
    };
    loadDashboard();
    return () => {
      active = false;
    };
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  if (loading) {
    return <LoadingSpinner label="Loading operational dashboard..." />;
  }

  const kpis = summary?.kpis || {};
  const kpiCards = [
    { label: 'Total Products', value: formatNumber(kpis.total_products), icon: Package, tone: 'blue' },
    { label: 'Available Stock', value: formatNumber(kpis.total_available_stock), icon: Warehouse, tone: 'green' },
    { label: 'Total Customers', value: formatNumber(kpis.total_customers), icon: Users, tone: 'blue' },
    { label: 'Total Orders', value: formatNumber(kpis.total_orders), icon: ShoppingCart, tone: 'blue' },
    { label: 'Total Sales', value: formatCurrency(kpis.total_sales), icon: DollarSign, tone: 'green' },
    { label: 'Pending Orders', value: formatNumber(kpis.pending_orders), icon: Clock, tone: 'amber' },
    { label: 'Low-Stock Items', value: formatNumber(kpis.low_stock_products), icon: AlertTriangle, tone: 'red' },
  ];

  const monthlySeries = salesData?.series || [];
  const statusSeries = salesData?.order_status_summary || [];
  const categoryDist = lowStockData?.category_distribution || [];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
      <div className="kpi-grid">
        {kpiCards.map((card) => {
          const Icon = card.icon;
          return (
            <div key={card.label} className="kpi-card">
              <div>
                <div className="kpi-label">{card.label}</div>
                <div className="kpi-value">{card.value}</div>
              </div>
              <div className={`kpi-icon ${card.tone}`}>
                <Icon size={18} />
              </div>
            </div>
          );
        })}
      </div>

      <div className="grid-2">
        <div className="card">
          <div className="card-header">
            <div>
              <h3 className="card-title">Monthly Sales Revenue</h3>
              <p className="card-subtitle">Excludes cancelled orders</p>
            </div>
          </div>
          <div className="card-body" style={{ height: 280 }}>
            {monthlySeries.length === 0 ? (
              <EmptyState title="No sales data yet" description="Create an order to view monthly sales trends." />
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={monthlySeries}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="period" tick={{ fontSize: 12 }} />
                  <YAxis tick={{ fontSize: 12 }} />
                  <Tooltip formatter={(val) => formatCurrency(val)} />
                  <Area type="monotone" dataKey="total_sales" name="Sales" stroke="#2563eb" fill="#dbeafe" strokeWidth={2} />
                </AreaChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <div>
              <h3 className="card-title">Order Status Distribution</h3>
              <p className="card-subtitle">Orders grouped by lifecycle state</p>
            </div>
          </div>
          <div className="card-body" style={{ height: 280 }}>
            {statusSeries.length === 0 ? (
              <EmptyState title="No orders recorded" description="Order statuses will appear once orders are placed." />
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={statusSeries}
                    dataKey="order_count"
                    nameKey="order_status"
                    cx="50%"
                    cy="50%"
                    outerRadius={85}
                    label
                  >
                    {statusSeries.map((entry) => (
                      <Cell
                        key={entry.order_status}
                        fill={STATUS_COLORS[entry.order_status] || '#64748b'}
                      />
                    ))}
                  </Pie>
                  <Tooltip />
                  <Legend />
                </PieChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <div>
              <h3 className="card-title">Best-Selling Products</h3>
              <p className="card-subtitle">Units sold across active orders</p>
            </div>
          </div>
          <div className="card-body" style={{ height: 280 }}>
            {topProducts.length === 0 ? (
              <EmptyState title="No product sales yet" description="Best-selling items appear after order creation." />
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={topProducts}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="product_name" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Bar dataKey="units_sold" name="Units Sold" fill="#059669" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <div>
              <h3 className="card-title">Inventory Category Distribution</h3>
              <p className="card-subtitle">Available units by category</p>
            </div>
          </div>
          <div className="card-body" style={{ height: 280 }}>
            {categoryDist.length === 0 ? (
              <EmptyState title="No inventory categories" description="Add categories and products to visualize stock distribution." />
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={categoryDist}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="category_name" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Bar dataKey="total_units" name="Available Units" fill="#2563eb" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>
      </div>

      <div className="grid-2">
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Recent Orders</h3>
            <Link to="/orders" className="btn btn-secondary btn-sm">View All</Link>
          </div>
          <div className="table-wrap">
            {summary?.recent_orders?.length ? (
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Order #</th>
                    <th>Customer</th>
                    <th>Total</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {summary.recent_orders.map((o) => (
                    <tr key={o.order_id}>
                      <td><strong>{o.order_number}</strong></td>
                      <td>{o.customer_name}</td>
                      <td>{formatCurrency(o.total_amount)}</td>
                      <td><StatusBadge value={o.order_status} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <EmptyState title="No recent orders" description="New orders will appear here." />
            )}
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Low-Stock Alerts</h3>
            <Link to="/inventory" className="btn btn-secondary btn-sm">Manage Stock</Link>
          </div>
          <div className="table-wrap">
            {summary?.low_stock_alerts?.length ? (
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Product</th>
                    <th>SKU</th>
                    <th>Qty</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {summary.low_stock_alerts.map((item) => (
                    <tr key={item.product_id}>
                      <td><strong>{item.product_name}</strong></td>
                      <td>{item.sku}</td>
                      <td>{item.available_quantity} / {item.reorder_level}</td>
                      <td><StatusBadge value={item.stock_status} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <EmptyState title="No low-stock alerts" description="All active items are above reorder thresholds." />
            )}
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Recently Added Products</h3>
            <Link to="/products" className="btn btn-secondary btn-sm">View Catalog</Link>
          </div>
          <div className="table-wrap">
            {summary?.recently_added_products?.length ? (
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Product</th>
                    <th>Category</th>
                    <th>Price</th>
                    <th>Stock</th>
                  </tr>
                </thead>
                <tbody>
                  {summary.recently_added_products.map((p) => (
                    <tr key={p.product_id}>
                      <td><strong>{p.product_name}</strong></td>
                      <td>{p.category_name}</td>
                      <td>{formatCurrency(p.selling_price)}</td>
                      <td>{p.available_quantity}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <EmptyState title="No products yet" description="Add products in Product Management." />
            )}
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Recent Inventory Movements</h3>
            <Link to="/stock-movements" className="btn btn-secondary btn-sm">Full Log</Link>
          </div>
          <div className="table-wrap">
            {summary?.recent_movements?.length ? (
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Product</th>
                    <th>Type</th>
                    <th>Change</th>
                    <th>Date</th>
                  </tr>
                </thead>
                <tbody>
                  {summary.recent_movements.map((m) => (
                    <tr key={m.movement_id}>
                      <td><strong>{m.product_name}</strong></td>
                      <td><StatusBadge value={m.movement_type} /></td>
                      <td>{m.previous_stock} → {m.new_stock}</td>
                      <td>{formatDateTime(m.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <EmptyState title="No movements yet" description="Stock changes appear here automatically." />
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
