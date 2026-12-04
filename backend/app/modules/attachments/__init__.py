"""The attachment routes and the rules that read the owner of a file.

A file belongs to an application, a chat message or a Bestellung. The routes check the
read rule of that owner, so this module imports `applications`, `orders` and `todos`. The
module `files` holds the storage, the scan, the drafts and the operations on one
attachment, and it imports none of them (spec 000651).
"""
