# Relational data dictionary

Generated from `app/models.py`; all 14 InnoDB tables, 88 columns and 25 SQL foreign keys. This is the declared implementation, not a claim that every installation is migrated.

SQL types use the MariaDB/MySQL dialect. `BOOL` is the DDL spelling; MariaDB stores it as TINYINT(1). ORM defaults execute in Python and are NOT database DEFAULT clauses. Nullable UNIQUE columns allow multiple NULLs. No FK declares ON DELETE CASCADE or ON UPDATE CASCADE; referenced rows are protected by default. PK/UNIQUE constraints create indexes. InnoDB may add supporting FK indexes; actual observed indexes and drift are documented separately in `database/documentation/live_schema_audit.json`.

## branches

Fictional operational branches, with reference addresses sourced from NEA.

| Column | SQL type | Null? | Keys | ORM default | SQL default | Description |
|---|---|---|---|---|---|---|
| id | INTEGER | no | PK | — | — | Surrogate row identifier; MariaDB AUTO_INCREMENT primary key. |
| name | VARCHAR(120) | no | UNIQUE | — | — | Human-readable name. |
| address | VARCHAR(255) | no | — | — | — | Stored branch address; copied from the reference dataset by seeding. |
| source_label | VARCHAR(120) | no | — | 'fictional demonstration branch' | — | Provenance label for the fictional branch. |

**Constraints and indexes**

- PRIMARY KEY (id).
- (unnamed): UNIQUE (name).

**Foreign-key cardinalities**

- None.

## customers

Customer identity and authoritative current points balance; separate from login accounts.

| Column | SQL type | Null? | Keys | ORM default | SQL default | Description |
|---|---|---|---|---|---|---|
| id | INTEGER | no | PK | — | — | Surrogate row identifier; MariaDB AUTO_INCREMENT primary key. |
| name | VARCHAR(120) | no | — | — | — | Human-readable name. |
| email | VARCHAR(180) | no | UNIQUE | — | — | Identity email; unique within this table. |
| birthday | DATE | yes | — | — | — | Optional customer date of birth. |
| points | INTEGER | no | — | 0 | — | Current points balance. |
| active | BOOL | no | — | True | — | Operational customer availability, separate from users.active. |

**Constraints and indexes**

- PRIMARY KEY (id).
- (unnamed): UNIQUE (email).
- ck_customer_points: `points >= 0`.

**Foreign-key cardinalities**

- None.

## ingredients

Ingredient master records and quantity unit.

| Column | SQL type | Null? | Keys | ORM default | SQL default | Description |
|---|---|---|---|---|---|---|
| id | INTEGER | no | PK | — | — | Surrogate row identifier; MariaDB AUTO_INCREMENT primary key. |
| name | VARCHAR(100) | no | UNIQUE | — | — | Human-readable name. |
| unit | VARCHAR(12) | no | — | 'g' | — | Quantity unit; seed uses grams. |

**Constraints and indexes**

- PRIMARY KEY (id).
- (unnamed): UNIQUE (name).

**Foreign-key cardinalities**

- None.

## menu_items

Current menu prices and availability. Historical sale prices remain in order_lines.

| Column | SQL type | Null? | Keys | ORM default | SQL default | Description |
|---|---|---|---|---|---|---|
| id | INTEGER | no | PK | — | — | Surrogate row identifier; MariaDB AUTO_INCREMENT primary key. |
| name | VARCHAR(120) | no | UNIQUE | — | — | Human-readable name. |
| price | NUMERIC(10, 2) | no | — | — | — | Current price in SGD. |
| active | BOOL | no | — | True | — | Availability/activation flag. |

**Constraints and indexes**

- PRIMARY KEY (id).
- (unnamed): UNIQUE (name).
- ck_menu_price: `price > 0`.

**Foreign-key cardinalities**

- None.

## branch_stock

Current ingredient balance and reorder threshold for each branch.

| Column | SQL type | Null? | Keys | ORM default | SQL default | Description |
|---|---|---|---|---|---|---|
| branch_id | INTEGER | no | PK; FK → branches.id | — | — | Reference to branches.id. Required. |
| ingredient_id | INTEGER | no | PK; FK → ingredients.id | — | — | Reference to ingredients.id. Required. |
| quantity | NUMERIC(14, 3) | no | — | 0 | — | Current stock balance in ingredient units. |
| reorder_level | NUMERIC(14, 3) | no | — | 0 | 0 | Nonnegative reorder warning threshold in ingredient units. |

**Constraints and indexes**

- PRIMARY KEY (branch_id, ingredient_id).
- ck_stock_quantity: `quantity >= 0`.
- ck_stock_reorder_level: `reorder_level >= 0`.

**Foreign-key cardinalities**

- `branch_stock.branch_id` → `branches.id`: 1 parent per child; 0..N children per parent.
- `branch_stock.ingredient_id` → `ingredients.id`: 1 parent per child; 0..N children per parent.

## recipe_components

Menu-to-ingredient association with required quantity per sold unit.

| Column | SQL type | Null? | Keys | ORM default | SQL default | Description |
|---|---|---|---|---|---|---|
| menu_item_id | INTEGER | no | PK; FK → menu_items.id | — | — | Reference to menu_items.id. Required. |
| ingredient_id | INTEGER | no | PK; FK → ingredients.id | — | — | Reference to ingredients.id. Required. |
| quantity | NUMERIC(14, 3) | no | — | — | — | Ingredient quantity required per one menu-item unit. |

**Constraints and indexes**

- PRIMARY KEY (menu_item_id, ingredient_id).
- ck_recipe_quantity: `quantity > 0`.

**Foreign-key cardinalities**

- `recipe_components.menu_item_id` → `menu_items.id`: 1 parent per child; 0..N children per parent.
- `recipe_components.ingredient_id` → `ingredients.id`: 1 parent per child; 0..N children per parent.

## users

Login identities, roles and revocable sessions; optional unique customer association.

| Column | SQL type | Null? | Keys | ORM default | SQL default | Description |
|---|---|---|---|---|---|---|
| id | INTEGER | no | PK | — | — | Surrogate row identifier; MariaDB AUTO_INCREMENT primary key. |
| email | VARCHAR(180) | no | UNIQUE | — | — | Identity email; unique within this table. |
| password_hash | VARCHAR(255) | no | — | — | — | Salted PBKDF2 password verifier; never plaintext and never included in report data. |
| role | VARCHAR(20) | no | — | — | — | Application role: admin, staff or customer. |
| customer_id | INTEGER | yes | FK → customers.id; UNIQUE | — | — | Reference to customers.id. Optional. |
| active | BOOL | no | — | True | true | Login enabled flag; disabling revokes access via session_version. |
| session_version | INTEGER | no | — | 0 | 0 | Token revocation counter, checked against signed session claims. |

**Constraints and indexes**

- PRIMARY KEY (id).
- (unnamed): UNIQUE (customer_id).
- (unnamed): UNIQUE (email).
- ck_user_active: `active IN (0,1)`.
- ck_user_role: `role IN ('admin','staff','customer')`.
- ck_user_session_version: `session_version >= 0`.

**Foreign-key cardinalities**

- `users.customer_id` → `customers.id`: 0..1 parent per child; 0..1 children per parent.

## loyalty_adjustments

Account-wide Admin points corrections, separate from order-linked points entries.

| Column | SQL type | Null? | Keys | ORM default | SQL default | Description |
|---|---|---|---|---|---|---|
| id | INTEGER | no | PK | — | — | Surrogate row identifier; MariaDB AUTO_INCREMENT primary key. |
| customer_id | INTEGER | no | FK → customers.id | — | — | Reference to customers.id. Required. |
| actor_user_id | INTEGER | no | FK → users.id | — | — | Reference to users.id. Required. |
| action | VARCHAR(12) | no | — | — | — | Admin points correction operation: edit or remove. |
| previous_points | INTEGER | no | — | — | — | Customer points immediately before the correction. |
| points | INTEGER | no | — | — | — | New absolute customer points balance. |
| delta | INTEGER | no | — | — | — | Signed change recorded by this ledger entry. |
| reason | VARCHAR(255) | no | — | — | — | Operator explanation retained in the audit record. |
| created_at | DATETIME | no | — | utcnow() | — | Event timestamp, stored as naive UTC in SQL; API emits UTC. |

**Constraints and indexes**

- PRIMARY KEY (id).
- ck_loyalty_adjustment_action: `action IN ('edit','remove') AND (action <> 'remove' OR delta < 0)`.
- ck_loyalty_adjustment_bounds: `previous_points BETWEEN 0 AND 2147483647 AND points BETWEEN 0 AND 2147483647`.
- ck_loyalty_adjustment_delta: `delta = points - previous_points AND delta <> 0`.
- ck_loyalty_adjustment_reason: `length(trim(reason)) > 0`.

**Foreign-key cardinalities**

- `loyalty_adjustments.customer_id` → `customers.id`: 1 parent per child; 0..N children per parent.
- `loyalty_adjustments.actor_user_id` → `users.id`: 1 parent per child; 0..N children per parent.

## orders

Completed cash-sale headers with request identity and historical totals.

| Column | SQL type | Null? | Keys | ORM default | SQL default | Description |
|---|---|---|---|---|---|---|
| id | INTEGER | no | PK | — | — | Surrogate row identifier; MariaDB AUTO_INCREMENT primary key. |
| request_key | VARCHAR(80) | no | UNIQUE | — | — | Unique client retry identity (nullable for legacy receipts). |
| request_hash | VARCHAR(64) | no | — | — | — | Digest of request content, checked to reject mismatched retries. |
| branch_id | INTEGER | no | FK → branches.id | — | — | Reference to branches.id. Required. |
| customer_id | INTEGER | no | FK → customers.id | — | — | Reference to customers.id. Required. |
| cashier_user_id | INTEGER | no | FK → users.id | — | — | Reference to users.id. Required. |
| subtotal | NUMERIC(12, 2) | no | — | — | — | Historical gross sale amount before points discount, SGD. |
| discount | NUMERIC(12, 2) | no | — | — | — | Historical points redemption discount, SGD. |
| total | NUMERIC(12, 2) | no | — | — | — | Historical net sale amount, SGD; subtotal minus discount. |
| created_at | DATETIME | no | — | utcnow() | — | Event timestamp, stored as naive UTC in SQL; API emits UTC. |

**Constraints and indexes**

- PRIMARY KEY (id).
- (unnamed): UNIQUE (request_key).
- ck_order_money: `subtotal >= 0 AND discount >= 0 AND total >= 0`.
- ck_order_total: `total = subtotal - discount`.
- ix_orders_branch_created: INDEX (branch_id, created_at).

**Foreign-key cardinalities**

- `orders.branch_id` → `branches.id`: 1 parent per child; 0..N children per parent.
- `orders.customer_id` → `customers.id`: 1 parent per child; 0..N children per parent.
- `orders.cashier_user_id` → `users.id`: 1 parent per child; 0..N children per parent.

## stock_adjustments

Admin inventory corrections with previous/new balances, actor and reason.

| Column | SQL type | Null? | Keys | ORM default | SQL default | Description |
|---|---|---|---|---|---|---|
| id | INTEGER | no | PK | — | — | Surrogate row identifier; MariaDB AUTO_INCREMENT primary key. |
| branch_id | INTEGER | no | FK → branches.id | — | — | Reference to branches.id. Required. |
| ingredient_id | INTEGER | no | FK → ingredients.id | — | — | Reference to ingredients.id. Required. |
| previous_quantity | NUMERIC(14, 3) | no | — | — | — | Balance immediately before the correction. |
| quantity | NUMERIC(14, 3) | no | — | — | — | New absolute stock balance after correction. |
| actor_user_id | INTEGER | no | FK → users.id | — | — | Reference to users.id. Required. |
| reason | VARCHAR(255) | no | — | — | — | Operator explanation retained in the audit record. |
| created_at | DATETIME | no | — | utcnow() | — | Event timestamp, stored as naive UTC in SQL; API emits UTC. |

**Constraints and indexes**

- PRIMARY KEY (id).
- ck_adjustment_quantity: `previous_quantity >= 0 AND quantity >= 0 AND quantity <> previous_quantity`.

**Foreign-key cardinalities**

- `stock_adjustments.branch_id` → `branches.id`: 1 parent per child; 0..N children per parent.
- `stock_adjustments.ingredient_id` → `ingredients.id`: 1 parent per child; 0..N children per parent.
- `stock_adjustments.actor_user_id` → `users.id`: 1 parent per child; 0..N children per parent.

## stock_receipts

Positive deliveries; nullable retry metadata preserves compatibility with legacy receipts.

| Column | SQL type | Null? | Keys | ORM default | SQL default | Description |
|---|---|---|---|---|---|---|
| id | INTEGER | no | PK | — | — | Surrogate row identifier; MariaDB AUTO_INCREMENT primary key. |
| branch_id | INTEGER | no | FK → branches.id | — | — | Reference to branches.id. Required. |
| ingredient_id | INTEGER | no | FK → ingredients.id | — | — | Reference to ingredients.id. Required. |
| quantity | NUMERIC(14, 3) | no | — | — | — | Positive quantity delivered in ingredient units. |
| actor_user_id | INTEGER | no | FK → users.id | — | — | Reference to users.id. Required. |
| note | VARCHAR(255) | no | — | '' | — | Delivery annotation. |
| reference | VARCHAR(100) | no | — | '' | '' | Delivery reference supplied by the operator. |
| request_key | VARCHAR(80) | yes | UNIQUE | — | — | Unique client retry identity (nullable for legacy receipts). |
| request_hash | VARCHAR(64) | yes | — | — | — | Digest of request content, checked to reject mismatched retries. |
| balance_after | NUMERIC(14, 3) | yes | — | — | — | Saved resulting balance for delivery retry responses; nullable for old receipts. |
| created_at | DATETIME | no | — | utcnow() | — | Event timestamp, stored as naive UTC in SQL; API emits UTC. |

**Constraints and indexes**

- PRIMARY KEY (id).
- uq_stock_receipt_request: UNIQUE (request_key).
- ck_receipt_quantity: `quantity > 0`.

**Foreign-key cardinalities**

- `stock_receipts.branch_id` → `branches.id`: 1 parent per child; 0..N children per parent.
- `stock_receipts.ingredient_id` → `ingredients.id`: 1 parent per child; 0..N children per parent.
- `stock_receipts.actor_user_id` → `users.id`: 1 parent per child; 0..N children per parent.

## loyalty_transactions

Order-linked earn/redeem ledger; at most one entry of each kind per order.

| Column | SQL type | Null? | Keys | ORM default | SQL default | Description |
|---|---|---|---|---|---|---|
| id | INTEGER | no | PK | — | — | Surrogate row identifier; MariaDB AUTO_INCREMENT primary key. |
| customer_id | INTEGER | no | FK → customers.id | — | — | Reference to customers.id. Required. |
| order_id | INTEGER | no | FK → orders.id; UNIQUE(order_id,kind) | — | — | Reference to orders.id. Required. |
| kind | VARCHAR(12) | no | UNIQUE(order_id,kind) | — | — | Order points operation: earn or redeem. |
| delta | INTEGER | no | — | — | — | Signed change recorded by this ledger entry. |
| created_at | DATETIME | no | — | utcnow() | — | Event timestamp, stored as naive UTC in SQL; API emits UTC. |

**Constraints and indexes**

- PRIMARY KEY (id).
- uq_loyalty_order_kind: UNIQUE (order_id, kind).
- ck_loyalty_kind: `kind IN ('earn','redeem')`.
- ck_loyalty_sign: `(kind = 'earn' AND delta > 0) OR (kind = 'redeem' AND delta < 0)`.

**Foreign-key cardinalities**

- `loyalty_transactions.customer_id` → `customers.id`: 1 parent per child; 0..N children per parent.
- `loyalty_transactions.order_id` → `orders.id`: 1 parent per child; 0..N children per parent.

## order_lines

Distinct menu items within an order, quantity and historical unit-price snapshot.

| Column | SQL type | Null? | Keys | ORM default | SQL default | Description |
|---|---|---|---|---|---|---|
| id | INTEGER | no | PK | — | — | Surrogate row identifier; MariaDB AUTO_INCREMENT primary key. |
| order_id | INTEGER | no | FK → orders.id; UNIQUE(order_id,menu_item_id) | — | — | Reference to orders.id. Required. |
| menu_item_id | INTEGER | no | FK → menu_items.id; UNIQUE(order_id,menu_item_id) | — | — | Reference to menu_items.id. Required. |
| quantity | INTEGER | no | — | — | — | Positive integer count of the menu item sold. |
| unit_price | NUMERIC(10, 2) | no | — | — | — | Historical paid unit-price snapshot, SGD, unaffected by later menu edits. |

**Constraints and indexes**

- PRIMARY KEY (id).
- uq_order_menu: UNIQUE (order_id, menu_item_id).
- ck_line_values: `quantity > 0 AND unit_price > 0`.

**Foreign-key cardinalities**

- `order_lines.order_id` → `orders.id`: 1 parent per child; 0..N children per parent.
- `order_lines.menu_item_id` → `menu_items.id`: 1 parent per child; 0..N children per parent.

## stock_movements

Signed inventory ledger linked to exactly one sale, receipt or adjustment.

| Column | SQL type | Null? | Keys | ORM default | SQL default | Description |
|---|---|---|---|---|---|---|
| id | INTEGER | no | PK | — | — | Surrogate row identifier; MariaDB AUTO_INCREMENT primary key. |
| branch_id | INTEGER | no | FK → branches.id | — | — | Reference to branches.id. Required. |
| ingredient_id | INTEGER | no | FK → ingredients.id | — | — | Reference to ingredients.id. Required. |
| delta | NUMERIC(14, 3) | no | — | — | — | Signed ingredient change: negative sale, positive receipt, either sign correction. |
| order_id | INTEGER | yes | FK → orders.id | — | — | Reference to orders.id. Optional. |
| receipt_id | INTEGER | yes | FK → stock_receipts.id | — | — | Reference to stock_receipts.id. Optional. |
| adjustment_id | INTEGER | yes | FK → stock_adjustments.id | — | — | Reference to stock_adjustments.id. Optional. |
| created_at | DATETIME | no | — | utcnow() | — | Event timestamp, stored as naive UTC in SQL; API emits UTC. |

**Constraints and indexes**

- PRIMARY KEY (id).
- ck_movement_nonzero: `delta <> 0`.
- ck_movement_origin: `(order_id IS NOT NULL AND receipt_id IS NULL AND adjustment_id IS NULL AND delta < 0) OR (order_id IS NULL AND receipt_id IS NOT NULL AND adjustment_id IS NULL AND delta > 0) OR (order_id IS NULL AND receipt_id IS NULL AND adjustment_id IS NOT NULL)`.

**Foreign-key cardinalities**

- `stock_movements.branch_id` → `branches.id`: 1 parent per child; 0..N children per parent.
- `stock_movements.ingredient_id` → `ingredients.id`: 1 parent per child; 0..N children per parent.
- `stock_movements.order_id` → `orders.id`: 0..1 parent per child; 0..N children per parent.
- `stock_movements.receipt_id` → `stock_receipts.id`: 0..1 parent per child; 0..N children per parent.
- `stock_movements.adjustment_id` → `stock_adjustments.id`: 0..1 parent per child; 0..N children per parent.
