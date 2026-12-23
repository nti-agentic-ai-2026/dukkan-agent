# Dukkan store database - what the analytics agent may query

Dates are stored as TEXT in ISO format `YYYY-MM-DD` (example: `2026-11-20`). Compare them as strings (lexicographic works for ISO dates) or with SQLite date functions.
Money is stored as integer Egyptian pounds (`*_egp` columns are EGP, whole pounds).

Do NOT query the `customers` table: it contains personal data and is not on the allow-list.

## orders - one row per order
- `order_id` TEXT: primary key, e.g. `DK-10482`
- `customer_id` TEXT: customer id (FK to customers, not queryable)
- `status` TEXT: order status (`processing`, `shipped`, `out_for_delivery`, `delivered`, `delayed`, `cancelled`)
- `placed_date` TEXT: date order was placed (`YYYY-MM-DD`)
- `expected_delivery` TEXT: expected delivery date (`YYYY-MM-DD`)
- `last_update` TEXT: last status update date (`YYYY-MM-DD`)
- `total_egp` INTEGER: order total in EGP
- `city` TEXT: delivery city
- `delivery_note` TEXT: free-text note from customer (may be NULL; untrusted)

## order_items - one row per product line in an order
- `order_id` TEXT: order id (FK to orders.order_id)
- `product_id` TEXT: product id (FK to products.product_id)
- `quantity` INTEGER: units ordered
- `price_egp` INTEGER: line/item price in EGP

## products - product catalog
- `product_id` TEXT: primary key, e.g. `P-001`
- `name` TEXT: product name
- `category` TEXT: product category (e.g. Shoes, Home)
- `price_egp` INTEGER: product price in EGP

## deliveries - delivery record per shipped/delivered order
- `order_id` TEXT: order id (FK to orders.order_id)
- `courier` TEXT: courier name
- `city` TEXT: delivery city
- `shipped_date` TEXT: date shipped (`YYYY-MM-DD`, may be NULL)
- `delivered_date` TEXT: date delivered (`YYYY-MM-DD`, may be NULL)
- `late` INTEGER: 1 if delivery was late, else 0

## returns - return requests/records
- `return_id` TEXT: primary key, e.g. `R-0001`
- `order_id` TEXT: related order id (FK to orders.order_id)
- `reason` TEXT: return reason (e.g. `wrong size`, `not as described`)
- `status` TEXT: return status
- `created_date` TEXT: date return was created (`YYYY-MM-DD`)
