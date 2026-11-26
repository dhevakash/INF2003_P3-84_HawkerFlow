# Phase 4A report-ready summary tables

Collected: **2026-11-25T13:09:54.211703+00:00** (UTC).

## Host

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

## Application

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

## Container limits

| Service | Docker CPU limit (cores) | Docker memory limit | cgroup cpu.max | cgroup memory.max |
| --- | --- | --- | --- | --- |
| app | No explicit Docker limit | No explicit Docker limit | max 100000 | max |
| mariadb | No explicit Docker limit | No explicit Docker limit | max 100000 | max |
| mongo | No explicit Docker limit | No explicit Docker limit | max 100000 | max |

## MariaDB

| Metric | Observed value |
| --- | --- |
| Server version | 11.4.13-MariaDB-ubu2404 |
| Default storage engine | InnoDB |
| Transaction isolation | REPEATABLE-READ |
| InnoDB buffer pool | 134,217,728 B (0.12 GiB) |
| Maximum connections | 151 |

## Relational tables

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

## MongoDB

| Metric | Observed value |
| --- | --- |
| Version | 8.0.34 |
| Storage engine | wiredTiger |
| WiredTiger cache maximum | 3,569,352,704 B (3.32 GiB) |

## Document collections

| Collection | Exact documents | Logical size (B) | Storage size (B) | Total index size (B) | Indexes |
| --- | --- | --- | --- | --- | --- |
| external_examples | 1000 | 320075 | 176128 | 53248 | 2 |
| profiles | 50 | 4900 | 20480 | 40960 | 2 |
| reviews | 40 | 18264 | 36864 | 122880 | 6 |

Lengths are server-reported storage metadata; counts are exact read-only queries. See `SYSTEM_CONFIGURATION.md` for interpretation and full index lists.
