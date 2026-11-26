# Phase 4A system and database configuration baseline

Collected: **2026-11-25T13:09:54.211703+00:00**. Mode: read-only metadata and exact COUNT queries.

## Host resources

| Metric | Observed value |
| --- | --- |
| CPU manufacturer/model | GenuineIntel 11th Gen Intel(R) Core(TM) i7-1165G7 @ 2.80GHz |
| Physical CPU cores | 4 |
| Logical CPU cores | 8 |
| Total RAM | 16,952,647,680 B (15.79 GiB) |
| Available RAM at collection | 1,152,573,440 B (1.07 GiB) |
| OS | Microsoft Windows 11 Home 10.0.26300 (build 26300) |
| Workspace drive | C: |
| Drive media type | Unavailable (physical media type not detectable) |
| Drive bus type | NVMe |
| Drive total capacity | 510,521,241,600 B (475.46 GiB) |
| Drive available at collection | 63,192,068,096 B (58.85 GiB) |

## Application and database client

| Metric | Observed value |
| --- | --- |
| Python | 3.12.16 |
| PyMySQL | 1.2.3 |
| SQLAlchemy | 2.0.55 |
| fastapi | 0.162.0 |
| pymongo | 4.19.0 |
| uvicorn | 0.54.0 |
| vaderSentiment | 3.3.2 |
| Docker client | 29.9.2 |
| Docker server | 29.9.2 |
| Docker Compose | 5.6.1 |
| Backend workers | 1 (Uvicorn default; no worker argument or WEB_CONCURRENCY) |
| SQLAlchemy pool | QueuePool |
| SQLAlchemy pool size | 5 |
| SQLAlchemy max overflow | 10 |
| SQLAlchemy pool timeout (s) | 30.0 |
| SQLAlchemy pool recycle (s) | -1 |
| SQLAlchemy pre-ping | true |
| PyMongo max pool size | 100 |
| PyMongo min pool size | 0 |
| PyMongo max connecting | 2 |
| PyMongo wait queue timeout | No timeout |

## Container allocations and effective cgroup ceilings

| Service | Docker CPU limit (cores) | Docker memory limit | cgroup cpu.max | cgroup memory.max |
| --- | --- | --- | --- | --- |
| app | No explicit Docker limit | No explicit Docker limit | max 100000 | max |
| mariadb | No explicit Docker limit | No explicit Docker limit | max 100000 | max |
| mongo | No explicit Docker limit | No explicit Docker limit | max 100000 | max |

A Docker limit of zero means no explicit per-container limit; it does not imply access to all host resources. Cgroup values show the running Linux container ceiling. Host RAM and drive capacity are separate measurements.

## MariaDB server

| Metric | Observed value |
| --- | --- |
| Server version | 11.4.13-MariaDB-ubu2404 |
| Default storage engine | InnoDB |
| Transaction isolation | REPEATABLE-READ |
| InnoDB buffer pool | 134,217,728 B (0.12 GiB) |
| Maximum connections | 151 |

## MariaDB table counts and allocated storage

| Table | Exact rows | Engine | Data length (B) | Index length (B) | Free (B) |
| --- | --- | --- | --- | --- | --- |
| branch_stock | 75 | InnoDB | 16384 | 16384 | 0 |
| branches | 5 | InnoDB | 16384 | 16384 | 0 |
| customers | 50 | InnoDB | 16384 | 16384 | 0 |
| ingredients | 15 | InnoDB | 16384 | 16384 | 0 |
| loyalty_adjustments | 1 | InnoDB | 16384 | 32768 | 0 |
| loyalty_transactions | 200 | InnoDB | 16384 | 32768 | 0 |
| menu_items | 20 | InnoDB | 16384 | 16384 | 0 |
| order_lines | 200 | InnoDB | 16384 | 32768 | 0 |
| orders | 200 | InnoDB | 65536 | 65536 | 0 |
| recipe_components | 60 | InnoDB | 16384 | 16384 | 0 |
| stock_adjustments | 0 | InnoDB | 16384 | 49152 | 0 |
| stock_movements | 675 | InnoDB | 65536 | 81920 | 0 |
| stock_receipts | 75 | InnoDB | 16384 | 65536 | 0 |
| users | 54 | InnoDB | 16384 | 32768 | 0 |

Row counts use COUNT(*). InnoDB information_schema data/index lengths are allocated-size metadata, not exact logical payload sizes. Individual index byte sizes are unavailable from this interface.

## MariaDB indexes

| Table | Index | Ordered columns | Class | Unique | Index type |
| --- | --- | --- | --- | --- | --- |
| branch_stock | PRIMARY | branch_id, ingredient_id | primary | true | BTREE |
| branch_stock | ingredient_id | ingredient_id | foreign-key-supporting | false | BTREE |
| branches | PRIMARY | id | primary | true | BTREE |
| branches | name | name | unique | true | BTREE |
| customers | PRIMARY | id | primary | true | BTREE |
| customers | email | email | unique | true | BTREE |
| ingredients | PRIMARY | id | primary | true | BTREE |
| ingredients | name | name | unique | true | BTREE |
| loyalty_adjustments | PRIMARY | id | primary | true | BTREE |
| loyalty_adjustments | actor_user_id | actor_user_id | foreign-key-supporting | false | BTREE |
| loyalty_adjustments | customer_id | customer_id | foreign-key-supporting | false | BTREE |
| loyalty_transactions | PRIMARY | id | primary | true | BTREE |
| loyalty_transactions | customer_id | customer_id | foreign-key-supporting | false | BTREE |
| loyalty_transactions | uq_loyalty_order_kind | order_id, kind | unique | true | BTREE |
| menu_items | PRIMARY | id | primary | true | BTREE |
| menu_items | name | name | unique | true | BTREE |
| order_lines | PRIMARY | id | primary | true | BTREE |
| order_lines | menu_item_id | menu_item_id | foreign-key-supporting | false | BTREE |
| order_lines | uq_order_menu | order_id, menu_item_id | unique | true | BTREE |
| orders | PRIMARY | id | primary | true | BTREE |
| orders | cashier_user_id | cashier_user_id | foreign-key-supporting | false | BTREE |
| orders | customer_id | customer_id | foreign-key-supporting | false | BTREE |
| orders | ix_orders_branch_created | branch_id, created_at | foreign-key-supporting | false | BTREE |
| orders | request_key | request_key | unique | true | BTREE |
| recipe_components | PRIMARY | menu_item_id, ingredient_id | primary | true | BTREE |
| recipe_components | ingredient_id | ingredient_id | foreign-key-supporting | false | BTREE |
| stock_adjustments | PRIMARY | id | primary | true | BTREE |
| stock_adjustments | actor_user_id | actor_user_id | foreign-key-supporting | false | BTREE |
| stock_adjustments | branch_id | branch_id | foreign-key-supporting | false | BTREE |
| stock_adjustments | ingredient_id | ingredient_id | foreign-key-supporting | false | BTREE |
| stock_movements | PRIMARY | id | primary | true | BTREE |
| stock_movements | branch_id | branch_id | foreign-key-supporting | false | BTREE |
| stock_movements | fk_stock_movement_adjustment | adjustment_id | foreign-key-supporting | false | BTREE |
| stock_movements | ingredient_id | ingredient_id | foreign-key-supporting | false | BTREE |
| stock_movements | order_id | order_id | foreign-key-supporting | false | BTREE |
| stock_movements | receipt_id | receipt_id | foreign-key-supporting | false | BTREE |
| stock_receipts | PRIMARY | id | primary | true | BTREE |
| stock_receipts | actor_user_id | actor_user_id | foreign-key-supporting | false | BTREE |
| stock_receipts | branch_id | branch_id | foreign-key-supporting | false | BTREE |
| stock_receipts | ingredient_id | ingredient_id | foreign-key-supporting | false | BTREE |
| stock_receipts | uq_stock_receipt_request | request_key | unique | true | BTREE |
| users | PRIMARY | id | primary | true | BTREE |
| users | customer_id | customer_id | unique | true | BTREE |
| users | email | email | unique | true | BTREE |

## MariaDB foreign keys

| Table | Constraint | Columns | References table | Referenced columns |
| --- | --- | --- | --- | --- |
| branch_stock | branch_stock_ibfk_1 | branch_id | branches | id |
| branch_stock | branch_stock_ibfk_2 | ingredient_id | ingredients | id |
| loyalty_adjustments | loyalty_adjustments_ibfk_1 | customer_id | customers | id |
| loyalty_adjustments | loyalty_adjustments_ibfk_2 | actor_user_id | users | id |
| loyalty_transactions | loyalty_transactions_ibfk_1 | customer_id | customers | id |
| loyalty_transactions | loyalty_transactions_ibfk_2 | order_id | orders | id |
| order_lines | order_lines_ibfk_1 | order_id | orders | id |
| order_lines | order_lines_ibfk_2 | menu_item_id | menu_items | id |
| orders | orders_ibfk_1 | branch_id | branches | id |
| orders | orders_ibfk_2 | customer_id | customers | id |
| orders | orders_ibfk_3 | cashier_user_id | users | id |
| recipe_components | recipe_components_ibfk_1 | menu_item_id | menu_items | id |
| recipe_components | recipe_components_ibfk_2 | ingredient_id | ingredients | id |
| stock_adjustments | stock_adjustments_ibfk_1 | branch_id | branches | id |
| stock_adjustments | stock_adjustments_ibfk_2 | ingredient_id | ingredients | id |
| stock_adjustments | stock_adjustments_ibfk_3 | actor_user_id | users | id |
| stock_movements | fk_stock_movement_adjustment | adjustment_id | stock_adjustments | id |
| stock_movements | stock_movements_ibfk_1 | branch_id | branches | id |
| stock_movements | stock_movements_ibfk_2 | ingredient_id | ingredients | id |
| stock_movements | stock_movements_ibfk_3 | order_id | orders | id |
| stock_movements | stock_movements_ibfk_4 | receipt_id | stock_receipts | id |
| stock_receipts | stock_receipts_ibfk_1 | branch_id | branches | id |
| stock_receipts | stock_receipts_ibfk_2 | ingredient_id | ingredients | id |
| stock_receipts | stock_receipts_ibfk_3 | actor_user_id | users | id |
| users | users_ibfk_1 | customer_id | customers | id |

## MongoDB server

| Metric | Observed value |
| --- | --- |
| Version | 8.0.34 |
| Storage engine | wiredTiger |
| WiredTiger cache maximum | 3,569,352,704 B (3.32 GiB) |

## MongoDB collections

| Collection | Exact documents | Logical size (B) | Storage size (B) | Total index size (B) | Indexes |
| --- | --- | --- | --- | --- | --- |
| external_examples | 1000 | 320075 | 176128 | 53248 | 2 |
| profiles | 50 | 4900 | 20480 | 40960 | 2 |
| reviews | 40 | 18264 | 36864 | 122880 | 6 |

Document counts use count_documents({}). MongoDB storage statistics are server-reported physical/logical sizes.

## MongoDB indexes

| Collection | Index | Key | Unique | Storage (B) |
| --- | --- | --- | --- | --- |
| external_examples | _id_ | {"_id":1} | false | 28672 |
| external_examples | source_1_source_row_1 | {"source":1,"source_row":1} | true | 24576 |
| profiles | _id_ | {"_id":1} | false | 20480 |
| profiles | customer_id_1 | {"customer_id":1} | true | 20480 |
| reviews | _id_ | {"_id":1} | false | 20480 |
| reviews | uq_review_order | {"order_id":1} | true | 20480 |
| reviews | ix_review_branch_time | {"branch_id":1,"created_at":1} | false | 20480 |
| reviews | ix_review_rating_tags | {"rating":1,"tags":1} | false | 20480 |
| reviews | ix_review_sentiment_time | {"created_at":1,"sentiment_analysis.label":1} | false | 20480 |
| reviews | ix_review_pages | {"_id":-1,"created_at":-1} | false | 20480 |

## MongoDB validators

| Collection | Required fields | Declared fields | Validation level | Validation action |
| --- | --- | --- | --- | --- |
| external_examples | source, source_row, text, sentiment | prediction, sentiment, source, source_row, text | strict | error |
| profiles | customer_id, dietary_preferences, favourite_tags | customer_id, dietary_preferences, favourite_tags, updated_at, updated_by_user_id | strict | error |
| reviews | order_id, customer_id, branch_id, rating, text, tags, created_at, replies, source | branch_id, category_ratings, created_at, created_by_user_id, customer_id, order_id, rating, replies, sentiment_analysis, source, tags, text, updated_at, updated_by_user_id | strict | error |

Full nested validator rules and index options are in the machine-readable JSON under `mongodb.collections`. Only schema definitions and metadata are captured; document content is excluded.

## Measurement limits

The workspace drive reports an NVMe bus, but Windows did not report its physical media type. Docker Desktop VM-wide CPU and memory allocations were not exposed by these queries; no VM capacity is inferred from host resources. MariaDB reports index storage only as a per-table aggregate. The collection does not fingerprint record contents or measure query performance.

## Reproduction

From the repository root, with the existing Docker Compose stack running: `python scripts/collect_configuration.py`. The script reads Windows CIM, Docker inspection/cgroup metadata, SQLAlchemy/MariaDB metadata, and MongoDB server/collection metadata. It does not run migrations, change configuration, or write database records.

Exact row counts use `SELECT COUNT(*)` over the 14 SQLAlchemy model tables; table storage and SQL index definitions come from `information_schema.TABLES` and `information_schema.STATISTICS`. MongoDB counts use `count_documents({})`; storage, indexes and validators use `collStats`, `list_indexes()` and `collection.options()`. To verify artifacts against the Phase 3 count baseline, run `python scripts/verify_configuration.py`.

Outputs: `database/documentation/system_configuration.json`, `database/documentation/SYSTEM_CONFIGURATION.md`, and `database/documentation/CONFIGURATION_SUMMARY_TABLES.md`.
