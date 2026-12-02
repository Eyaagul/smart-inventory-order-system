# Database ER Diagram, Table Relationships & REST API Specification

## 1. Entity-Relationship (ER) Diagram

```mermaid
erDiagram
    USERS ||--o{ ORDERS : "creates (created_by)"
    USERS ||--o{ STOCK_MOVEMENTS : "records (created_by)"
    CATEGORIES ||--o{ PRODUCTS : "classifies"
    PRODUCTS ||--|| INVENTORY : "tracks stock"
    PRODUCTS ||--o{ ORDER_ITEMS : "ordered in"
    PRODUCTS ||--o{ STOCK_MOVEMENTS : "has movements"
    CUSTOMERS ||--o{ ORDERS : "places"
    ORDERS ||--|{ ORDER_ITEMS : "contains"
    ORDERS |o--o{ STOCK_MOVEMENTS : "references (nullable)"

    USERS {
        int user_id PK
        varchar username UK
        varchar email UK
        varchar password_hash
        enum role
        boolean is_active
        datetime created_at
    }

    CATEGORIES {
        int category_id PK
        varchar category_name UK
        text description
        boolean is_active
        datetime created_at
    }

    PRODUCTS {
        int product_id PK
        int category_id FK
        varchar sku UK
        varchar product_name
        text description
        decimal purchase_price
        decimal selling_price
        int reorder_level
        boolean is_active
        datetime created_at
        datetime updated_at
    }

    CUSTOMERS {
        int customer_id PK
        varchar customer_name
        varchar email UK
        varchar phone
        text address
        boolean is_active
        datetime created_at
    }

    INVENTORY {
        int inventory_id PK
        int product_id FK
        int available_quantity
        datetime updated_at
    }

    ORDERS {
        int order_id PK
        int customer_id FK
        varchar order_number UK
        datetime order_date
        decimal total_amount
        enum order_status
        int created_by FK
        datetime created_at
    }

    ORDER_ITEMS {
        int item_id PK
        int order_id FK
        int product_id FK
        int quantity
        decimal unit_price
        decimal subtotal
    }

    STOCK_MOVEMENTS {
        int movement_id PK
        int product_id FK
        enum movement_type
        int quantity
        int previous_stock
        int new_stock
        varchar reason
        int reference_order_id FK
        int created_by FK
        datetime created_at
    }
```

## 2. Table Relationships

1. **`categories` → `products` (1:N)**: One category contains many products (`products.category_id → categories.category_id`, `ON DELETE RESTRICT`). Categories with active products cannot be deactivated/deleted unless products are safely reassigned.
2. **`products` ↔ `inventory` (1:1)**: Each product has exactly one inventory row (`inventory.product_id` has a `UNIQUE` FK to `products.product_id`), guaranteeing a single source of truth for `available_quantity` with a DB `CHECK (available_quantity >= 0)` constraint.
3. **`customers` → `orders` (1:N)**: A customer can place many orders (`orders.customer_id → customers.customer_id`, `ON DELETE RESTRICT`). Customers are soft-deactivated so historical orders remain intact.
4. **`users` → `orders` (1:N)**: Every order records the authenticated user who created it (`orders.created_by → users.user_id`).
5. **`orders` → `order_items` (1:N)**: An order contains one or more line items (`order_items.order_id → orders.order_id`, unique per `(order_id, product_id)`).
6. **`products` → `order_items` (1:N)**: A product can appear in many historical orders. `order_items.unit_price` snapshots `products.selling_price` at purchase time so later price edits never alter historical orders.
7. **`products` → `stock_movements` (1:N)**: Every stock mutation (`STOCK_IN`, `STOCK_OUT`, `SALE`, `SALE_RETURN`, `ADJUSTMENT`) appends an immutable audit record storing `previous_stock` and `new_stock`.
8. **`orders` → `stock_movements` (1:N, Optional)**: Order-driven deductions (`SALE`) and cancellations (`SALE_RETURN`) link `reference_order_id → orders.order_id`. Manual movements (`STOCK_IN`, `STOCK_OUT`, `ADJUSTMENT`) leave `reference_order_id` as `NULL`.
9. **`users` → `stock_movements` (1:N)**: Every stock movement records the user (`created_by`) responsible for the change.

## 3. REST API Endpoints Summary

All endpoints except `/api/auth/login`, `/api/auth/register`, `/api/auth/refresh`, and `/api/health` require `Authorization: Bearer <access_token>`.

| Group | Method & Path | Description | Access |
|---|---|---|---|
| Health | `GET /api/health` | Service & DB connectivity check | Public |
| Auth | `POST /api/auth/register` | Register a new staff user | Public |
| Auth | `POST /api/auth/login` | Authenticate with username/email + password | Public |
| Auth | `GET /api/auth/me` | Current user profile | Authenticated |
| Auth | `POST /api/auth/refresh` | Refresh access token | Refresh Token |
| Users | `GET /api/users` | List users (paginated, filterable) | Admin |
| Users | `POST /api/users` | Create user with role (`admin`/`staff`) | Admin |
| Users | `PATCH /api/users/{id}` | Update user role / active status / password | Admin |
| Users | `DELETE /api/users/{id}` | Deactivate user | Admin |
| Dashboard | `GET /api/dashboard/summary` | KPIs, recent orders, low-stock alerts, recent products & movements | Authenticated |
| Dashboard | `GET /api/dashboard/sales` | Monthly sales & order status distribution | Authenticated |
| Dashboard | `GET /api/dashboard/top-products` | Best-selling products | Authenticated |
| Dashboard | `GET /api/dashboard/low-stock` | Low/out-of-stock products & category stock distribution | Authenticated |
| Categories | `GET /api/categories` | List categories (search, active filter, pagination) | Authenticated |
| Categories | `POST /api/categories` | Create category | Authenticated |
| Categories | `GET /api/categories/{id}` | Get category details | Authenticated |
| Categories | `PUT /api/categories/{id}` | Update category | Authenticated |
| Categories | `DELETE /api/categories/{id}` | Deactivate category (supports `?reassign_to=<id>`) | Authenticated |
| Products | `GET /api/products` | List products (search, category, availability, sort, pagination) | Authenticated |
| Products | `POST /api/products` | Create product + initial inventory record | Authenticated |
| Products | `GET /api/products/{id}` | Get product details + stock status | Authenticated |
| Products | `PUT /api/products/{id}` | Update product (historical orders preserved) | Authenticated |
| Products | `DELETE /api/products/{id}` | Soft-deactivate product | Authenticated |
| Customers | `GET /api/customers` | List customers (search, active filter, pagination) | Authenticated |
| Customers | `POST /api/customers` | Create customer (validates email & phone) | Authenticated |
| Customers | `GET /api/customers/{id}` | Customer profile, purchase summary & order history | Authenticated |
| Customers | `PUT /api/customers/{id}` | Update customer | Authenticated |
| Customers | `DELETE /api/customers/{id}` | Soft-deactivate customer | Authenticated |
| Inventory | `GET /api/inventory` | Inventory list with stock status & filtering | Authenticated |
| Inventory | `POST /api/inventory/stock-in` | Add incoming stock + `STOCK_IN` movement | Authenticated |
| Inventory | `POST /api/inventory/stock-out` | Record outgoing stock + `STOCK_OUT` movement | Authenticated |
| Inventory | `POST /api/inventory/adjustment` | Manual stock adjustment with reason + `ADJUSTMENT` movement | Authenticated |
| Inventory | `GET /api/inventory/movements` | Stock movement audit log (filter by product, type, date range) | Authenticated |
| Orders | `GET /api/orders` | List orders (status, customer, date range, search, pagination) | Authenticated |
| Orders | `POST /api/orders` | Transactional multi-item order creation + stock deduction | Authenticated |
| Orders | `GET /api/orders/{id}` | Order details, items, and stock movements | Authenticated |
| Orders | `PATCH /api/orders/{id}/status` | Transition status (`Pending` → `Processing` → `Completed`) | Authenticated |
| Orders | `POST /api/orders/{id}/cancel` | Cancel eligible order + restore stock atomically | Authenticated |
| Reports | `GET /api/reports/sales` | Daily/weekly/monthly/yearly sales + status summary | Authenticated |
| Reports | `GET /api/reports/inventory` | Inventory valuation (cost & retail) + low-stock list | Authenticated |
| Reports | `GET /api/reports/top-products` | Top-selling products in date range | Authenticated |
| Reports | `GET /api/reports/customer-purchases` | Customer purchase aggregation in date range | Authenticated |
