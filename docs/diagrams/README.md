# Database design diagrams

These diagrams describe the authoritative application model. The
[design notes](../DATABASE_DESIGN.md) and [Phase 3 after-audit](../../database/documentation/phase3-after-schema-audit.json)
record the synchronised local installation.

| Diagram | Report export | Editable source | Coverage |
|---|---|---|---|
| Complete relational ERD | [SVG](relational-erd.svg), [PNG](relational-erd.png) | [DOT](relational-erd.dot), [Mermaid](../../database/er_diagram.mmd) | All 14 tables, 88 columns, 25 FK relationships |
| Sales and loyalty | [SVG](relational-sales-points.svg), [PNG](relational-sales-points.png) | [DOT](relational-sales-points.dot) | Focused relational view for report readability |
| Stock | [SVG](relational-stock.svg), [PNG](relational-stock.png) | [DOT](relational-stock.dot) | Stock, receipts, adjustments and movement origins; recipes appear in the full ERD |
| Reviews | [SVG](mongo-reviews.svg), [PNG](mongo-reviews.png) | [DOT](mongo-reviews.dot) | Review fields, replies, categories and sentiment |
| Profiles | [SVG](mongo-profiles.svg), [PNG](mongo-profiles.png) | [DOT](mongo-profiles.dot) | Customer preferences and update audit fields |
| External examples | [SVG](mongo-external_examples.svg), [PNG](mongo-external_examples.png) | [DOT](mongo-external_examples.dot) | Yelp ground truth and separate prediction object |
| System architecture (Phase 8D) | [SVG](system-architecture.svg), [PNG](system-architecture.png) | [DOT](system-architecture.dot) | Current Cloudflare/domain and direct IP routes, EC2 Nginx/FastAPI/MariaDB, Atlas, and separate local development scope. See [configuration](../PHASE8D_DOMAIN_CONFIGURATION.md). |
| Cross-database references | [SVG](cross-database-relationships.svg), [PNG](cross-database-relationships.png) | [DOT](cross-database-relationships.dot) | Application validation and consistency boundaries |

SVG is resolution-independent. PNG exports are 3,600 pixels wide, or 6,400 for
the complete ERD. Use the focused relational figures on ordinary report pages;
the full ERD is suitable for an enlarged appendix. Actual dimensions and renderer
warnings are recorded in [render-verification.json](render-verification.json).
Arrows point from FK to referenced PK; endpoint numbers indicate cardinality.
UQ marks membership in a unique key, which can be composite. The dictionaries
identify complete constraint groups. A nullable FK does not imply SQL enforces
the application's business workflow.

## Reproduction

From the repository root, with the application's Python requirements installed:

```powershell
python scripts/generate_database_docs.py
python scripts/generate_database_docs.py --check
npm.cmd ci --prefix docs/diagram-tools --ignore-scripts --no-audit --no-fund
npm.cmd run render --prefix docs/diagram-tools
python scripts/verify_database_docs.py
```

For an architecture-only update with those dependencies already installed, use
`node docs/diagram-tools/render.mjs system-architecture.dot`; the other seven exports
and their manifest entries are preserved.

Generation uses SQLAlchemy metadata and in-memory recording adapters for MongoDB
initializers and SQL query builders. It makes no database connections. The two
architecture DOT files are maintained manually from the service implementation.
The renderer uses pinned Viz.js/Graphviz and resvg dependencies; Arial is preferred,
and different installed fonts can change layout. Mermaid is retained as an
alternative editable source; the supplied image exports are rendered from DOT.

Optional live metadata inspection, with existing application configuration:

```powershell
python scripts/audit_database_documentation.py
```

This reads schema metadata and writes the live audit and index inventory. It does
not apply migrations or initialize collections. If using the running app container,
copy the documentation scripts into `/code/scripts`, execute there, and copy the
paths listed in `database/documentation/generated-files.json` back to the host,
along with that manifest, the audit JSON and `docs/RELATIONAL_INDEXES.md`.
Do not start a new application instance merely to generate documentation: its
startup lifecycle is separate from these offline scripts.
