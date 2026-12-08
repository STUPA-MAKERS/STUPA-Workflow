"""Protocol module: meeting minutes.

The module stores a Markdown body for the editor. The `finalize` step makes the
two documents of the protocol through the document service (type VS-GRE-PRO-01,
spec 003315) and stores their PDFs in MinIO. The send mails them to the gremium
mailing list.
"""
