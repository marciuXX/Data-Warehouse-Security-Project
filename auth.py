from functools import wraps

from flask import flash, redirect, session, url_for
from werkzeug.security import check_password_hash

from db import get_auth_connection


def authenticate_user(username, password):
    with get_auth_connection(dict_rows=True) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, username, password_hash, display_name, db_role, region_label
                FROM app_users
                WHERE username = %s
                """,
                (username,),
            )
            user = cur.fetchone()

    if not user or not check_password_hash(user["password_hash"], password):
        return None

    return {
        "id": user["id"],
        "username": user["username"],
        "display_name": user["display_name"],
        "db_role": user["db_role"],
        "region_label": user["region_label"],
    }


def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if "user" not in session:
            flash("Najpierw się zaloguj.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped_view
