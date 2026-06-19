import os
import sys
from pathlib import Path

import psycopg2
from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

from db import base_connection_params  # noqa: E402


ROLE_PASSWORDS = {
    "user_eu": "DB_USER_EU_PASSWORD",
    "user_us": "DB_USER_US_PASSWORD",
    "admin_user": "DB_ADMIN_USER_PASSWORD",
}


def connect_role(role):
    return psycopg2.connect(
        **base_connection_params(),
        user=role,
        password=os.getenv(ROLE_PASSWORDS[role]),
    )


def print_result(name, passed, detail=""):
    status = "PASS" if passed else "FAIL"
    suffix = f" - {detail}" if detail else ""
    print(f"{status}: {name}{suffix}")


def distinct_regions(role):
    with connect_role(role) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT DISTINCT region FROM sales ORDER BY region")
            return [row[0] for row in cur.fetchall()]


def assert_regions(role, expected):
    regions = distinct_regions(role)
    passed = regions == expected
    print_result(f"{role} sees {expected}", passed, f"actual={regions}")
    return passed


def assert_blocked_insert(role, blocked_region):
    conn = None
    try:
        conn = connect_role(role)
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO sales (
                    order_id, region, product, category, sub_category,
                    customer_name, country, city, amount, profit, quantity, sale_date
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    f"RLS-SMOKE-{role}",
                    blocked_region,
                    "RLS Smoke Test Product",
                    "Technology",
                    "Accessories",
                    "Smoke Test Customer",
                    "Test Country",
                    "Test City",
                    10.00,
                    1.00,
                    1,
                    "2026-06-19",
                ),
            )
        if conn:
            conn.rollback()
        print_result(f"{role} cannot insert region {blocked_region}", False, "insert unexpectedly succeeded")
        return False
    except psycopg2.Error as error:
        message = str(error).lower()
        passed = (
            getattr(error, "pgcode", None) == "42501"
            or "row-level security" in message
            or "violates row-level security policy" in message
            or "polityk" in message
            or "bezpieczeństwa na poziomie wierszy" in message
        )
        print_result(f"{role} cannot insert region {blocked_region}", passed, str(error).splitlines()[0])
        return passed
    finally:
        try:
            conn.close()
        except Exception:
            pass


def main():
    checks = [
        assert_regions("user_eu", ["EU"]),
        assert_regions("user_us", ["US"]),
        assert_regions("admin_user", ["EU", "US"]),
        assert_blocked_insert("user_eu", "US"),
        assert_blocked_insert("user_us", "EU"),
    ]

    if not all(checks):
        raise SystemExit(1)

    print("All RLS smoke tests passed.")


if __name__ == "__main__":
    main()
