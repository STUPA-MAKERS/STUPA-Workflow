"""Status lists: the statuses of an element kind as admin configuration.

The statuses of a Bestellung (and of an Event) are rows of ``status_def`` that an admin
edits on the pages "Bestellzustände" and "Veranstaltungszustände"
(F/administration/admin/003035). The code reads only
the phase of a status, never its key (spec 003036).
"""
