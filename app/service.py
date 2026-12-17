"""All reads and writes. No web framework code in here."""
from datetime import date, timedelta

from .auth import READ_ALL, WRITE_ALL, Forbidden
from .db import connect

STAGES = ["Qualify", "Discovery", "Validate", "Propose", "Closed won", "Closed lost"]
CLOSED_STAGES = {"Closed won", "Closed lost"}
TECH_WIN = ["Not started", "In progress", "Won", "Lost"]
TYPES = ["Demo", "POC", "RFP/RFI", "Discovery call", "Architecture review", "Other"]
STATUSES = ["New", "Scoping", "In progress", "Waiting on others", "Done"]
PRIORITIES = ["Low", "Medium", "High"]


class Invalid(ValueError):
    pass


class NotFound(LookupError):
    pass


def meta():
    return {
        "stages": STAGES, "tech_win": TECH_WIN, "types": TYPES,
        "statuses": STATUSES, "priorities": PRIORITIES,
    }


def _text(value, field, required=False, limit=10000):
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise Invalid(f"{field} must be text")
    value = value.strip()
    if required and not value:
        raise Invalid(f"{field} is required")
    if len(value) > limit:
        raise Invalid(f"{field} is too long")
    return value


def _choice(value, field, options):
    if value not in options:
        raise Invalid(f"{field} must be one of: {', '.join(options)}")
    return value


def _date(value, field):
    if value in (None, ""):
        return None
    try:
        return date.fromisoformat(value).isoformat()
    except (TypeError, ValueError):
        raise Invalid(f"{field} must be a date (YYYY-MM-DD)") from None


def _money(value):
    if value in (None, ""):
        return 0
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 10**12:
        raise Invalid("value must be a whole number, 0 or more")
    return value


def _account_id(conn, owner, name):
    name = _text(name, "account", required=True, limit=200)
    conn.execute("INSERT OR IGNORE INTO accounts (owner, name) VALUES (?, ?)", (owner, name))
    return conn.execute(
        "SELECT id FROM accounts WHERE owner = ? AND name = ?", (owner, name)
    ).fetchone()[0]


def _check_write(user, row):
    if row["owner"] != user.username and not user.can(WRITE_ALL):
        raise Forbidden("you can only change your own work")


# Opportunities

OPP_FIELDS = {
    "name": lambda v: _text(v, "name", required=True, limit=200),
    "ae": lambda v: _text(v, "ae", limit=200),
    "stage": lambda v: _choice(v, "stage", STAGES),
    "value": _money,
    "close_date": lambda v: _date(v, "close_date"),
    "tech_win": lambda v: _choice(v, "tech_win", TECH_WIN),
    "next_step": lambda v: _text(v, "next_step", limit=500),
    "description": lambda v: _text(v, "description"),
}

OPP_SELECT = """
    SELECT o.*, a.name AS account,
        (SELECT count(*) FROM requests r
         WHERE r.opportunity_id = o.id AND r.status != 'Done') AS open_requests
    FROM opportunities o JOIN accounts a ON a.id = o.account_id
"""


def list_opportunities(user, mine=False):
    everyone = user.can(READ_ALL) and not mine
    with connect() as conn:
        rows = conn.execute(
            OPP_SELECT + " WHERE (? OR o.owner = ?) ORDER BY o.close_date IS NULL, o.close_date, o.id",
            (everyone, user.username),
        ).fetchall()
        return [dict(r) for r in rows]


def _get_opp(conn, user, opp_id):
    row = conn.execute(
        OPP_SELECT + " WHERE o.id = ? AND (? OR o.owner = ?)",
        (opp_id, user.can(READ_ALL), user.username),
    ).fetchone()
    if row is None:
        raise NotFound("opportunity not found")
    return dict(row)


def _insert_opp(conn, user, data):
    values = {k: check(data[k]) for k, check in OPP_FIELDS.items() if k in data}
    if "name" not in values:
        raise Invalid("name is required")
    values["owner"] = user.username
    values["account_id"] = _account_id(conn, user.username, data.get("account"))
    cols = ", ".join(values)
    marks = ", ".join("?" for _ in values)
    cur = conn.execute(
        f"INSERT INTO opportunities ({cols}) VALUES ({marks})", list(values.values())
    )
    return cur.lastrowid


def create_opportunity(user, data):
    with connect() as conn:
        return _get_opp(conn, user, _insert_opp(conn, user, data))


def update_opportunity(user, opp_id, data):
    values = {k: check(data[k]) for k, check in OPP_FIELDS.items() if k in data}
    with connect() as conn:
        opp = _get_opp(conn, user, opp_id)
        _check_write(user, opp)
        if "account" in data:
            values["account_id"] = _account_id(conn, opp["owner"], data["account"])
        if values:
            sets = ", ".join(f"{k} = ?" for k in values)
            conn.execute(
                f"UPDATE opportunities SET {sets}, updated_at = datetime('now') WHERE id = ?",
                [*values.values(), opp_id],
            )
        return _get_opp(conn, user, opp_id)


def delete_opportunity(user, opp_id):
    with connect() as conn:
        _check_write(user, _get_opp(conn, user, opp_id))
        conn.execute("DELETE FROM opportunities WHERE id = ?", (opp_id,))


# Requests

REQ_FIELDS = {
    "title": lambda v: _text(v, "title", required=True, limit=300),
    "type": lambda v: _choice(v, "type", TYPES),
    "status": lambda v: _choice(v, "status", STATUSES),
    "priority": lambda v: _choice(v, "priority", PRIORITIES),
    "due_date": lambda v: _date(v, "due_date"),
    "notes": lambda v: _text(v, "notes"),
}

REQ_SELECT = """
    SELECT r.*, o.name AS opportunity, a.name AS account
    FROM requests r
    LEFT JOIN opportunities o ON o.id = r.opportunity_id
    LEFT JOIN accounts a ON a.id = o.account_id
"""


def list_requests(user, mine=False):
    everyone = user.can(READ_ALL) and not mine
    with connect() as conn:
        rows = conn.execute(
            REQ_SELECT + " WHERE (? OR r.owner = ?) ORDER BY r.due_date IS NULL, r.due_date, r.id",
            (everyone, user.username),
        ).fetchall()
        return [dict(r) for r in rows]


def _get_req(conn, user, req_id):
    row = conn.execute(
        REQ_SELECT + " WHERE r.id = ? AND (? OR r.owner = ?)",
        (req_id, user.can(READ_ALL), user.username),
    ).fetchone()
    if row is None:
        raise NotFound("request not found")
    return dict(row)


def _req_values(conn, user, data):
    values = {k: check(data[k]) for k, check in REQ_FIELDS.items() if k in data}
    if "opportunity_id" in data:
        opp_id = data["opportunity_id"]
        if opp_id is not None:
            if type(opp_id) is not int:
                raise Invalid("opportunity_id must be a number or null")
            _check_write(user, _get_opp(conn, user, opp_id))
        values["opportunity_id"] = opp_id
    return values


def create_request(user, data):
    # One transaction: if the task is rejected, a new project isn't left behind.
    with connect() as conn:
        data = dict(data)
        project = data.pop("new_opportunity", None)
        if project is not None:
            if not isinstance(project, dict):
                raise Invalid("new_opportunity must be an object")
            if data.get("opportunity_id") is not None:
                raise Invalid("choose an existing project or a new one, not both")
            _text(project.get("account"), "company name", required=True, limit=200)
            _text(project.get("name"), "project name", required=True, limit=200)
            data["opportunity_id"] = _insert_opp(conn, user, project)
        values = _req_values(conn, user, data)
        if "title" not in values:
            raise Invalid("title is required")
        values["owner"] = user.username
        cols = ", ".join(values)
        marks = ", ".join("?" for _ in values)
        cur = conn.execute(
            f"INSERT INTO requests ({cols}) VALUES ({marks})", list(values.values())
        )
        return _get_req(conn, user, cur.lastrowid)


def update_request(user, req_id, data):
    with connect() as conn:
        _check_write(user, _get_req(conn, user, req_id))
        values = _req_values(conn, user, data)
        if values:
            sets = ", ".join(f"{k} = ?" for k in values)
            conn.execute(
                f"UPDATE requests SET {sets}, updated_at = datetime('now') WHERE id = ?",
                [*values.values(), req_id],
            )
        return _get_req(conn, user, req_id)


def delete_request(user, req_id):
    with connect() as conn:
        _check_write(user, _get_req(conn, user, req_id))
        conn.execute("DELETE FROM requests WHERE id = ?", (req_id,))


# My day

def my_day(user, today=None):
    today = _date(today, "today") or date.today().isoformat()
    week_end = (date.fromisoformat(today) + timedelta(days=7)).isoformat()
    month_end = (date.fromisoformat(today) + timedelta(days=30)).isoformat()
    out = {"overdue": [], "due_today": [], "waiting": [], "this_week": [],
           "closing_soon": [], "no_next_step": []}
    for req in list_requests(user, mine=True):
        if req["status"] == "Done":
            continue
        due = req["due_date"]
        if req["status"] == "Waiting on others":
            out["waiting"].append(req)
        elif due and due < today:
            out["overdue"].append(req)
        elif due == today:
            out["due_today"].append(req)
        elif due and due <= week_end:
            out["this_week"].append(req)
    open_deals = [o for o in list_opportunities(user, mine=True) if o["stage"] not in CLOSED_STAGES]
    out["closing_soon"] = [
        o for o in open_deals if o["close_date"] and today <= o["close_date"] <= month_end
    ]
    out["no_next_step"] = [o for o in open_deals if not o["next_step"]]
    return out
