# PostgreSQL Row-Level Security Demo

Simple Flask application for a Data Warehouse Security university project. It demonstrates PostgreSQL Row-Level Security (RLS) on the existing `sales` table in the `bhd_rls_project` database.

The important part: the application does not filter the dashboard by region. Every user runs the same sales list SQL:

```sql
SELECT id, order_id, region, product, category, sub_category, customer_name,
       country, city, amount, profit, quantity, sale_date
FROM sales
ORDER BY id
LIMIT 200;
```

PostgreSQL decides which rows are visible or modifiable through RLS policies on the database roles `user_eu`, `user_us`, and `admin_user`.

## Files

- `app.py` - Flask routes for login, dashboard, add, edit, and delete.
- `db.py` - PostgreSQL connection helpers.
- `auth.py` - login verification and route protection.
- `scripts/setup_auth.py` - creates the `app_auth` role, `app_users` table, grants, and demo users.
- `scripts/rls_smoke_test.py` - verifies that RLS works for direct database connections.
- `templates/` - Bootstrap pages.
- `static/style.css` - small UI polish.

## Setup

Create and activate a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
pip install -r requirements.txt
```

Create a local environment file:

```powershell
Copy-Item .env.example .env
```

Edit `.env` and fill in `PG_ADMIN_PASSWORD`. The default values assume:

- database: `bhd_rls_project`
- auth role: `app_auth` / `auth123`
- RLS roles: `user_eu` / `eu123`, `user_us` / `us123`, `admin_user` / `admin123`

Prepare the application login table and demo users:

```powershell
python scripts/setup_auth.py
```

Run the RLS smoke test:

```powershell
python scripts/rls_smoke_test.py
```

Start the Flask app:

```powershell
python app.py
```

Open `http://127.0.0.1:5000`.

## Demo Users

| Username | Password | Database role | Expected rows |
| --- | --- | --- | --- |
| `eu` | `eu123` | `user_eu` | EU only |
| `us` | `us123` | `user_us` | US only |
| `admin` | `admin123` | `admin_user` | EU and US |

Only safe user data is stored in the Flask session: application user id, username, display name, database role, and region label. Passwords are never stored in the session.

## How To Demonstrate RLS

1. Log in as `eu`.
2. Show that only `EU` rows appear on the dashboard.
3. Click `Add sale`, choose region `US`, and submit. PostgreSQL should reject the insert with: `Operation blocked by PostgreSQL Row-Level Security.`
4. Edit an existing `EU` row, change its region to `US`, and submit. PostgreSQL should reject the update.
5. Log in as `admin` and show that both `EU` and `US` rows are visible.

## Security Notes For The Presentation

- `app_auth` is used only for checking credentials in `app_users`.
- `app_auth` has no access to the `sales` table.
- Sales operations open a fresh PostgreSQL connection as the logged-in user's database role.
- The dashboard query contains no `WHERE region = ...` filter.
- Inserts, updates, and deletes use parameterized SQL.
- Existing `sales` data and RLS policies are not recreated, dropped, disabled, or bypassed.
