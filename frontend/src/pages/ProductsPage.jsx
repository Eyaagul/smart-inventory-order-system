import { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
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
  category_id: '',
  sku: '',
  product_name: '',
  description: '',
  purchase_price: '',
  selling_price: '',
  reorder_level: '10',
  initial_stock: '0',
};

export default function ProductsPage() {
  const toast = useToast();
  const [searchParams] = useSearchParams();

  const [products, setProducts] = useState([]);
  const [categories, setCategories] = useState([]);
  const [meta, setMeta] = useState(null);
  const [loading, setLoading] = useState(true);

  const [search, setSearch] = useState(searchParams.get('search') || '');
  const [categoryFilter, setCategoryFilter] = useState('');
  const [availabilityFilter, setAvailabilityFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('true');
  const [sortBy, setSortBy] = useState('created_at');
  const [sortDir, setSortDir] = useState('desc');
  const [page, setPage] = useState(1);

  const [formOpen, setFormOpen] = useState(false);
  const [editingProduct, setEditingProduct] = useState(null);
  const [form, setForm] = useState(INITIAL_FORM);
  const [saving, setSaving] = useState(false);

  const [detailProduct, setDetailProduct] = useState(null);
  const [confirmDeactivate, setConfirmDeactivate] = useState(null);
  const [deactivating, setDeactivating] = useState(false);

  const loadCategories = useCallback(async () => {
    try {
      const res = await apiClient.get('/categories?per_page=100&is_active=true');
      setCategories(res.data?.data || []);
    } catch {
      // Ignore secondary lookup failure
    }
  }, []);

  const loadProducts = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams({
        page: String(page),
        per_page: '10',
        sort_by: sortBy,
        sort_dir: sortDir,
      });
      if (search.trim()) params.set('search', search.trim());
      if (categoryFilter) params.set('category_id', categoryFilter);
      if (availabilityFilter) params.set('availability', availabilityFilter);
      if (statusFilter) params.set('is_active', statusFilter);

      const res = await apiClient.get(`/products?${params.toString()}`);
      setProducts(res.data?.data || []);
      setMeta(res.data?.meta || null);
    } catch (err) {
      toast.error(extractErrorMessage(err, 'Failed to fetch products'));
    } finally {
      setLoading(false);
    }
  }, [page, search, categoryFilter, availabilityFilter, statusFilter, sortBy, sortDir]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    loadCategories();
  }, [loadCategories]);

  useEffect(() => {
    loadProducts();
  }, [loadProducts]);

  const openCreateModal = () => {
    setEditingProduct(null);
    setForm({
      ...INITIAL_FORM,
      category_id: categories[0]?.category_id ? String(categories[0].category_id) : '',
    });
    setFormOpen(true);
  };

  const openEditModal = (prod) => {
    setEditingProduct(prod);
    setForm({
      category_id: String(prod.category_id),
      sku: prod.sku,
      product_name: prod.product_name,
      description: prod.description || '',
      purchase_price: String(prod.purchase_price),
      selling_price: String(prod.selling_price),
      reorder_level: String(prod.reorder_level),
      initial_stock: String(prod.available_quantity),
    });
    setFormOpen(true);
  };

  const handleSaveProduct = async (e) => {
    e.preventDefault();
    if (!form.category_id) {
      toast.error('Please select a category first.');
      return;
    }
    setSaving(true);
    try {
      const payload = {
        category_id: Number(form.category_id),
        sku: form.sku.trim(),
        product_name: form.product_name.trim(),
        description: form.description.trim() || null,
        purchase_price: Number(form.purchase_price),
        selling_price: Number(form.selling_price),
        reorder_level: Number(form.reorder_level),
      };

      if (editingProduct) {
        await apiClient.put(`/products/${editingProduct.product_id}`, payload);
        toast.success('Product updated successfully');
      } else {
        payload.initial_stock = Number(form.initial_stock || 0);
        await apiClient.post('/products', payload);
        toast.success('Product created successfully');
      }
      setFormOpen(false);
      loadProducts();
    } catch (err) {
      toast.error(extractErrorMessage(err, 'Unable to save product'));
    } finally {
      setSaving(false);
    }
  };

  const handleDeactivate = async () => {
    if (!confirmDeactivate) return;
    setDeactivating(true);
    try {
      await apiClient.delete(`/products/${confirmDeactivate.product_id}`);
      toast.success('Product deactivated (historical orders preserved)');
      setConfirmDeactivate(null);
      loadProducts();
    } catch (err) {
      toast.error(extractErrorMessage(err, 'Failed to deactivate product'));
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
              placeholder="Search name or SKU..."
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
            />
          </div>

          <select
            className="select-control"
            value={categoryFilter}
            onChange={(e) => {
              setCategoryFilter(e.target.value);
              setPage(1);
            }}
          >
            <option value="">All Categories</option>
            {categories.map((c) => (
              <option key={c.category_id} value={c.category_id}>
                {c.category_name}
              </option>
            ))}
          </select>

          <select
            className="select-control"
            value={availabilityFilter}
            onChange={(e) => {
              setAvailabilityFilter(e.target.value);
              setPage(1);
            }}
          >
            <option value="">All Availability</option>
            <option value="in_stock">In Stock</option>
            <option value="low_stock">Low Stock</option>
            <option value="out_of_stock">Out of Stock</option>
          </select>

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

          <select
            className="select-control"
            value={`${sortBy}:${sortDir}`}
            onChange={(e) => {
              const [sb, sd] = e.target.value.split(':');
              setSortBy(sb);
              setSortDir(sd);
              setPage(1);
            }}
          >
            <option value="created_at:desc">Newest First</option>
            <option value="product_name:asc">Name (A-Z)</option>
            <option value="selling_price:desc">Price (High-Low)</option>
            <option value="available_quantity:asc">Stock (Low-High)</option>
          </select>
        </div>

        <button type="button" className="btn btn-primary" onClick={openCreateModal}>
          <Plus size={16} /> Add Product
        </button>
      </div>

      {loading ? (
        <LoadingSpinner label="Loading products..." />
      ) : products.length === 0 ? (
        <EmptyState
          title="No products found"
          description="Create your first product or adjust filters."
          action={
            <button type="button" className="btn btn-primary" onClick={openCreateModal}>
              <Plus size={16} /> Add Product
            </button>
          }
        />
      ) : (
        <>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>SKU</th>
                  <th>Product Name</th>
                  <th>Category</th>
                  <th>Purchase</th>
                  <th>Selling</th>
                  <th>Stock</th>
                  <th>Status</th>
                  <th>Created</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {products.map((p) => (
                  <tr key={p.product_id}>
                    <td><code>{p.sku}</code></td>
                    <td><strong>{p.product_name}</strong></td>
                    <td>{p.category_name}</td>
                    <td>{formatCurrency(p.purchase_price)}</td>
                    <td>{formatCurrency(p.selling_price)}</td>
                    <td>
                      {p.available_quantity}{' '}
                      <StatusBadge value={p.stock_status} />
                    </td>
                    <td>
                      <StatusBadge value={p.is_active ? 'Active' : 'Inactive'} />
                    </td>
                    <td>{formatDate(p.created_at)}</td>
                    <td>
                      <div className="actions-cell">
                        <button
                          type="button"
                          className="btn btn-ghost btn-sm"
                          title="View Details"
                          onClick={() => setDetailProduct(p)}
                        >
                          <Eye size={15} />
                        </button>
                        <button
                          type="button"
                          className="btn btn-ghost btn-sm"
                          title="Edit Product"
                          onClick={() => openEditModal(p)}
                        >
                          <Edit2 size={15} />
                        </button>
                        {p.is_active && (
                          <button
                            type="button"
                            className="btn btn-ghost btn-sm"
                            title="Deactivate Product"
                            style={{ color: 'var(--danger)' }}
                            onClick={() => setConfirmDeactivate(p)}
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
        title={editingProduct ? 'Edit Product' : 'Add New Product'}
        footer={
          <>
            <button type="button" className="btn btn-secondary" onClick={() => setFormOpen(false)}>
              Cancel
            </button>
            <button type="submit" form="product-form" className="btn btn-primary" disabled={saving}>
              {saving ? 'Saving...' : editingProduct ? 'Save Changes' : 'Create Product'}
            </button>
          </>
        }
      >
        <form id="product-form" className="form-grid" onSubmit={handleSaveProduct}>
          <div className="form-field">
            <label>Category *</label>
            <select
              className="select-control"
              required
              value={form.category_id}
              onChange={(e) => setForm({ ...form, category_id: e.target.value })}
            >
              <option value="">Select category</option>
              {categories.map((c) => (
                <option key={c.category_id} value={c.category_id}>
                  {c.category_name}
                </option>
              ))}
            </select>
          </div>
          <div className="form-field">
            <label>SKU *</label>
            <input
              type="text"
              className="input-control"
              required
              placeholder="e.g. ELEC-1001"
              value={form.sku}
              onChange={(e) => setForm({ ...form, sku: e.target.value })}
            />
          </div>
          <div className="form-field full">
            <label>Product Name *</label>
            <input
              type="text"
              className="input-control"
              required
              value={form.product_name}
              onChange={(e) => setForm({ ...form, product_name: e.target.value })}
            />
          </div>
          <div className="form-field">
            <label>Purchase Price *</label>
            <input
              type="number"
              step="0.01"
              min="0"
              className="input-control"
              required
              value={form.purchase_price}
              onChange={(e) => setForm({ ...form, purchase_price: e.target.value })}
            />
          </div>
          <div className="form-field">
            <label>Selling Price *</label>
            <input
              type="number"
              step="0.01"
              min="0"
              className="input-control"
              required
              value={form.selling_price}
              onChange={(e) => setForm({ ...form, selling_price: e.target.value })}
            />
          </div>
          <div className="form-field">
            <label>Reorder Level *</label>
            <input
              type="number"
              min="0"
              className="input-control"
              required
              value={form.reorder_level}
              onChange={(e) => setForm({ ...form, reorder_level: e.target.value })}
            />
          </div>
          {!editingProduct && (
            <div className="form-field">
              <label>Initial Stock</label>
              <input
                type="number"
                min="0"
                className="input-control"
                value={form.initial_stock}
                onChange={(e) => setForm({ ...form, initial_stock: e.target.value })}
              />
            </div>
          )}
          <div className="form-field full">
            <label>Description</label>
            <textarea
              rows={3}
              className="textarea-control"
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
            />
          </div>
        </form>
      </Modal>

      <Modal
        open={Boolean(detailProduct)}
        onClose={() => setDetailProduct(null)}
        title={detailProduct ? `Product #${detailProduct.product_id} — ${detailProduct.product_name}` : ''}
      >
        {detailProduct && (
          <div className="form-grid">
            <div><strong>SKU:</strong> {detailProduct.sku}</div>
            <div><strong>Category:</strong> {detailProduct.category_name}</div>
            <div><strong>Purchase Price:</strong> {formatCurrency(detailProduct.purchase_price)}</div>
            <div><strong>Selling Price:</strong> {formatCurrency(detailProduct.selling_price)}</div>
            <div><strong>Available Stock:</strong> {detailProduct.available_quantity}</div>
            <div><strong>Reorder Level:</strong> {detailProduct.reorder_level}</div>
            <div><strong>Availability:</strong> <StatusBadge value={detailProduct.stock_status} /></div>
            <div><strong>Account Status:</strong> <StatusBadge value={detailProduct.is_active ? 'Active' : 'Inactive'} /></div>
            <div className="form-field full">
              <strong>Description:</strong>
              <span style={{ color: 'var(--text-secondary)' }}>
                {detailProduct.description || 'No description provided.'}
              </span>
            </div>
          </div>
        )}
      </Modal>

      <ConfirmDialog
        open={Boolean(confirmDeactivate)}
        onClose={() => setConfirmDeactivate(null)}
        onConfirm={handleDeactivate}
        loading={deactivating}
        title="Deactivate Product"
        confirmLabel="Deactivate"
        message={`Deactivate "${confirmDeactivate?.product_name}" (${confirmDeactivate?.sku})? Historical orders and stock movements will remain intact.`}
      />
    </div>
  );
}
