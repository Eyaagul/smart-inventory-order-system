import { useEffect, useRef, useState } from 'react';
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import {
  ArrowLeftRight,
  BarChart3,
  Bell,
  Boxes,
  FolderTree,
  LayoutDashboard,
  LogOut,
  Menu,
  Package,
  Search,
  Settings,
  ShoppingCart,
  UserCog,
  Users,
  Warehouse,
} from 'lucide-react';
import apiClient from '../api/client';
import { useAuth } from '../context/AuthContext';

const PAGE_TITLES = {
  '/dashboard': 'Dashboard',
  '/products': 'Product Management',
  '/categories': 'Category Management',
  '/inventory': 'Inventory Management',
  '/customers': 'Customer Management',
  '/orders': 'Order Management',
  '/stock-movements': 'Stock Movement History',
  '/reports': 'Reports & Analytics',
  '/users': 'User Management',
  '/settings': 'Settings',
};

export default function AppLayout() {
  const { user, isAdmin, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [globalSearch, setGlobalSearch] = useState('');
  const [alerts, setAlerts] = useState([]);
  const [alertsOpen, setAlertsOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);

  const alertsRef = useRef(null);
  const profileRef = useRef(null);

  const pageTitle = PAGE_TITLES[location.pathname] || 'SmartStock IMS';

  useEffect(() => {
    let active = true;
    apiClient
      .get('/dashboard/low-stock')
      .then((res) => {
        if (active) {
          setAlerts(res.data?.data?.low_stock_products || []);
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [location.pathname]);

  useEffect(() => {
    const handleOutside = (e) => {
      if (alertsRef.current && !alertsRef.current.contains(e.target)) {
        setAlertsOpen(false);
      }
      if (profileRef.current && !profileRef.current.contains(e.target)) {
        setProfileOpen(false);
      }
    };
    document.addEventListener('mousedown', handleOutside);
    return () => document.removeEventListener('mousedown', handleOutside);
  }, []);

  const handleGlobalSearch = (e) => {
    e.preventDefault();
    const q = globalSearch.trim();
    if (!q) return;
    navigate(`/products?search=${encodeURIComponent(q)}`);
    setGlobalSearch('');
  };

  const handleLogout = () => {
    logout();
    navigate('/login', { replace: true });
  };

  const navItems = [
    { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
    { to: '/products', label: 'Products', icon: Package },
    { to: '/categories', label: 'Categories', icon: FolderTree },
    { to: '/inventory', label: 'Inventory', icon: Warehouse },
    { to: '/customers', label: 'Customers', icon: Users },
    { to: '/orders', label: 'Orders', icon: ShoppingCart },
    { to: '/stock-movements', label: 'Stock Movements', icon: ArrowLeftRight },
    { to: '/reports', label: 'Reports', icon: BarChart3 },
  ];

  return (
    <div className="app-shell">
      <div
        className={`sidebar-overlay ${sidebarOpen ? 'open' : ''}`}
        onClick={() => setSidebarOpen(false)}
      />

      <aside className={`sidebar ${sidebarOpen ? 'open' : ''}`}>
        <div className="sidebar-brand">
          <div className="brand-mark">
            <Boxes size={18} />
          </div>
          <div>
            <div className="brand-title">SmartStock</div>
            <div className="brand-subtitle">Inventory &amp; Orders</div>
          </div>
        </div>

        <nav className="sidebar-nav">
          <div className="nav-section-label">Operations</div>
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}
                onClick={() => setSidebarOpen(false)}
              >
                <Icon size={17} />
                <span>{item.label}</span>
              </NavLink>
            );
          })}

          <div className="nav-section-label">Administration</div>
          {isAdmin && (
            <NavLink
              to="/users"
              className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}
              onClick={() => setSidebarOpen(false)}
            >
              <UserCog size={17} />
              <span>User Management</span>
            </NavLink>
          )}
          <NavLink
            to="/settings"
            className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}
            onClick={() => setSidebarOpen(false)}
          >
            <Settings size={17} />
            <span>Settings</span>
          </NavLink>
        </nav>

        <div className="sidebar-footer">
          <button type="button" className="nav-item" onClick={handleLogout}>
            <LogOut size={17} />
            <span>Logout</span>
          </button>
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div className="topbar-left">
            <button
              type="button"
              className="mobile-menu-btn"
              onClick={() => setSidebarOpen((v) => !v)}
              aria-label="Toggle navigation"
            >
              <Menu size={20} />
            </button>
            <h1 className="page-heading">{pageTitle}</h1>
          </div>

          <div className="topbar-right">
            <form className="topbar-search" onSubmit={handleGlobalSearch}>
              <Search size={15} className="topbar-search-icon" />
              <input
                type="text"
                placeholder="Search products or SKU..."
                value={globalSearch}
                onChange={(e) => setGlobalSearch(e.target.value)}
              />
            </form>

            <div className="dropdown-wrapper" ref={alertsRef}>
              <button
                type="button"
                className="icon-button"
                onClick={() => setAlertsOpen((v) => !v)}
                aria-label="Stock alerts"
              >
                <Bell size={18} />
                {alerts.length > 0 && (
                  <span className="badge-count">{alerts.length}</span>
                )}
              </button>
              {alertsOpen && (
                <div className="dropdown-menu">
                  <div className="dropdown-header">
                    Low / Out-of-Stock Alerts ({alerts.length})
                  </div>
                  {alerts.length === 0 ? (
                    <div style={{ padding: '12px 10px', fontSize: 13, color: 'var(--text-muted)' }}>
                      All active products are sufficiently stocked.
                    </div>
                  ) : (
                    alerts.slice(0, 6).map((item) => (
                      <button
                        key={item.product_id}
                        type="button"
                        className="dropdown-item"
                        onClick={() => {
                          setAlertsOpen(false);
                          navigate('/inventory?stock_status=low_stock');
                        }}
                      >
                        <span>
                          <strong>{item.product_name}</strong>
                          <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>
                            SKU: {item.sku}
                          </div>
                        </span>
                        <span style={{ fontWeight: 600, color: 'var(--danger)' }}>
                          {item.available_quantity} left
                        </span>
                      </button>
                    ))
                  )}
                </div>
              )}
            </div>

            <div className="dropdown-wrapper" ref={profileRef}>
              <button
                type="button"
                className="profile-pill"
                onClick={() => setProfileOpen((v) => !v)}
              >
                <span className="profile-avatar">
                  {(user?.username || 'U').slice(0, 2).toUpperCase()}
                </span>
                <span className="profile-meta">
                  <span className="profile-name">{user?.username}</span>
                  <span className="profile-role">{user?.role}</span>
                </span>
              </button>

              {profileOpen && (
                <div className="dropdown-menu" style={{ minWidth: 210 }}>
                  <div className="dropdown-header">{user?.email}</div>
                  <button
                    type="button"
                    className="dropdown-item"
                    onClick={() => {
                      setProfileOpen(false);
                      navigate('/settings');
                    }}
                  >
                    <span>Profile &amp; Settings</span>
                    <Settings size={14} />
                  </button>
                  <button
                    type="button"
                    className="dropdown-item"
                    onClick={handleLogout}
                    style={{ color: 'var(--danger)' }}
                  >
                    <span>Logout</span>
                    <LogOut size={14} />
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>

        <main className="page-content">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
