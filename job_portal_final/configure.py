"""Create a local .env file without placing actual credentials into source code."""
from pathlib import Path
import getpass, json, secrets
path = Path(__file__).resolve().parent / ".env"
if path.exists():
    raise SystemExit(".env already exists. Edit it in a text editor instead of overwriting it.")
user = input("MySQL user [placement_app]: ").strip() or "placement_app"
password = getpass.getpass("MySQL password: ")
host = input("MySQL host [127.0.0.1]: ").strip() or "127.0.0.1"
port = input("MySQL port [3306]: ").strip() or "3306"
if not port.isdigit(): raise SystemExit("Port must be a number.")
settings={"DB_HOST":host,"DB_PORT":port,"DB_USER":user,"DB_PASSWORD":password,"DB_NAME":"placement_crm",
          "FLASK_SECRET_KEY":secrets.token_hex(32),"PORT":"5000"}
path.write_text("".join(f"{k}={json.dumps(v)}\n" for k,v in settings.items()), encoding="utf-8")
print(".env created. Keep it private.")
