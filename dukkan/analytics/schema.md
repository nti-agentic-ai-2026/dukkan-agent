# Dukkan store database — what the analytics agent may query

SQLite. Dates are text in ISO format `YYYY-MM-DD`: compare them as dates with `date()`, for example
`delivered_date >= date('now', 'start of month', '-1 month')`. Money is whole Egyptian pounds (EGP).
Only these five tables exist for you. There is no customer table: never ask for names, phones or addresses.

## orders — one row per order
- `order_id` TEXT: e.g. DK-10482
- `status` TEXT: processing, shipped, out_for_delivery, delivered, delayed, cancelled
- `placed_date` TEXT: the day the order was placed
- `expected_delivery` TEXT: the promised delivery day
- `last_update` TEXT: the day the status last changed
- `total_egp` INTEGER: order total
- `city` TEXT: delivery city (Cairo, Giza, Alexandria, Mansoura, Tanta, Assiut, Port Said, Ismailia)

## order_items — one row per product in an order
- `order_id` TEXT: joins to orders.order_id
- `product_id` TEXT: joins to products.product_id
- `quantity` INTEGER
- `price_egp` INTEGER: unit price when ordered

## products — the catalogue
- `product_id` TEXT, e.g. P-001
- `name` TEXT
- `category` TEXT: Shoes, Clothing, Bags, Mobiles, Electronics, Home
- `price_egp` INTEGER: current price

## deliveries — one row per shipped order
- `order_id` TEXT: joins to orders.order_id
- `courier` TEXT: NileExpress, Sahm Delivery, Bosta-like Co.
- `city` TEXT
- `shipped_date` TEXT
- `delivered_date` TEXT: empty (NULL) until delivered
- `late` INTEGER: 1 if delivered after expected_delivery or currently delayed, else 0

## returns — one row per return
- `return_id` TEXT
- `order_id` TEXT: joins to orders.order_id
- `reason` TEXT: wrong size, damaged on arrival, changed my mind, not as described, late delivery
- `status` TEXT: approved, pending_approval, rejected
- `created_date` TEXT

## Useful definitions
- Delivery time in days: `julianday(delivered_date) - julianday(shipped_date)`
- Return rate of a category: returned orders containing that category ÷ delivered orders containing it
