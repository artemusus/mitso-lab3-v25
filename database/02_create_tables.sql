\c sports_shop

CREATE TABLE app.accounts (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email           VARCHAR(320) NOT NULL UNIQUE,
    password_hash   TEXT NOT NULL,
    full_name       VARCHAR(200) NOT NULL,
    role            VARCHAR(16) NOT NULL CHECK (role IN ('USER', 'OPERATOR', 'ADMIN')),
    email_confirmed BOOLEAN NOT NULL DEFAULT FALSE,
    is_logged_in    BOOLEAN NOT NULL DEFAULT FALSE,
    is_blocked      BOOLEAN NOT NULL DEFAULT FALSE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE app.categories (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name            VARCHAR(100) NOT NULL UNIQUE,
    description     VARCHAR(500),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE app.product_statuses (
    code        VARCHAR(32) PRIMARY KEY,
    title       VARCHAR(100) NOT NULL UNIQUE,
    sort_order  SMALLINT NOT NULL
);

CREATE TABLE app.products (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name            VARCHAR(200) NOT NULL,
    brand           VARCHAR(100) NOT NULL,
    category_id     UUID NOT NULL REFERENCES app.categories(id) ON DELETE RESTRICT,
    price           NUMERIC(10,2) NOT NULL CHECK (price > 0),
    weight          NUMERIC(5,2),
    size            VARCHAR(50),
    material        VARCHAR(100),
    color           VARCHAR(50),
    quantity        INTEGER NOT NULL DEFAULT 0 CHECK (quantity >= 0),
    status_code     VARCHAR(32) NOT NULL REFERENCES app.product_statuses(code),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE app.order_statuses (
    code        VARCHAR(32) PRIMARY KEY,
    title       VARCHAR(100) NOT NULL UNIQUE,
    sort_order  SMALLINT NOT NULL
);

CREATE TABLE app.orders (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id             UUID NOT NULL REFERENCES app.accounts(id) ON DELETE RESTRICT,
    status_code         VARCHAR(32) NOT NULL REFERENCES app.order_statuses(code),
    contact_name        VARCHAR(200) NOT NULL,
    contact_phone       VARCHAR(50) NOT NULL,
    delivery_address    VARCHAR(500),
    total_price         NUMERIC(10,2) NOT NULL DEFAULT 0,
    reserved_quantity   INTEGER NOT NULL DEFAULT 0,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE app.order_items (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    order_id        UUID NOT NULL REFERENCES app.orders(id) ON DELETE CASCADE,
    product_id      UUID NOT NULL REFERENCES app.products(id),
    quantity        INTEGER NOT NULL CHECK (quantity >= 1),
    price_at_order  NUMERIC(10,2) NOT NULL,
    size            VARCHAR(50)
);

CREATE TRIGGER trg_accounts_updated_at
    BEFORE UPDATE ON app.accounts
    FOR EACH ROW EXECUTE FUNCTION app.update_updated_at_column();

CREATE TRIGGER trg_categories_updated_at
    BEFORE UPDATE ON app.categories
    FOR EACH ROW EXECUTE FUNCTION app.update_updated_at_column();

CREATE TRIGGER trg_products_updated_at
    BEFORE UPDATE ON app.products
    FOR EACH ROW EXECUTE FUNCTION app.update_updated_at_column();

CREATE TRIGGER trg_orders_updated_at
    BEFORE UPDATE ON app.orders
    FOR EACH ROW EXECUTE FUNCTION app.update_updated_at_column();

CREATE INDEX idx_products_category ON app.products(category_id);
CREATE INDEX idx_products_status ON app.products(status_code);
CREATE INDEX idx_orders_user ON app.orders(user_id);
CREATE INDEX idx_orders_status ON app.orders(status_code);
CREATE INDEX idx_order_items_order ON app.order_items(order_id);
CREATE INDEX idx_order_items_product ON app.order_items(product_id);
CREATE INDEX idx_accounts_email ON app.accounts(email);