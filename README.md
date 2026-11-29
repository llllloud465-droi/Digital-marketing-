# Digital Inventory

Inventory, billing and staff management for a shop. Flask + SQLite.

## Run

```bash
python -m venv venv
venv\Scripts\activate          # Windows   (macOS/Linux: source venv/bin/activate)
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000

The database upgrades itself on start. Your existing products, customers and sales are kept.

## Roles

| Permission | Staff | Manager | Admin |
|---|---:|---:|---:|
| Create bills, scan and sell | yes | yes | yes |
| Look up products and stock / add customers | yes | yes | yes |
| See own sales | yes | yes | yes |
| Add / edit / delete products and prices | | yes | yes |
| See all sales, profit and reports | | yes | yes |
| Approve, add, disable staff and reset staff passwords | | yes | yes |
| Add managers, enable/disable managers and reset manager passwords | | | yes |
| Change own password | yes | yes | yes |

Admin is the highest role. Admin can manage both managers and staff. Managers can manage staff only. Admin accounts cannot be disabled or changed from the team-management page.

## Sign in

| Role | Username | Initial password |
|---|---|---|
| Admin | `admin` | `Admin@12345` |
| Manager | `manager` | `manager123` |
| Staff | `staff` | `staff123` |

The Admin account is created automatically if missing. If an existing `Admin` account is found, it is promoted to Admin and its initial password is set to `Admin@12345` during this upgrade. Change the Admin password immediately using **Change password** in the sidebar. Manager/staff demo accounts are created only if their usernames/emails are free; existing passwords are preserved.

Forgot a password? Run `python reset_passwords.py admin NEWPASSWORD` (or replace `admin` with an existing username). The no-argument command resets the three demo accounts.

**New staff:** use *Request an account* on the sign-in page. A manager or admin approves it on the Team page. Admins can create either staff or manager accounts; managers can create staff accounts only.

**On duty** means a staff member is signed in and was active within the last 4 hours. Signing out ends their shift.

## Notes

- Set `SECRET_KEY` in the environment for production. Otherwise a random key is created once in `instance/secret.key`.
- `FLASK_DEBUG=1 python app.py` turns on debug mode. It is off by default.
- Camera scanning needs HTTPS or localhost, plus camera permission.
- Back up `database.db` and `static/uploads/` together.
