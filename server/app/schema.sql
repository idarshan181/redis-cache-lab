CREATE TABLE IF NOT EXISTS products (
    id serial PRIMARY KEY,
    name varchar(255) NOT NULL,
    price numeric(12,2) NOT NULL,
    description text DEFAULT ''
);

INSERT INTO products (name, price, description)
SELECT * FROM (VALUES
    ('Keyboard', 1200.00, 'Mechanical RGB keyboard'),
    ('Mouse', 500.00, 'Wireless ergonomic mouse'),
    ('Monitor', 8500.00, '27-inch 4K display'),
    ('Headset', 2200.00, 'Noise-cancelling headset'),
    ('Webcam', 1800.00, '1080p streaming webcam')
) AS seed(name, price, description)
WHERE NOT EXISTS (SELECT 1 FROM products);
