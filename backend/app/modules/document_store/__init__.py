"""Document store: the documents that the document service makes (spec 003302).

A document is an element with a number ``D-`` and its versions. The module holds the
tables, the client of the document service (rules 000033 and 000041 of
STUPA-MAKERS/templates), the signature of a dataset (spec 003306) and the service that
makes, takes, replaces and restores a document. The read rule of a document needs the read
rule of its source element, so the routes live in the module ``document_pages``.
"""
