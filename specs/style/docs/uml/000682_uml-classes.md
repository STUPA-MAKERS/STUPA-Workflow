---
id: "000682"
title: The model specs show every database model and its relations, one spec for each module
kind: style
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
tests:
  - "backend/tests/unit/scripts/test_build_uml.py:test_model_specs_have_each_table_and_foreign_key"
  - "backend/tests/unit/scripts/test_build_uml.py:test_check_values_reads_an_in_list"
implementation:
  - scripts/build_uml.py
  - specs/structures/backend/models
scope:
  - specs/
  - scripts/
  - backend/app/modules
---

# The model specs show every database model and its relations, one spec for each module

The folder `specs/structures/backend/models/` must hold one class spec for each module of `backend/app/modules` with SQLAlchemy models. Each model of the module must be a class with one attribute for each column: its name, its type, `PK` for a primary key column, `NULL` for a column that can be empty, and the values of a check constraint that lists them.

The spec must show one relation for each foreign key of a model of the module. The relation must go from the model with the foreign key to the referenced model, with the column, the `ON DELETE` action and the multiplicity: `1` when the column is unique, otherwise `*`. A referenced model of a different module must be a class without attributes. The script must read the models from the SQLAlchemy metadata, not from the source text.

Reason: The data model is spread over 30 modules. The module is the boundary that the code already has (spec 000645), and the specs show how the tables of different modules hang together.

Test: A unit test finds each model of the metadata and each foreign key in the specs.
