"""Start a disposable API for the Playwright browser smoke suite."""

from pathlib import Path
import secrets
import sys
from tempfile import TemporaryDirectory

import uvicorn
from cryptography.fernet import Fernet

from seed_demo import seed

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.config import Settings
from app.main import create_app


def main() -> None:
    with TemporaryDirectory(prefix="databridge-smoke-") as directory:
        state = Path(directory)
        settings = Settings(
            app_env="test", secret_key=secrets.token_urlsafe(48), encryption_key=Fernet.generate_key().decode(),
            metadata_database_url=f"sqlite:///{(state / 'metadata.db').as_posix()}",
            sqlite_root=state / "targets", chroma_path=state / "chroma",
            enable_semantic_search=False, redis_url="",
        )
        seed(settings.sqlite_root / "demo.db")
        application = create_app(settings)
        core_lifespan = application.router.lifespan_context

        from contextlib import asynccontextmanager

        @asynccontextmanager
        async def seed_account(app):
            async with core_lifespan(app):
                app.state.services.auth.create_user("browser-smoke", "temporary-browser-only")
                yield

        application.router.lifespan_context = seed_account
        uvicorn.run(application, host="127.0.0.1", port=8000, access_log=False)


if __name__ == "__main__":
    main()
