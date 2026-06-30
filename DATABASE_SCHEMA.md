# Database Schema

The system uses SQLAlchemy ORM models against SQLite by default (swappable to
PostgreSQL/MySQL by changing `DATABASE_URL` in `.env`).

## Table: `vendors`

| Column      | Type         | Notes                          |
|-------------|--------------|---------------------------------|
| id          | INTEGER (PK) | Auto-increment                 |
| name        | VARCHAR(255) | Unique, indexed                |
| created_at  | DATETIME     | Defaults to record creation    |

## Table: `invoices`

| Column             | Type         | Notes                                                  |
|--------------------|--------------|---------------------------------------------------------|
| id                 | INTEGER (PK) | Auto-increment                                          |
| invoice_number     | VARCHAR(100) | Indexed                                                  |
| vendor_id          | INTEGER (FK) | References `vendors.id`                                 |
| customer_name      | VARCHAR(255) | Nullable                                                 |
| invoice_date       | DATE         | Nullable (flagged by validator if missing)               |
| due_date           | DATE         | Nullable                                                 |
| tax_amount         | FLOAT        | Defaults to 0.0                                          |
| total_amount       | FLOAT        | Defaults to 0.0                                          |
| currency           | VARCHAR(10)  | Defaults to "USD"                                        |
| payment_status     | ENUM         | Pending / Paid / Overdue / Partial                       |
| validation_status  | ENUM         | Valid / Invalid / Needs Review                           |
| validation_errors  | TEXT         | JSON-encoded array of validation messages                |
| expense_category   | VARCHAR(100) | Predicted by the rule-based expense classifier            |
| source_file        | VARCHAR(500) | Path to the archived source PDF                          |
| file_hash          | VARCHAR(64)  | SHA-256 of the uploaded file, used for duplicate detection|
| is_duplicate       | BOOLEAN      | True if flagged as a duplicate                            |
| processing_date    | DATETIME     | When the record was created                               |
| updated_at         | DATETIME     | Auto-updated on modification                              |

## Table: `activity_logs`

| Column     | Type         | Notes                                              |
|------------|--------------|------------------------------------------------------|
| id         | INTEGER (PK) | Auto-increment                                       |
| action     | VARCHAR(100) | e.g. UPLOAD_REJECTED, INVOICE_PROCESSED, EXPORT       |
| detail     | TEXT         | Free-text detail message                              |
| success    | BOOLEAN      | Whether the action succeeded                          |
| timestamp  | DATETIME     | When the action occurred                              |

## Relationships

```
vendors (1) ──── (many) invoices
```

## Design Notes

- Duplicates are intentionally **not** blocked at the database constraint
  level. They are detected in the application layer (`DatabaseManager.find_duplicate`)
  by matching `(invoice_number + vendor)` or an identical `file_hash`, and are
  stored with `is_duplicate=True` and `validation_status=Invalid` so they remain
  visible in the audit trail rather than silently disappearing.
- `validation_errors` is stored as JSON text rather than a separate table to
  keep the schema simple; for a multi-tenant production deployment this would
  be normalized into a `validation_issues` table.
