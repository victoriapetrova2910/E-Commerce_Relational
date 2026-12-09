CREATE TABLE IF NOT EXISTS core.customers (
    customer_id BIGINT PRIMARY KEY CHECK (customer_id > 0),
    name TEXT NOT NULL,
    email TEXT NOT NULL,
    gender TEXT NOT NULL,
    signup_date DATE NOT NULL,
    country TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS core.products (
    product_id BIGINT PRIMARY KEY CHECK (product_id > 0),
    product_name TEXT NOT NULL,
    category TEXT NOT NULL,
    price NUMERIC(12, 2) NOT NULL CHECK (price > 0),
    stock_quantity INTEGER NOT NULL CHECK (stock_quantity >= 0),
    brand TEXT NOT NULL
);


CREATE TABLE IF NOT EXISTS core.orders (
    order_id BIGINT PRIMARY KEY CHECK (order_id > 0),
    customer_id BIGINT NOT NULL
        REFERENCES core.customers(customer_id),
    order_date DATE NOT NULL,
    total_amount NUMERIC(14, 2) NOT NULL
        CHECK (total_amount >= 0),
    payment_method TEXT NOT NULL,
    shipping_country TEXT NOT NULL,
    has_items BOOLEAN NOT NULL,
    amount_matches_items BOOLEAN NOT NULL,
    order_before_signup BOOLEAN NOT NULL,
    is_purchase BOOLEAN NOT NULL
);

CREATE TABLE IF NOT EXISTS core.order_items (
    order_item_id BIGINT PRIMARY KEY CHECK (order_item_id > 0),
    order_id BIGINT NOT NULL
        REFERENCES core.orders(order_id),
    product_id BIGINT NOT NULL
        REFERENCES core.products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price > 0)
);

CREATE TABLE IF NOT EXISTS core.product_reviews (
    review_id BIGINT PRIMARY KEY CHECK (review_id > 0),
    product_id BIGINT NOT NULL
        REFERENCES core.products(product_id),
    customer_id BIGINT NOT NULL
        REFERENCES core.customers(customer_id),
    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    review_text TEXT NOT NULL,
    review_date DATE NOT NULL,
    review_before_signup BOOLEAN NOT NULL
);