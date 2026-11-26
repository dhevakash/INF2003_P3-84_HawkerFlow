# MongoDB document dictionary

Generated from `app/nosql.py`. Required means present in that containing object. Optional does not mean null is permitted. Nested fields become required only when their parent object exists. MongoDB adds `_id`; the application normally uses ObjectId, but validators do not constrain its BSON type. Top-level additional properties are allowed. Only category_ratings rejects unknown properties. Foreign-looking IDs are integer values, not database-enforced SQL references.

## reviews

| Field path | Required in parent? | Validation |
|---|---|---|
| `order_id` | yes | `{"bsonType": ["int", "long"], "minimum": 1}` |
| `customer_id` | yes | `{"bsonType": ["int", "long"], "minimum": 1}` |
| `branch_id` | yes | `{"bsonType": ["int", "long"], "minimum": 1}` |
| `rating` | yes | `{"bsonType": ["int", "long"], "minimum": 1, "maximum": 5}` |
| `text` | yes | `{"bsonType": "string", "minLength": 3, "maxLength": 2000}` |
| `tags` | yes | `{"bsonType": "array", "maxItems": 10, "uniqueItems": true, "items": {"bsonType": "string", "minLength": 1, "maxLength": 40}}` |
| `created_at` | yes | `{"bsonType": "date"}` |
| `updated_at` | no | `{"bsonType": "date"}` |
| `source` | yes | `{"enum": ["synthetic_purchase", "application_purchase"]}` |
| `sentiment_analysis` | no | `{"bsonType": "object"}` |
| `sentiment_analysis.label` | yes | `{"enum": ["positive", "neutral", "negative"]}` |
| `sentiment_analysis.score` | yes | `{"bsonType": ["double", "int"], "minimum": -1, "maximum": 1}` |
| `sentiment_analysis.method` | yes | `{"bsonType": "string"}` |
| `sentiment_analysis.text_hash` | yes | `{"bsonType": "string"}` |
| `sentiment_analysis.analysed_at` | yes | `{"bsonType": "date"}` |
| `created_by_user_id` | no | `{"bsonType": ["int", "long"], "minimum": 1}` |
| `updated_by_user_id` | no | `{"bsonType": ["int", "long"], "minimum": 1}` |
| `category_ratings` | no | `{"bsonType": "object", "additionalProperties": false}` |
| `category_ratings.food` | no | `{"bsonType": ["int", "long"], "minimum": 1, "maximum": 5}` |
| `category_ratings.service` | no | `{"bsonType": ["int", "long"], "minimum": 1, "maximum": 5}` |
| `category_ratings.value` | no | `{"bsonType": ["int", "long"], "minimum": 1, "maximum": 5}` |
| `replies` | yes | `{"bsonType": "array", "maxItems": 20}` |
| `replies[].manager_user_id` | yes | `{"bsonType": ["int", "long"]}` |
| `replies[].text` | yes | `{"bsonType": "string", "minLength": 1, "maxLength": 1000}` |
| `replies[].created_at` | yes | `{"bsonType": "date"}` |
| `replies[].updated_at` | no | `{"bsonType": "date"}` |
| `replies[].updated_by_user_id` | no | `{"bsonType": ["int", "long"], "minimum": 1}` |

Indexes:

- `_id`: unique (MongoDB default).
- `{"keys": [["order_id", 1]], "unique": true, "name": "uq_review_order"}`
- `{"keys": [["branch_id", 1], ["created_at", 1]], "name": "ix_review_branch_time"}`
- `{"keys": [["rating", 1], ["tags", 1]], "name": "ix_review_rating_tags"}`
- `{"keys": [["sentiment_analysis.label", 1], ["created_at", 1]], "name": "ix_review_sentiment_time"}`
- `{"keys": [["created_at", -1], ["_id", -1]], "name": "ix_review_pages"}`

Validation: `strict` / `error`.

## profiles

| Field path | Required in parent? | Validation |
|---|---|---|
| `customer_id` | yes | `{"bsonType": ["int", "long"], "minimum": 1}` |
| `dietary_preferences` | yes | `{"bsonType": "array", "maxItems": 10, "uniqueItems": true, "items": {"bsonType": "string", "minLength": 1, "maxLength": 40}}` |
| `favourite_tags` | yes | `{"bsonType": "array", "maxItems": 10, "uniqueItems": true, "items": {"bsonType": "string", "minLength": 1, "maxLength": 40}}` |
| `updated_at` | no | `{"bsonType": "date"}` |
| `updated_by_user_id` | no | `{"bsonType": ["int", "long"], "minimum": 1}` |

Indexes:

- `_id`: unique (MongoDB default).
- `{"keys": [["customer_id", 1]], "unique": true}`

Validation: `strict` / `error`.

## external_examples

| Field path | Required in parent? | Validation |
|---|---|---|
| `source` | yes | `{"enum": ["UCI_YELP"]}` |
| `source_row` | yes | `{"bsonType": ["int", "long"], "minimum": 1}` |
| `text` | yes | `{"bsonType": "string", "minLength": 1}` |
| `sentiment` | yes | `{"bsonType": ["int", "long"], "minimum": 0, "maximum": 1}` |
| `prediction` | no | `{"bsonType": "object"}` |
| `prediction.label` | yes | `{"enum": ["positive", "neutral", "negative"]}` |
| `prediction.score` | yes | `{"bsonType": ["double", "int"], "minimum": -1, "maximum": 1}` |
| `prediction.method` | yes | `{"bsonType": "string"}` |
| `prediction.text_hash` | yes | `{"bsonType": "string"}` |
| `prediction.analysed_at` | yes | `{"bsonType": "date"}` |

Indexes:

- `_id`: unique (MongoDB default).
- `{"keys": [["source", 1], ["source_row", 1]], "unique": true}`

Validation: `strict` / `error`.
