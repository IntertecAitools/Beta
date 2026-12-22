"""Demo users: one per approver role in approval_matrix.csv, plus an Estimator who prepares quotations.
No authentication; the UI switches user and every request names its user in the X-Demo-User header."""
from __future__ import annotations

import re

import pandas as pd

PREPARER_ROLE = "Estimator"
# Demo mode only: a user who can reset the demo data. Not a Beta role and not in approval_matrix.csv; who
# administers the real system is open (OQ-FE-1). It can neither prepare nor approve quotations.
DEMO_ADMIN_ROLE = "Administrator"
# One account that holds every role's permissions, for the person who runs the platform. It signs in with a
# username and password (BETA_ADMIN_PASSWORD_HASH in the untracked .env). It still may not approve a quotation
# it submitted itself.
PLATFORM_ADMIN_ROLE = "Platform admin"
PLATFORM_ADMIN_ID = "platform-admin"


def acts_as(user: dict, *roles: str) -> bool:
    """Whether the user may act in one of these roles: holds it, or is the platform admin."""
    return user["role"] in roles or user["role"] == PLATFORM_ADMIN_ROLE


def roles_from_matrix(matrix: pd.DataFrame) -> list[str]:
    """Distinct approver roles, in matrix order. 'X, then the value-band approver' names role X
    followed by a reference to another rule's approver, which is not a separate role."""
    roles: list[str] = []
    for a in matrix.approver:
        for part in re.split(r",\s*then\s+", str(a)):
            part = part.strip()
            if part.lower().startswith("the value-band approver"):
                continue
            if part not in roles:
                roles.append(part)
    return roles


def slug(role: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", role.lower()).strip("-")


def demo_users(matrix: pd.DataFrame, demo_admin: bool = True) -> list[dict]:
    users = [dict(id=f"demo-{slug(PREPARER_ROLE)}", name=PREPARER_ROLE, role=PREPARER_ROLE, can_approve=False)]
    for role in roles_from_matrix(matrix):
        users.append(dict(id=f"demo-{slug(role)}", name=role, role=role, can_approve=True))
    if demo_admin:
        users.append(dict(id="demo-admin", name="Administrator", role=DEMO_ADMIN_ROLE, can_approve=False))
    users.append(dict(id=PLATFORM_ADMIN_ID, name="Platform admin", role=PLATFORM_ADMIN_ROLE, can_approve=True))
    return users
