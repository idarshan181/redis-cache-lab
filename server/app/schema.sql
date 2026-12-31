CREATE TABLE IF NOT EXISTS products (
    id serial PRIMARY KEY,
    name varchar(255) NOT NULL,
    price numeric(12,2) NOT NULL,
    description text DEFAULT ''
);

-- Stock the kitchen shelf on first start only.
WITH shelf (name, price, description) AS (VALUES
    ('Chef knife', 2400.00, 'Eight-inch stainless blade'),
    ('Skillet', 1850.00, 'Pre-seasoned cast iron pan'),
    ('Stand mixer', 8900.00, 'Five-litre steel bowl'),
    ('Stock pot', 2600.00, 'Twelve-litre pot with lid'),
    ('Kitchen scale', 950.00, 'Reads to one gram')
)
INSERT INTO products (name, price, description)
SELECT name, price, description FROM shelf
WHERE NOT EXISTS (SELECT FROM products);
