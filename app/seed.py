"""Fictional demo data. Dates are relative to today so My day is never empty."""
from datetime import date, timedelta

from . import service
from .auth import LOCAL
from .db import connect


def reset():
    with connect() as conn:
        conn.execute("DELETE FROM requests")
        conn.execute("DELETE FROM opportunities")
        conn.execute("DELETE FROM accounts")

    def day(offset):
        return (date.today() + timedelta(days=offset)).isoformat()

    def opp(account, name, ae, stage, value, close, tech_win, next_step):
        return service.create_opportunity(LOCAL, {
            "account": account, "name": name, "ae": ae, "stage": stage, "value": value,
            "close_date": day(close), "tech_win": tech_win, "next_step": next_step,
        })["id"]

    hybrid = opp("Northwind Logistics", "Hybrid cloud refresh", "Sam Carter", "Validate",
                 420000, 45, "In progress", "Agree POC success criteria with their infra lead")
    dr = opp("Contoso Health", "DR modernisation", "Priya Shah", "Discovery",
             185000, 80, "In progress", "Run the second discovery workshop")
    vdi = opp("Fabrikam Manufacturing", "VDI replacement", "Tom Walker", "Propose",
              260000, 21, "Won", "")
    edge = opp("Tailspin Retail", "Store edge platform", "Sam Carter", "Qualify",
               640000, 140, "Not started", "")
    opp("Woodgrove Bank", "Backup consolidation", "Priya Shah", "Closed won",
        98000, -12, "Won", "")

    def req(title, opp_id, kind, status, priority, due, notes=""):
        service.create_request(LOCAL, {
            "title": title, "opportunity_id": opp_id, "type": kind, "status": status,
            "priority": priority, "due_date": day(due), "notes": notes,
        })

    req("Draft POC test plan", hybrid, "POC", "In progress", "High", 0,
        "Cover failover, backup and day-2 operations.")
    req("Size the three-node cluster", hybrid, "Architecture review", "Scoping", "Medium", 4)
    req("Answer security section of the RFI", dr, "RFP/RFI", "In progress", "High", -2)
    req("Prep second discovery workshop", dr, "Discovery call", "New", "Medium", 3)
    req("Get sign-off on the bill of materials", vdi, "Other", "Waiting on others", "High", 1,
        "With their procurement team since last week.")
    req("Platform overview demo", edge, "Demo", "New", "Low", 9)
    req("Send handover notes to delivery", vdi, "Other", "New", "Medium", 0)
    req("Reference architecture walkthrough", hybrid, "Demo", "Done", "Medium", -6)
