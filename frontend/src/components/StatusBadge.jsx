const BADGE_MAP = {
  'In Stock': 'badge-success',
  'Low Stock': 'badge-warning',
  'Out of Stock': 'badge-danger',
  Pending: 'badge-warning',
  Processing: 'badge-info',
  Completed: 'badge-success',
  Cancelled: 'badge-danger',
  Active: 'badge-success',
  Inactive: 'badge-neutral',
  STOCK_IN: 'badge-success',
  STOCK_OUT: 'badge-warning',
  SALE: 'badge-info',
  SALE_RETURN: 'badge-neutral',
  ADJUSTMENT: 'badge-warning',
  admin: 'badge-info',
  staff: 'badge-neutral',
};

export default function StatusBadge({ value }) {
  const cls = BADGE_MAP[value] || 'badge-neutral';
  return <span className={`status-badge ${cls}`}>{value}</span>;
}
