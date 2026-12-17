"""Public facade of the applications service.

`ApplicationsService` combines the concerns. The router and all other callers bind to
exactly this class. The implementation lives in the ops classes:

* `create.CreateOps`: application creation, public and managed
* `on_behalf.OnBehalfOps`: capture on behalf of an applicant, applicant search
* `edits.EditOps`: versioned data edits with diff, version history, deletion
* `reads.ReadOps`: detail view, pinned effective form, status timeline
* `listing.ListingOps`: filtered listing, Gremium scope, tasks, name maps
* `comments.CommentOps`: internal and public comments
* `anonymize.AnonymizeOps`: GDPR anonymization
* `links.LinkOps`: the version links of an application and the copy of its answers
* `new_version.NewVersionOps`: the new version of a denied or returned Antrag
* `type_change.TypeChangeOps`: the change of the Antragsart
"""

from __future__ import annotations

from app.modules.applications.service.anonymize import AnonymizeOps
from app.modules.applications.service.comments import CommentOps
from app.modules.applications.service.create import CreateOps
from app.modules.applications.service.edits import EditOps
from app.modules.applications.service.links import LinkOps
from app.modules.applications.service.listing import ListingOps
from app.modules.applications.service.new_version import NewVersionOps
from app.modules.applications.service.on_behalf import OnBehalfOps
from app.modules.applications.service.reads import ReadOps
from app.modules.applications.service.type_change import TypeChangeOps


class ApplicationsService(
    NewVersionOps,
    OnBehalfOps,
    CreateOps,
    EditOps,
    ReadOps,
    ListingOps,
    CommentOps,
    AnonymizeOps,
    LinkOps,
    TypeChangeOps,
):
    """DB-backed application operations, bound to one `AsyncSession`."""
