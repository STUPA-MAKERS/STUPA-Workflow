"""Who uses which part of the feature Personal (spec 003601, 003602, 003603).

The own data needs no permission: the employment makes a person an employee. The data
of the other employees opens only through one of three keys. A person outside both
groups gets 404 from every route, as for an element that does not exist.
"""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from app.modules.auth.principal import Principal
from app.modules.staff.models import StaffEmployment
from app.shared.errors import ForbiddenError, NotFoundError

VIEW = "org.staff.absence.view"
APPROVE = "org.staff.approve"
MANAGE = "org.staff.manage"
SETTINGS = "org.admin.staff.manage"
#: The mark of an agent token with the scope ``staff:use`` (spec 003631). It is no key
#: of the catalogue: no role holds it. A session cookie needs no mark.
OWN_MARK = "org.staff.own.use"


def not_found() -> NotFoundError:
    """Return the 404 of the feature: the same for no right and for no row."""
    return NotFoundError("Not found.")


def own_decision() -> ForbiddenError:
    """Return the 403 for a decision on the own data (spec 003603)."""
    return ForbiddenError("Nobody decides on the own data.", code="own_staff_decision")


@dataclass(frozen=True, slots=True)
class Actor:
    """The caller with the own employment, if there is one."""

    principal: Principal
    employment: StaffEmployment | None

    @property
    def approves(self) -> bool:
        """Tell whether the caller decides on requests and months."""
        return self.principal.has(APPROVE)

    @property
    def manages(self) -> bool:
        """Tell whether the caller holds the staff data of all employees."""
        return self.principal.has(MANAGE)

    @property
    def views(self) -> bool:
        """Tell whether the caller reads the absences of the other employees."""
        return self.principal.has(VIEW)

    @property
    def account(self) -> UUID | None:
        """Return the id of the account of the caller."""
        return self.principal.account_id

    def owns(self, employment: StaffEmployment) -> bool:
        """Tell whether ``employment`` is the own one."""
        return self.employment is not None and self.employment.id == employment.id

    def is_person_of(self, employment: StaffEmployment) -> bool:
        """Tell whether the caller is the person of ``employment``, with or without the mark."""
        return self.account is not None and employment.principal_id == self.account

    def inside(self) -> bool:
        """Tell whether the caller sees any part of the feature besides the settings."""
        return self.employment is not None or self.approves or self.manages or self.views


def uses_own(principal: Principal) -> bool:
    """Tell whether the caller may act on the own data: no token, or a token with the mark."""
    scope = principal.scope_permissions
    return scope is None or OWN_MARK in scope
