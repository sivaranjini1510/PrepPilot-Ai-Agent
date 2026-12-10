import sqlite3

from app import auth
from app.memory.store import Store


def test_password_hash_is_salted_and_verifies():
    first = auth.hash_password("correct horse battery")
    second = auth.hash_password("correct horse battery")

    assert first != second
    assert auth.verify_password("correct horse battery", first)
    assert not auth.verify_password("wrong password", first)


def test_account_email_is_unique_and_case_normalized(store):
    email = auth.normalize_email(" Learner@Example.com ")
    store.create_account("learner-1", email, auth.hash_password("password123"), "Learner")

    account = store.get_account_by_email("learner@example.com")
    assert account["id"] == "learner-1"
    assert auth.verify_password("password123", account["password_hash"])

    try:
        store.create_account("learner-2", email, auth.hash_password("password456"), "Another")
    except sqlite3.IntegrityError:
        pass
    else:
        raise AssertionError("duplicate email should be rejected")


def test_email_validation():
    assert auth.valid_email("person@example.com")
    assert not auth.valid_email("not-an-email")


def test_store_migrates_existing_users_table(tmp_path):
    database = tmp_path / "legacy.db"
    with sqlite3.connect(database) as connection:
        connection.execute("CREATE TABLE users(id TEXT PRIMARY KEY, created TEXT)")
        connection.execute("INSERT INTO users VALUES('existing-user', '2025-01-01')")

    store = Store(str(database))
    store.ensure_user("existing-user")
    store.create_account("new-user", "new@example.com", auth.hash_password("password123"), "New")

    assert store.get_account_by_email("new@example.com")["id"] == "new-user"
    assert len(store.user_sessions("existing-user")) == 0
    store.conn.close()
