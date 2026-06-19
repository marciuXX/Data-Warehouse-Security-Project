import os
import sys
from pathlib import Path

import psycopg2
from psycopg2 import sql
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

from db import base_connection_params  # noqa: E402


DEMO_USERS = [
    ("eu", "eu123", "EU Sales User", "user_eu", "EU"),
    ("us", "us123", "US Sales User", "user_us", "US"),
    ("admin", "admin123", "Administrator", "admin_user", "ALL"),
]


def admin_connection():
    return psycopg2.connect(
        **base_connection_params(),
        user=os.getenv("PG_ADMIN_USER", "postgres"),
        password=os.getenv("PG_ADMIN_PASSWORD"),
    )


def role_exists(cur, role_name):
    cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role_name,))
    return cur.fetchone() is not None


def main():
    auth_user = os.getenv("AUTH_DB_USER", "app_auth")
    auth_password = os.getenv("AUTH_DB_PASSWORD", "auth123")
    database = os.getenv("PG_DATABASE", "bhd_rls_project")

    with admin_connection() as conn:
        conn.autocommit = True

        with conn.cursor() as cur:
            # Create or update app_auth role
            if role_exists(cur, auth_user):
                cur.execute(
                    sql.SQL("ALTER ROLE {} LOGIN PASSWORD %s").format(
                        sql.Identifier(auth_user)
                    ),
                    (auth_password,),
                )
            else:
                cur.execute(
                    sql.SQL("CREATE ROLE {} LOGIN PASSWORD %s").format(
                        sql.Identifier(auth_user)
                    ),
                    (auth_password,),
                )

            # Create application users table
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS app_users (
                    id SERIAL PRIMARY KEY,
                    username TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    display_name TEXT NOT NULL,
                    db_role TEXT NOT NULL CHECK (db_role IN ('user_eu', 'user_us', 'admin_user')),
                    region_label TEXT
                )
                """
            )

            # Grants for app_auth
            cur.execute(
                sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                    sql.Identifier(database),
                    sql.Identifier(auth_user),
                )
            )

            cur.execute(
                sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(
                    sql.Identifier(auth_user)
                )
            )

            cur.execute(
                sql.SQL("GRANT SELECT ON app_users TO {}").format(
                    sql.Identifier(auth_user)
                )
            )

            # app_auth should NOT access sales directly
            cur.execute(
                sql.SQL("REVOKE ALL ON sales FROM {}").format(
                    sql.Identifier(auth_user)
                )
            )

            # Seed demo application users
            for username, password, display_name, db_role, region_label in DEMO_USERS:
                cur.execute(
                    """
                    INSERT INTO app_users (
                        username,
                        password_hash,
                        display_name,
                        db_role,
                        region_label
                    )
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (username)
                    DO UPDATE SET
                        password_hash = EXCLUDED.password_hash,
                        display_name = EXCLUDED.display_name,
                        db_role = EXCLUDED.db_role,
                        region_label = EXCLUDED.region_label
                    """,
                    (
                        username,
                        generate_password_hash(password),
                        display_name,
                        db_role,
                        region_label,
                    ),
                )

    print("Auth role, app_users table, grants, and demo users are ready.")


if __name__ == "__main__":
    main()