CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE TABLE IF NOT EXISTS employees (
 employee_id text PRIMARY KEY, employee_name text NOT NULL,
 role text NOT NULL DEFAULT 'UNASSIGNED' CHECK (role IN ('ADMIN','RSM','DSM','PSO','DEPOT','UNASSIGNED')),
 password_hash text, is_active boolean NOT NULL DEFAULT true,
 must_change_password boolean NOT NULL DEFAULT true,
 created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS team_assignments (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), employee_id text NOT NULL REFERENCES employees(employee_id),
 manager_employee_id text REFERENCES employees(employee_id), assigned_by text NOT NULL REFERENCES employees(employee_id),
 active boolean NOT NULL DEFAULT true, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS customers (
 customer_code text PRIMARY KEY, customer_name text NOT NULL, address text,
 source_rsm text, source_dsm text, source_psr text, route text,
 is_active boolean NOT NULL DEFAULT true, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS products (
 product_code text PRIMARY KEY, product_name text NOT NULL,
 trade_price numeric(12,2) NOT NULL CHECK(trade_price>=0),
 is_visible boolean NOT NULL DEFAULT true, vat_rate numeric(5,2)
);
CREATE TABLE IF NOT EXISTS orders (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), order_no text UNIQUE NOT NULL,
 customer_code text NOT NULL REFERENCES customers(customer_code),
 creator_employee_id text NOT NULL REFERENCES employees(employee_id),
 assigned_employee_id text NOT NULL REFERENCES employees(employee_id),
 approval_status text NOT NULL DEFAULT 'PENDING' CHECK(approval_status IN ('PENDING','SUCCESSFUL','DELETED')),
 fulfillment_status text NOT NULL DEFAULT 'DRAFT' CHECK(fulfillment_status IN ('DRAFT','SUBMITTED','SENT_TO_DEPOT','PROCESSING','PARTIALLY_AVAILABLE','READY_FOR_DELIVERY','DELIVERED','REJECTED')),
 order_date timestamptz NOT NULL DEFAULT now(), approved_by text REFERENCES employees(employee_id), approved_at timestamptz,
 created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS order_items (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), order_id uuid NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
 product_code text NOT NULL REFERENCES products(product_code), quantity numeric(12,2) NOT NULL CHECK(quantity>0),
 trade_price numeric(12,2) NOT NULL CHECK(trade_price>=0), batch_no text, expiry_date date,
 available_quantity numeric(12,2), free_quantity numeric(12,2) NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS order_audit (
 id bigserial PRIMARY KEY, order_id uuid NOT NULL REFERENCES orders(id),
 actor_employee_id text NOT NULL REFERENCES employees(employee_id), action text NOT NULL,
 old_value jsonb, new_value jsonb, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_orders_assigned_date ON orders(assigned_employee_id, order_date DESC);
CREATE INDEX IF NOT EXISTS idx_orders_approval ON orders(approval_status, order_date DESC);
CREATE INDEX IF NOT EXISTS idx_customers_name ON customers USING gin(to_tsvector('simple', coalesce(customer_name,'')));
CREATE INDEX IF NOT EXISTS idx_products_name ON products USING gin(to_tsvector('simple', product_name));
