"""User administration. Every function needs the manage_users permission."""
from .auth import MANAGE_USERS, ROLES
from .db import connect
from .service import Invalid, NotFound, _choice, _text

COLUMNS = "id, username, name, role, active, created_at"


def _get(conn, user_id):
    row = conn.execute(f"SELECT {COLUMNS} FROM users WHERE id = ?", (user_id,)).fetchone()
    if row is None:
        raise NotFound("user not found")
    return dict(row)


def list_users(user):
    user.require(MANAGE_USERS)
    with connect() as conn:
        return [dict(r) for r in conn.execute(f"SELECT {COLUMNS} FROM users ORDER BY id")]


def create_user(user, data):
    user.require(MANAGE_USERS)
    username = _text(data.get("username"), "username", required=True, limit=200).lower()
    name = _text(data.get("name"), "name", required=True, limit=200)
    role = _choice(data.get("role", "architect"), "role", list(ROLES))
    with connect() as conn:
        if conn.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone():
            raise Invalid("that username is taken")
        cur = conn.execute(
            "INSERT INTO users (username, name, role) VALUES (?, ?, ?)", (username, name, role)
        )
        return _get(conn, cur.lastrowid)


def update_user(user, user_id, data):
    """Change name, role or active. Users are deactivated rather than deleted."""
    user.require(MANAGE_USERS)
    values = {}
    if "name" in data:
        values["name"] = _text(data["name"], "name", required=True, limit=200)
    if "role" in data:
        values["role"] = _choice(data["role"], "role", list(ROLES))
    if "active" in data:
        if type(data["active"]) is not bool:
            raise Invalid("active must be true or false")
        values["active"] = int(data["active"])
    with connect() as conn:
        _get(conn, user_id)
        if values:
            sets = ", ".join(f"{k} = ?" for k in values)
            conn.execute(f"UPDATE users SET {sets} WHERE id = ?", [*values.values(), user_id])
        admins = conn.execute(
            "SELECT count(*) FROM users WHERE role = 'admin' AND active = 1"
        ).fetchone()[0]
        if admins == 0:
            raise Invalid("there has to be at least one active admin")
        return _get(conn, user_id)
