# Glass Pricing Quick Web App

Simple Flask web app that calls:

- `USP_CWT_Get_Glass_Pricing2 @SalesOrderNumber VarChar(15), @LineNumber int`

## What it does

1. User enters:
   - Sales Order (int)
   - Line Number (int)
2. App prepends `E` to Sales Order (example: `12345` → `E12345`).
3. Calls the stored procedure.
4. Displays only:
   - `TotalNetPrice` as **List**
   - `ChargeValue` as **Discounted**
5. Adds a **Total** row that sums `List` and `Discounted`.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate  # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

Then open:

- `http://localhost:5000`

## Share on your network

The app binds to `0.0.0.0`, so others on your LAN can use:

- `http://<your-computer-ip>:5000`

## Connection string

Default connection string in app:

- `Data Source=CW-GLS\\CWGLASS;Initial Catalog=CWTempering;Integrated Security=True`

You can override with environment variable:

```bash
export CW_GLASS_CONNECTION_STRING='Data Source=...;Initial Catalog=...;Integrated Security=True'
```
