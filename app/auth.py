"""Who is asking, and what they are allowed to do.

User management is switched off by default: every request runs as the built-in
local admin, 'me'. Roles and permissions are defined here and nowhere else.
See docs/users-and-roles.md for what is left to do before switching it on.
"""
import os
from dataclasses import dataclass

READ_ALL = "read_all"          # see other people's deals and sub-tasks
WRITE_ALL = "write_all"        # change other people's deals and sub-tasks
MANAGE_USERS = "manage_users"  # add users, change roles, deactivate
RESET_DATA = "reset_data"      # wipe and reload the demo data

# Everyone can read and change their own work. Roles only add to that.
ROLES = {
    "admin": {READ_ALL, WRITE_ALL, MANAGE_USERS, RESET_DATA},
    "manager": {READ_ALL},
    "architect": set(),
}


class Unauthorized(Exception):
    pass


class Forbidden(Exception):
    pass


@dataclass(frozen=True)
class User:
    username: str
    role: str

    def can(self, permission: str) -> bool:
        return permission in ROLES.get(self.role, set())

    def require(self, permission: str) -> None:
        if not self.can(permission):
            raise Forbidden("your role doesn't allow that")


LOCAL = User("me", "admin")


def enabled() -> bool:
    return os.environ.get("JONES_AUTH", "off").strip().lower() != "off"


def current_user() -> User:
    """The user behind this request. Sign-in gets plugged in here, and only here."""
    if not enabled():
        return LOCAL
    # Fail closed: turning the switch on before sign-in exists locks the API.
    raise Unauthorized("user management is on, but no sign-in method is set up yet")
