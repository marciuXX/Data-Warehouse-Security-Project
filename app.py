from flask import Flask, flash, redirect, render_template, request, session, url_for
from psycopg2 import Error as PsycopgError

from auth import authenticate_user, login_required
from db import SALE_COLUMNS, is_rls_error, sales_connection_for_session


app = Flask(__name__)
app.config.from_prefixed_env()
app.secret_key = app.config.get("SECRET_KEY", "change-me")


SALE_SELECT_SQL = """
SELECT id, order_id, region, product, category, sub_category, customer_name,
       country, city, amount, profit, quantity, sale_date
FROM sales
ORDER BY id DESC
LIMIT 200
"""

SALE_BY_ID_SQL = """
SELECT id, order_id, region, product, category, sub_category, customer_name,
       country, city, amount, profit, quantity, sale_date
FROM sales
WHERE id = %s
"""


def current_user():
    return session.get("user")


def sale_from_form(form):
    return {
        "order_id": form.get("order_id", "").strip(),
        "region": form.get("region", "").strip(),
        "product": form.get("product", "").strip(),
        "category": form.get("category", "").strip(),
        "sub_category": form.get("sub_category", "").strip(),
        "customer_name": form.get("customer_name", "").strip(),
        "country": form.get("country", "").strip(),
        "city": form.get("city", "").strip(),
        "amount": form.get("amount") or None,
        "profit": form.get("profit") or None,
        "quantity": form.get("quantity") or None,
        "sale_date": form.get("sale_date") or None,
    }


def flash_database_error(error):
    app.logger.error("Database operation failed", exc_info=True)
    if is_rls_error(error):
        flash("Operacja zablokowana przez PostgreSQL Row-Level Security.", "danger")
    else:
        flash("Operacja na bazie danych nie powiodła się. Szczegóły znajdziesz w logach konsoli.", "danger")


@app.context_processor
def inject_user():
    return {"current_user": current_user()}


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user():
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        try:
            user = authenticate_user(username, password)
        except PsycopgError as error:
            flash_database_error(error)
            return render_template("login.html")

        if user:
            session.clear()
            session["user"] = user
            flash(f"Witaj, {user['display_name']}.", "success")
            return redirect(url_for("dashboard"))

        flash("Nieprawidłowa nazwa użytkownika lub hasło.", "danger")

    return render_template("login.html")


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    session.clear()
    flash("Wylogowano pomyślnie.", "info")
    return redirect(url_for("login"))


@app.route("/")
@login_required
def dashboard():
    sales = []
    try:
        with sales_connection_for_session(current_user(), dict_rows=True) as conn:
            with conn.cursor() as cur:
                cur.execute(SALE_SELECT_SQL)
                sales = cur.fetchall()
    except PsycopgError as error:
        flash_database_error(error)

    return render_template("dashboard.html", sales=sales)


@app.route("/sales/new", methods=["GET", "POST"])
@login_required
def add_sale():
    sale = {column: "" for column in SALE_COLUMNS}
    if request.method == "POST":
        sale = sale_from_form(request.form)
        columns = ", ".join(SALE_COLUMNS)
        placeholders = ", ".join(["%s"] * len(SALE_COLUMNS))
        values = [sale[column] for column in SALE_COLUMNS]
        try:
            with sales_connection_for_session(current_user(), dict_rows=True) as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        f"INSERT INTO sales ({columns}) VALUES ({placeholders})",
                        values,
                    )
                conn.commit()
            flash("Sprzedaż została dodana.", "success")
            return redirect(url_for("dashboard"))
        except PsycopgError as error:
            flash_database_error(error)

    return render_template("sale_form.html", mode="add", sale=sale)


@app.route("/sales/<int:sale_id>/edit", methods=["GET", "POST"])
@login_required
def edit_sale(sale_id):
    try:
        with sales_connection_for_session(current_user(), dict_rows=True) as conn:
            with conn.cursor() as cur:
                cur.execute(SALE_BY_ID_SQL, (sale_id,))
                sale = cur.fetchone()
    except PsycopgError as error:
        flash_database_error(error)
        return redirect(url_for("dashboard"))

    if not sale:
        flash("Nie znaleziono rekordu albo odmówiono dostępu.", "warning")
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        sale = sale_from_form(request.form)
        assignments = ", ".join([f"{column} = %s" for column in SALE_COLUMNS])
        values = [sale[column] for column in SALE_COLUMNS]
        values.append(sale_id)
        try:
            with sales_connection_for_session(current_user(), dict_rows=True) as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        f"UPDATE sales SET {assignments} WHERE id = %s",
                        values,
                    )
                    if cur.rowcount == 0:
                        conn.rollback()
                        flash("Nie zaktualizowano żadnego wiersza. Rekord może być ukryty przez RLS.", "warning")
                        return redirect(url_for("dashboard"))
                conn.commit()
            flash("Sprzedaż została zaktualizowana.", "success")
            return redirect(url_for("dashboard"))
        except PsycopgError as error:
            flash_database_error(error)

    return render_template("sale_form.html", mode="edit", sale=sale, sale_id=sale_id)


@app.route("/sales/<int:sale_id>/delete", methods=["POST"])
@login_required
def delete_sale(sale_id):
    try:
        with sales_connection_for_session(current_user(), dict_rows=True) as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM sales WHERE id = %s", (sale_id,))
                if cur.rowcount == 0:
                    conn.rollback()
                    flash("Nie usunięto żadnego wiersza. Rekord może być ukryty przez RLS.", "warning")
                else:
                    conn.commit()
                    flash("Sprzedaż została usunięta.", "success")
    except PsycopgError as error:
        flash_database_error(error)

    return redirect(url_for("dashboard"))


if __name__ == "__main__":
    app.run(debug=True)
