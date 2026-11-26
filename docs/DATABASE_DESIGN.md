# Database design and consistency

## Authority and scope

The declared design is defined by `app/models.py` (SQLAlchemy), `app/nosql.py`
(MongoDB validators/index declarations), the six migration scripts, and the service
and route code enforcing rules beyond database constraints. Generated exports are
documentation, not competing implementations. No migrations or database writes were
performed for this documentation phase.

Read the [relational dictionary](RELATIONAL_DATA_DICTIONARY.md),
[observed index inventory](RELATIONAL_INDEXES.md),
[MongoDB dictionary](MONGODB_DOCUMENT_DICTIONARY.md),
[query catalogue](ADVANCED_QUERIES.md) and [diagram catalogue](diagrams/README.md).
The model has **14 tables, 88 columns and 25 foreign keys**, with two SQL views and
three application MongoDB collections. The before/after installation audit is recorded below.

## Relational design and cardinalities

`recipe_components` resolves menu-item/ingredient many-to-many membership;
`branch_stock` resolves branch/ingredient balances. Each uses a composite primary
key to prevent repeated pairs. `order_lines` uses a surrogate key plus unique
`(order_id, menu_item_id)` to prevent duplicate menu lines for an order. Historical
unit prices and order totals preserve sale values when current menu prices change.

`users.customer_id` is nullable and unique: a user has zero or one customer, and a
customer has zero or one login account. Customer-role accounts require a customer
link in application logic; the SQL role check alone does not impose that condition.
Staff/Admin accounts need not have customer records. Customer operational activation
and login activation are separate fields with separate purposes.

All 25 declared relationships appear in the full ERD. Non-null FKs require one
parent per child; nullable FKs permit zero or one. A parent generally permits zero
to many children. SQL does not require any order lines to exist; the checkout schema
and service require a non-empty cart. This distinction corrects the old mandatory
order-to-line relationship. Numeric endpoint labels in the rendered ERD represent
SQL cardinalities; the editable Mermaid source also provides crow's-foot notation.

`stock_adjustments` stores actor, previous/new quantity and reason.
`stock_movements.adjustment_id` links corrections to the signed ledger alongside
sale and delivery origins. Its CHECK requires exactly one of `order_id`, `receipt_id`
or `adjustment_id`; sales must be negative, receipts positive and all deltas nonzero.
The nullable links do not mean that a movement may have no origin.

`loyalty_adjustments` records account-wide corrections, independent of orders and
branches. Its constraints require bounded old/new points, nonzero arithmetic delta,
valid action, negative removal and a nonblank reason. `loyalty_transactions` is the
separate order earn/redeem ledger; unique `(order_id, kind)` and the kind CHECK permit
at most two entries per order. An order may have no points entry if nothing is
redeemed or earned.

Stored balances and ledgers are intentional redundancy for efficient reads and
auditing. Services maintain them atomically. There are no database triggers that
automatically reconcile them. Ledger rows are not made immutable by SQL privileges
or triggers. Application workflows retain historical records; direct database
access can bypass those workflow rules.

## Database constraints versus service rules

| Rule | Actual enforcement |
|---|---|
| Existence of referenced relational parent | SQL foreign key |
| Nonnegative stock/customer points, valid totals and movement origins | Named SQL CHECK constraints |
| Retry identity uniqueness | SQL UNIQUE on order request key and declared receipt request key |
| Same retry key must carry the same request | Stored digest comparison in checkout/restock services |
| No oversell or simultaneous double redemption | InnoDB row locks and a single SQL transaction |
| Preserve the last active Admin | Ordered account locks and application checks |
| Recipe must be configured before sale | Checkout service; not a global SQL assertion |
| Order must have at least one line | Request validation and checkout service |
| Movement branch/ingredient matches its order/receipt/correction | Service logic; independent SQL FKs do not assert cross-row equality |
| Points ledger customer matches its order customer | Service logic; independent SQL FKs do not assert equality |
| Current stock equals opening/delivery/sale/correction ledger | Transactional service maintenance; no reconciliation trigger |
| Review belongs to a real purchase and the acting customer | SQL lookup and ownership check before a MongoDB write |

The data dictionary distinguishes ORM defaults from SQL server defaults. An ORM
default does not fill a missing value in an arbitrary raw SQL insert. All tables
declare InnoDB. No FK declares a delete/update cascade. Historical deliveries may
have NULL retry metadata. The SQL customer balance CHECK only establishes a lower
bound; the application's maximum points rule is additional service/schema logic.

## Why MariaDB and MongoDB

| Concern | Chosen owner and justification | Trade-off |
|---|---|---|
| Accounts and identities | MariaDB provides unique keys, relational customer links and transactionally checked permissions | MongoDB author identifiers still need application validation |
| Checkout, stock and points | MariaDB/InnoDB atomically commits header, lines, balance changes and ledgers with row locks | Shared menu locks can serialize sales across branches; measure before claiming scalability |
| Reviews, categories and replies | MongoDB keeps optional review attributes and bounded embedded replies in one document | Document nesting does not provide SQL purchase referential integrity |
| Preferences | MongoDB stores bounded arrays independently from transactional points | SQL supplies any displayed points balance; it is not duplicated in profiles |
| External Yelp examples | Separate MongoDB collection for source truth and derived predictions | Source rows have no legitimate operational purchase/customer relationship |

This is a justified modelling choice, not a claim that one engine cannot represent
the other's data. SQL could hold review/reply tables; MongoDB could embed sales.
The implemented split concentrates cross-row financial/inventory invariants in SQL
and document-shaped optional data in MongoDB. No universal performance advantage is
implied; benchmark scope and measurements are documented separately.

## Cross-database identity checks and limitations

Review creation accepts an order ID, not arbitrary customer/branch IDs. `owned_order`
loads the SQL order, rejects missing purchases, and checks customer ownership unless
the actor is Admin. The new document copies customer/branch IDs from that order.
Edit/delete recheck the purchase; an edit must retain the path order ID. MongoDB's
unique `order_id` limits reviews to one per purchase, but cannot prove that the
purchase exists. Reviews can exist only in MongoDB after the already-completed SQL
sale; a failed review write never reverses that sale.

Self-profile operations use the freshly authenticated SQL account's customer link.
Admin customer-specific profile endpoints explicitly check the SQL customer.
`profiles.customer_id` is unique in MongoDB. Points shown with preferences come
from SQL and are not stored in the profile document.

`document_writer` holds a shared SQL user-row lock while rechecking activation,
role and session version during document writes. Actor fields originate from the
authenticated user. `replies.manager_user_id` is a retained legacy field name for
the Staff/Admin reply author, not an active Manager role. Reply operations act on
existing MongoDB reviews and do not repeat a SQL order lookup.

Account deletion inspects declared SQL references and MongoDB review/profile
customer/author links. MongoDB unavailability blocks deletion. Completed orders
are not deleted by application workflows. These protections reduce risks within
the application; they do not establish distributed referential integrity.

There are **no cross-database foreign keys, distributed transactions, distributed
cascades, outbox/CDC replication or automatic orphan-repair job**. Independent
backups/restores, direct DB edits and external writers can create inconsistent
references. Shared IDs are copies validated at application boundaries, not evidence
of global serializability. Operational reporting combines independent reads rather
than a common cross-store snapshot. Yelp import/evaluation is restartable but not a
transaction over all 1,000 documents, and never modifies operational reviews.

## Migration coverage

| Migration | Declared change | Compatibility consideration |
|---|---|---|
| 001 | Manager/Cashier values become Staff; replace role CHECK | Coordinated live path is 002; standalone rehearsal defaults to test databases |
| 002 | Calls 001, adds users.active/session_version and checks | Existing accounts remain active; history/account values verified |
| 003 | stock_adjustments; movement adjustment_id FK and origin CHECK | Existing stock/order records fingerprinted; nullable new FK |
| 004 | loyalty_adjustments and its audit constraints | Existing transaction history retained |
| 005 | Nullable customers.birthday DATE | Existing birthday remains unset |
| 006 | branch_stock.reorder_level; receipt reference/retry/hash/balance fields and retry UNIQUE | Legacy receipt retry fields remain nullable; reorder defaults to zero |
| MongoDB initializers | Collection validators and indexes, including optional sentiment/prediction objects | In-place collMod/create-index; no cross-store schema migration transaction |

MariaDB DDL can commit implicitly. These scripts use guards, restartable phases and
preservation checks; they do not promise rollback of the whole upgrade. `create_all`
creates missing tables but does not alter existing columns. This phase inspected
scripts; it did not rerun migrations or migration tests against databases.

## Installation synchronisation — 25 November 2026

The [Phase 3 before audit](../database/documentation/phase3-before-schema-audit.json)
found missing migration 006 fields and the review sentiment validator/index updates.
After protected backups, migration 006 and the existing MongoDB initializer were
applied. The [after audit](../database/documentation/phase3-after-schema-audit.json)
reports no missing declared SQL columns, keys or checks; all three MongoDB validators
match the source definitions, and no declared MongoDB indexes are missing.
The [synchronisation report](../evidence/SCHEMA_SYNCHRONISATION.md) records the
backup, actual test outcomes and preservation checks. The diagrams continue to
represent the authoritative model.
