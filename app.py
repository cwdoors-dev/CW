import os
from decimal import Decimal, InvalidOperation
from flask import Flask, render_template, request
try:
    import pyodbc
except ModuleNotFoundError:
    pyodbc = None

app = Flask(__name__)

DEFAULT_CONNECTION = (
    "Data Source=CW-GLS\\CWGLASS;"
    "Initial Catalog=CWTempering;"
    "Integrated Security=True"
)


def get_connection_string() -> str:
    return os.getenv("CW_GLASS_CONNECTION_STRING", DEFAULT_CONNECTION)


def to_decimal(value) -> Decimal:
    if value is None:
        return Decimal("0")
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return Decimal("0")


@app.route("/", methods=["GET", "POST"])
def index():
    error = None
    sales_order_number = ""
    line_number = ""
    rows = []
    total_list = Decimal("0")
    total_discounted = Decimal("0")

    if request.method == "POST":
        sales_order_number = request.form.get("sales_order_number", "").strip()
        line_number = request.form.get("line_number", "").strip()

        try:
            sales_order_int = int(sales_order_number)
            line_number_int = int(line_number)
            prefixed_order = f"E{sales_order_int}"

            if pyodbc is None:
                raise RuntimeError("pyodbc is not installed on this environment.")

            with pyodbc.connect(get_connection_string()) as conn:
                with conn.cursor() as cursor:
                    cursor.execute(
                        "EXEC USP_CWT_Get_Glass_Pricing2 @SalesOrderNumber=?, @LineNumber=?",
                        prefixed_order,
                        line_number_int,
                    )
                    result = cursor.fetchall()

            for record in result:
                list_value = to_decimal(getattr(record, "TotalNetPrice", None))
                discounted_value = to_decimal(getattr(record, "ChargeValue", None))

                total_list += list_value
                total_discounted += discounted_value
                rows.append(
                    {
                        "list": list_value,
                        "discounted": discounted_value,
                    }
                )
        except ValueError:
            error = "Please enter valid whole numbers for Sales Order and Line Number."
        except Exception as exc:
            if pyodbc is not None and isinstance(exc, pyodbc.Error):
                error = f"Database error: {exc}"
            else:
                error = str(exc)

    return render_template(
        "index.html",
        error=error,
        sales_order_number=sales_order_number,
        line_number=line_number,
        rows=rows,
        total_list=total_list,
        total_discounted=total_discounted,
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
