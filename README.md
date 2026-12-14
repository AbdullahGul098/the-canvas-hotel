# The Canvas — Hotel Management System
Built by DataPilot Solutions.

## Included in this starter version
- Admin login
- Room creation and deletion (rooms with booking history are protected)
- Booking register with date-overlap validation
- Record additional guest payments
- Expense register
- Dashboard totals and financial summary

## Run locally
1. Install Python 3.11 or newer.
2. Create and activate a virtual environment.
3. Run `pip install -r requirements.txt`.
4. Set environment variables:
   - `SECRET_KEY` to a long random secret
   - `ADMIN_PASSWORD` to a strong initial password
5. Run `python app.py`.
6. Open `http://127.0.0.1:5000`.

Default username: `admin`. Set `ADMIN_PASSWORD` before first run. If not set, the development fallback is `ChangeMe123!`; never deploy with that fallback.

## Deploy online
This project includes a Render blueprint (`render.yaml`). Create a Render account, connect the GitHub repository containing these files, and deploy the blueprint. Set `ADMIN_PASSWORD` to a strong unique password in Render before deployment. Keep the generated `SECRET_KEY` private.

## Before using with real hotel data
This is an MVP starter, not yet a fully audited production system. Test all workflows with sample data first. Add staff roles, audit logs, backups, data export, cancellation/refund handling, monthly reports, and stronger operational controls before relying on it for live financial records. Use HTTPS and restrict account access.
