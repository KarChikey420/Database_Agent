from base64 import urlsafe_b64encode
from pathlib import Path
import secrets

from seed_demo import seed

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    try:
        with (ROOT / ".env").open("x", encoding="utf-8") as handle:
            template = (ROOT / ".env.example").read_text(encoding="utf-8")
            key = urlsafe_b64encode(secrets.token_bytes(32)).decode()
            handle.write(template.replace("SECRET_KEY=\n", f"SECRET_KEY={secrets.token_urlsafe(48)}\n")
                         .replace("ENCRYPTION_KEY=\n", f"ENCRYPTION_KEY={key}\n"))
        print("Created local .env.")
    except FileExistsError:
        print("Using existing local .env.")
    demo = ROOT / "data" / "demo.db"
    if not demo.exists():
        seed(demo)
    print("SQLite demo is available as demo.db.")


if __name__ == "__main__":
    main()
