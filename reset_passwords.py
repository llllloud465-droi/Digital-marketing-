"""Reset a login. Usage: python reset_passwords.py admin NEWPASSWORD
For an existing username, set a new password and reactivate the account."""
import sys
from werkzeug.security import generate_password_hash
import app

conn = app.db()
pairs = [(sys.argv[1], sys.argv[2])] if len(sys.argv) == 3 else [("admin", "Admin@12345"), ("manager", "manager123"), ("staff", "staff123")]
for name, pw in pairs:
    n = conn.execute("UPDATE users SET password_hash=?, status='active' WHERE lower(username)=lower(?)",
                     (generate_password_hash(pw), name)).rowcount
    print(f"{name}: password updated" if n else f"{name}: no such user")
conn.commit()
