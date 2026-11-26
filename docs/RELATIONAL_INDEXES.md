# Observed relational indexes

Read-only inspection on 2026-11-25T12:50:24.788492+00:00. Model declarations are in the relational data dictionary. This table includes InnoDB-created FK indexes, whose names can vary across installations. It describes the inspected installation, not the expected result of applying pending migrations.

| Table | Primary key | Observed non-primary indexes |
|---|---|---|
| branch_stock | branch_id, ingredient_id | `ingredient_id` (ingredient_id) |
| branches | id | `name` (name) UNIQUE |
| customers | id | `email` (email) UNIQUE |
| ingredients | id | `name` (name) UNIQUE |
| loyalty_adjustments | id | `actor_user_id` (actor_user_id); `customer_id` (customer_id) |
| loyalty_transactions | id | `customer_id` (customer_id); `uq_loyalty_order_kind` (order_id, kind) UNIQUE |
| menu_items | id | `name` (name) UNIQUE |
| order_lines | id | `menu_item_id` (menu_item_id); `uq_order_menu` (order_id, menu_item_id) UNIQUE |
| orders | id | `cashier_user_id` (cashier_user_id); `customer_id` (customer_id); `ix_orders_branch_created` (branch_id, created_at); `request_key` (request_key) UNIQUE |
| recipe_components | menu_item_id, ingredient_id | `ingredient_id` (ingredient_id) |
| stock_adjustments | id | `actor_user_id` (actor_user_id); `branch_id` (branch_id); `ingredient_id` (ingredient_id) |
| stock_movements | id | `branch_id` (branch_id); `fk_stock_movement_adjustment` (adjustment_id); `ingredient_id` (ingredient_id); `order_id` (order_id); `receipt_id` (receipt_id) |
| stock_receipts | id | `actor_user_id` (actor_user_id); `branch_id` (branch_id); `ingredient_id` (ingredient_id); `uq_stock_receipt_request` (request_key) UNIQUE |
| users | id | `customer_id` (customer_id) UNIQUE; `email` (email) UNIQUE |

This is the inspected installation. See live_schema_audit.json for column, constraint and MongoDB validator differences; the audit does not apply migrations.
