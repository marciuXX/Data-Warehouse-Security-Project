import os
from contextlib import contextmanager

import psycopg2
from dotenv import load_dotenv
from psycopg2.extras import RealDictCursor


load_dotenv()


SALE_COLUMNS = [
    "order_id",
    "region",
    "product",
    "category",
    "sub_category",
    "customer_name",
    "country",
    "city",
    "amount",
    "profit",
    "quantity",
    "sale_date",
]

SALE_SELECT_COLUMNS = ["id", *SALE_COLUMNS]

ROLE_PASSWORD_ENV = {
    "user_eu": "DB_USER_EU_PASSWORD",
    "user_us": "DB_USER_US_PASSWORD",
    "admin_user": "DB_ADMIN_USER_PASSWORD",
}


def base_connection_params():
    return {
        "host": os.getenv("PG_HOST", "localhost"),
        "port": os.getenv("PG_PORT", "5432"),
        "dbname": os.getenv("PG_DATABASE", "bhd_rls_project"),
    }


def connect_as(user, password, dict_rows=False):
    cursor_factory = RealDictCursor if dict_rows else None
    return psycopg2.connect(
        **base_connection_params(),
        user=user,
        password=password,
        cursor_factory=cursor_factory,
    )


def get_auth_connection(dict_rows=True):
    return connect_as(
        os.getenv("AUTH_DB_USER", "app_auth"),
        os.getenv("AUTH_DB_PASSWORD", "auth123"),
        dict_rows=dict_rows,
    )


def get_sales_connection(db_role, dict_rows=True):
    env_name = ROLE_PASSWORD_ENV.get(db_role)
    if not env_name:
        raise ValueError(f"Unsupported database role: {db_role}")

    password = os.getenv(env_name)
    if not password:
        raise RuntimeError(f"Missing password environment variable: {env_name}")

    return connect_as(db_role, password, dict_rows=dict_rows)


@contextmanager
def sales_connection_for_session(session_data, dict_rows=True):
    conn = get_sales_connection(session_data["db_role"], dict_rows=dict_rows)
    try:
        yield conn
    except Exception:
        if not conn.closed:
            conn.rollback()
        raise
    finally:
        conn.close()


def is_rls_error(error):
    message = str(error).lower()
    return (
        getattr(error, "pgcode", None) == "42501"
        or "row-level security" in message
        or "violates row-level security policy" in message
        or "polityk" in message
        or "bezpieczeństwa na poziomie wierszy" in message
    )
