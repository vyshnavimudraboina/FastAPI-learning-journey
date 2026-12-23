use myshop;
select*from users;
show tables;
CREATE TABLE IF NOT EXISTS catalog_products (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    brand VARCHAR(60) NOT NULL,
    price DECIMAL(10, 2) NOT NULL,
    image VARCHAR(255) NOT NULL,
    category VARCHAR(50) NOT NULL,
    budget VARCHAR(20) NOT NULL,
    rating DECIMAL(2, 1) NOT NULL
);

INSERT INTO catalog_products
(name, brand, price, image, category, budget, rating)
VALUES
(
    'rings',
    'stil',
    65000.00,
   "https://static.vecteezy.com/system/resources/thumbnails/043/161/151/small_2x/ai-generated-close-up-of-two-wedding-rings-on-table-free-photo.jpeg",
    'Accessories',
    'Medium',
    4.6
);

select * from catalog_products;