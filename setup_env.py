"""Creates a .env file with a new random secret key. Usage: python setup_env.py [--production]"""
import secrets
import sys
from pathlib import Path

path = Path(__file__).resolve().parent / ".env"
if path.exists():
    sys.exit(".env already exists; nothing changed.")
prod = "--production" in sys.argv
text = (Path(__file__).resolve().parent / ".env.example").read_text()
text = text.replace("SECRET_KEY=", f"SECRET_KEY={secrets.token_urlsafe(50)}")
text = text.replace("ADMIN_URL=manage-desk/", f"ADMIN_URL=desk-{secrets.token_hex(4)}/")
if prod:
    text = text.replace("DEBUG=True", "DEBUG=False").replace("HTTPS=False", "HTTPS=True")
path.write_text(text)
path.chmod(0o600)
admin = next(line.split("=", 1)[1] for line in text.splitlines() if line.startswith("ADMIN_URL="))
print(f".env created. Your private admin address is: /{admin}")
