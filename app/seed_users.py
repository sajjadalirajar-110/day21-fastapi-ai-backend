import os

from app.auth import hash_password
from app.config import get_settings
from app.db import create_database_engine, create_session_factory, initialize_database
from app.repositories import create_or_update_user


def main() -> None:
    username = os.getenv("SEED_USERNAME")
    password = os.getenv("SEED_PASSWORD")
    role = os.getenv("SEED_ROLE")
    if not username or not password or not role:
        raise SystemExit(
            "Set SEED_USERNAME, SEED_PASSWORD, and SEED_ROLE "
            "(admin or user)",
        )
    if role not in {"admin", "user"}:
        raise SystemExit("SEED_ROLE must be admin or user")

    settings = get_settings()
    engine = create_database_engine(settings.database_url)
    initialize_database(engine)
    session_factory = create_session_factory(engine)
    try:
        with session_factory() as db:
            create_or_update_user(
                db,
                username=username,
                password_hash=hash_password(password),
                role=role,
            )
    finally:
        engine.dispose()

    print(f"Created or updated user '{username}' with role '{role}'")


if __name__ == "__main__":
    main()
