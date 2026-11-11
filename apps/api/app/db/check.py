from sqlalchemy import text

from app.db.session import engine


def check_database() -> bool:
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return True


if __name__ == "__main__":
    check_database()
    print("SupportPilot database connection successful.")
