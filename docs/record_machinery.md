# How record handling works in Invenio RDM

Simplified: only the classes and members you need to follow a request. Taken from the packages installed in `.venv`.

## 1. The layers

```mermaid
flowchart LR
    HTTP[HTTP request] --> Resource
    Resource -->|identity, data| Service
    Service --> Policy[PermissionPolicy]
    Service --> Schema[marshmallow Schema]
    Service --> Components
    Service --> Record[Record / Draft]
    Record --> Model[SQLAlchemy model]
    Model --> PG[(PostgreSQL)]
    Service --> Indexer
    Indexer --> OS[(OpenSearch)]
```

- **Resource**: HTTP only. Parses the request, calls the service, serializes the answer.
- **Service**: business logic. Checks permissions, validates, coordinates.
- **Record**: a `dict` holding the JSON, plus system fields.
- **Model**: one database row.

## 2. Data layer

The data layer has two kinds of classes with different jobs. Do not mix them up.

- **Model** (`...Metadata`): a SQLAlchemy class. One instance is one table row. It only knows columns and tables. No business logic.
- **Record** (`Record`, `Draft`, `RDMRecord`, ...): a Python class that wraps one model row and represents the **domain entity** (the dataset entry). It holds the data as a `dict`, owns the behaviour (system fields, validation, signals), and knows how to save and load itself through its model.

### 2.1 The three concerns

```mermaid
flowchart TB
    Svc["Service<br/><i>use case: permission, schema, components, unit of work</i>"]
    Rec["Record / Draft<br/><i>domain entity: a dict + system fields + create / get_record / commit / delete</i>"]
    Mod["Model (...Metadata)<br/><i>SQLAlchemy: one row, columns, no logic</i>"]
    Tbl[("PostgreSQL table")]

    Svc -->|"calls"| Rec
    Rec -->|"record.model (one row)"| Mod
    Mod -->|"ORM mapping"| Tbl
```

| Layer | Class | Is it a "manager"? | What it holds |
|---|---|---|---|
| Service | `RDMRecordService` (handles both records and drafts) | **Yes, this is the manager**: it runs one use case (create a draft, update a draft, publish, read, delete...) and coordinates permission checks, schema, components and the unit of work | no record or draft data of its own |
| Record | `RDMRecord`, `RDMDraft` | **No, it is the domain entity**, and it also carries its own persistence methods (`create`, `get_record`, `commit`, `delete`). This style is called Active Record | the data, as dict keys, plus a reference to its model |
| Model | `RDMRecordMetadata`, `RDMDraftMetadata` | no, it is the storage row (one table for published records, one for drafts) | the same JSON in its `json` column, plus columns that are not in the JSON (`parent_id`, `version_id`, `bucket_id`, ... and for drafts `fork_version_id`, `expires_at`) |

So your guess is right in spirit: the Record class handles the domain entity. The difference is that the Record is the entity itself, not a manager of it. The managing role is played by the service, and the Record or Draft is what the service creates, loads and saves.

How a Record and its model work together (`invenio_records/api.py`). A Draft works the same way, with `RDMDraft` and `RDMDraftMetadata`:

| Record method | What it does with the model |
|---|---|
| `Record.create(data)` | builds the model `cls.model_cls(id=..., data=data)`, builds `cls(data, model=model)`, adds the model to the session |
| `Record.get_record(id)` | queries `model_cls`, returns `cls(model.json, model=model)` |
| `record.commit()` | writes `model.json = dict(record)`, marks it modified, merges into the session |
| `record.delete()` | soft delete sets `model.is_deleted = True`, hard delete (`force=True`) deletes the row |
| `record.id`, `.created`, `.updated`, `.revision_id` | read straight from `record.model` |

Nothing reaches PostgreSQL until `db.session.commit()`. The unit of work from section 4 does that.

### 2.2 The SQLAlchemy models (tables)

This is the persistence side. Only models are in this diagram.

```mermaid
classDiagram
    direction TB

    namespace invenio_records {
        class RecordMetadataBase {
            <<SQLAlchemy mixin>>
            +id UUID
            +json JSONB
            +version_id
            +created
            +updated
            +is_deleted
        }
    }

    namespace invenio_drafts_resources {
        class ParentRecordMixin {
            <<SQLAlchemy mixin>>
            +parent_id FK
            +parent
            +index
        }
        class DraftMetadataBase {
            <<SQLAlchemy mixin>>
            +fork_version_id
            +expires_at
        }
    }

    namespace invenio_rdm_records {
        class RDMRecordMetadata {
            <<table rdm_records_metadata>>
            +bucket_id FK
            +media_bucket_id FK
            +deletion_status
        }
        class RDMDraftMetadata {
            <<table rdm_drafts_metadata>>
            +bucket_id FK
            +media_bucket_id FK
        }
        class RDMParentMetadata {
            <<table rdm_parents_metadata>>
        }
    }

    RecordMetadataBase <|-- DraftMetadataBase
    RecordMetadataBase <|-- RDMRecordMetadata
    RecordMetadataBase <|-- RDMParentMetadata
    DraftMetadataBase <|-- RDMDraftMetadata
    ParentRecordMixin <|-- RDMRecordMetadata
    ParentRecordMixin <|-- RDMDraftMetadata
    RDMRecordMetadata --> RDMParentMetadata : parent_id
    RDMDraftMetadata --> RDMParentMetadata : parent_id
```

All three tables share the columns of `RecordMetadataBase`: the JSON in `json`, an id, a version counter for optimistic locking, and timestamps. Only the table classes (`<<table ...>>`) have a table. The mixins add columns to them.

For solset the generated models are `SolsetRecordMetadata` (`solset_metadata`), `SolsetDraftMetadata` (`solset_draft_metadata`) and `SolsetParentRecordMetadata` (`solset_parent_metadata`).

### 2.3 The Record classes (domain entities)

This is the domain side. Only record classes are in this diagram.

```mermaid
classDiagram
    direction TB

    class dict

    namespace invenio_records {
        class IR_RecordBase["RecordBase"] {
            <<domain entity base>>
            +model
            +model_cls
            +dumps()
            +loads(data)
        }
        class IR_Record["Record"] {
            +create(data)
            +get_record(id)
            +get_records(ids)
            +commit()
            +delete()
        }
    }

    namespace invenio_records_resources {
        class RR_Record["Record"] {
            +metadata
            +dumper
        }
    }

    namespace invenio_drafts_resources {
        class DR_Record["Record"] {
            +pid
            +parent
            +versions
            +publish(draft)
        }
        class DR_Draft["Draft"] {
            +fork_version_id
            +expires_at
            +new_version(record)
            +edit(record)
        }
    }

    namespace invenio_rdm_records {
        class RDM_CommonFieldsMixin["CommonFieldsMixin"] {
            +access
            +pids
            +custom_fields
            +relations
            +bucket
            +review
        }
        class RDM_Record["RDMRecord"] {
            <<published record>>
            +index
            +files
            +media_files
            +deletion_status
            +tombstone
            +stats
        }
        class RDM_Draft["RDMDraft"] {
            <<draft>>
            +index
            +files
            +media_files
        }
        class RDM_Parent["RDMParent"] {
            <<parent of all versions>>
            +access
            +communities
            +pids
        }
    }

    dict <|-- IR_RecordBase
    IR_RecordBase <|-- IR_Record
    IR_Record <|-- RR_Record
    RR_Record <|-- DR_Record
    DR_Record <|-- DR_Draft
    DR_Record <|-- RDM_Record
    DR_Draft <|-- RDM_Draft
    RDM_CommonFieldsMixin <|-- RDM_Record
    RDM_CommonFieldsMixin <|-- RDM_Draft
    RDM_Record --> RDM_Parent : parent
    RDM_Draft --> RDM_Parent : parent
```

### 2.4 Which model belongs to which Record

The link between the two sides is the class attribute `model_cls`.

| Record class | `model_cls` | Table |
|---|---|---|
| `RDMRecord` | `RDMRecordMetadata` | `rdm_records_metadata` |
| `RDMDraft` | `RDMDraftMetadata` | `rdm_drafts_metadata` |
| `RDMParent` | `RDMParentMetadata` | `rdm_parents_metadata` |
| `SolsetRecord` | `SolsetRecordMetadata` | `solset_metadata` |
| `SolsetDraft` | `SolsetDraftMetadata` | `solset_draft_metadata` |
| `SolsetParentRecord` | `SolsetParentRecordMetadata` | `solset_parent_metadata` |

The short names repeat across packages, so here are the full paths: `invenio_records.api.RecordBase`, `invenio_records.api.Record`, `invenio_records.models.RecordMetadataBase`, `invenio_records_resources.records.api.Record`, `invenio_drafts_resources.records.api.Record`, `invenio_drafts_resources.records.api.Draft`, `invenio_drafts_resources.records.models.DraftMetadataBase`, `invenio_drafts_resources.records.models.ParentRecordMixin`, and `invenio_rdm_records.records.api.<name>` / `invenio_rdm_records.records.models.<name>` for the RDM classes.

### System fields

`pid`, `access`, `files`, `parent` and the others are **system fields**: Python descriptors declared on the class. Each one turns part of the JSON or a table column into an object, and can hook into the record's life cycle (`post_create`, `pre_commit`, `pre_dump`, `post_load`, ...).

```python
record["metadata"]["title"]   # plain dict access to the JSON
record.access.protection      # system field: an object built from record["access"]
record.parent                 # system field: loaded through the parent_id column
```

### The word "record"

"Record" has two unrelated uses. Keep them apart and most of the confusion goes away.

#### Use 1: "record" as an everyday word

It means "one dataset entry in the repository". Example: you create the solset entry "Sun 2026-01-05", save it, publish it, then edit it and publish a second version. Everyday talk calls all of this "the record". In the system it is several separate objects:

| What exists | Class | Stored in |
|---|---|---|
| the work as a whole (all versions) | `SolsetParentRecord` | table `solset_parent_metadata` |
| the published version 1 | `SolsetRecord` | table `solset_metadata` |
| the draft you are editing for version 2 | `SolsetDraft` | table `solset_draft_metadata` |
| a copy for searching | a JSON document | OpenSearch index |

So when someone says "the record", ask: the published one, the draft, the whole work, or the search document?

#### Use 2: `Record` as a Python class name

Here "record" means only: **a `dict` with JSON that is saved in a database row, plus extra abilities**. Each package in the stack adds abilities and keeps the name `Record`:

```
invenio_records.api.Record                       a dict that can be saved: create(), commit(), delete()
  invenio_records_resources.records.api.Record   + system fields (pid, access, ...)
    invenio_drafts_resources.records.api.Record  + parent, versions, publish()
      invenio_rdm_records...RDMRecord            + RDM fields. This is the PUBLISHED record
      invenio_drafts_resources...Draft           + draft fields. This is the DRAFT
        invenio_rdm_records...RDMDraft           + RDM fields
```

Reading this:
- The first three are only building blocks. You never use them directly.
- `RDMRecord` and `RDMDraft` are the real classes. Neither is a subclass of the other, both are built on the same base.
- `SolsetRecord` is `RDMRecord` plus the solset fields. `SolsetDraft` is the same for drafts.
- A draft **is also** a "record" in the Python sense (it is a dict saved in a row). It is just not an `RDMRecord`.

#### Names that contain "Record" but mean something else

| Name | What it really is |
|---|---|
| `RDMRecordMetadata` | not a record, it is the database table definition (one row) |
| `RecordService`, `RecordResource` | not records, they are the code that handles records. They also handle drafts |
| `FileRecord` | the small record describing one file (name, size). The file content is elsewhere |
| `RecordItem`, `RecordList` | not records, they are the service's return values (one record or a list, already checked for permissions) |

Quick test when you meet a name: does it hold data (a record), does it do something with data (service, resource), or does it describe the table (metadata)? Print `cls.__mro__` (see section 5) to see the real parents.

## 3. Service and resource layer

Three packages build the service and the resource, one on top of the other. The service chain and the resource chain have the same three levels, and each level adds one concept.

### 3.1 The three packages

| Package | Adds | Service | Resource | Resource config |
|---|---|---|---|---|
| `invenio_records_resources` | **published records**: create, read, search, update, delete | `RecordService` | `RecordResource` | `RecordResourceConfig` |
| `invenio_drafts_resources` | **drafts and versions**: edit, update draft, publish, new version | `RecordService` | `RecordResource` | `RecordResourceConfig` |
| `invenio_rdm_records` | **the RDM product**: tombstones, deletion requests, embargo, PIDs, review, quotas | `RDMRecordService` | `RDMRecordResource` | `RDMRecordResourceConfig` |

Both levels in the first two packages are named `RecordService` and `RecordResource`, so always check the package. For solset, `SolsetRecordService` and `SolsetRecordResource` sit on top of the RDM ones.

### 3.2 Class diagram

Each box is one package, and holds the service, the resource and the config that belong together at that level. Inheritance arrows go from one package to the next, so the three chains (service, resource, config) run in parallel.

```mermaid
classDiagram
    direction TB

    namespace invenio_records_resources {
        class RR_Service["RecordService"] {
            +create()
            +read()
            +search()
            +update()
            +delete()
        }
        class RR_Resource["RecordResource"] {
            +create()
            +read()
            +search()
            +update()
            +delete()
        }
        class RR_Config["RecordServiceConfig"] {
            +record_cls
            +schema
            +permission_policy_cls
            +components
            +search
        }
    }

    namespace invenio_drafts_resources {
        class DR_Service["RecordService"] {
            +create() draft
            +read_draft()
            +update_draft()
            +delete_draft()
            +edit()
            +publish()
            +new_version()
            +search_drafts()
        }
        class DR_Resource["RecordResource"] {
            +read_draft()
            +update_draft()
            +delete_draft()
            +edit()
            +publish()
            +new_version()
        }
        class DR_Config["RecordServiceConfig"] {
            +draft_cls
            +search_drafts
            +search_versions
        }
    }

    namespace invenio_rdm_records {
        class RDM_Service["RDMRecordService"] {
            +read() deleted check
            +delete_record()
            +request_deletion()
            +restore_record()
            +lift_embargo()
        }
        class RDM_Resource["RDMRecordResource"] {
            +delete_record()
            +restore_record()
            +request_deletion()
        }
        class RDM_Config["RDMRecordServiceConfig"]
    }

    RR_Service <|-- DR_Service
    DR_Service <|-- RDM_Service
    RR_Resource <|-- DR_Resource
    DR_Resource <|-- RDM_Resource
    RR_Config <|-- DR_Config
    DR_Config <|-- RDM_Config

    RDM_Resource --> RDM_Service : calls
    RDM_Service --> RDM_Config : configured by
```

The class names are in full as `<package>.<module path>.<class>`:

| Short name | Full path |
|---|---|
| `RecordService` | `invenio_records_resources.services.records.service.RecordService`, `invenio_drafts_resources.services.records.service.RecordService` |
| `RecordResource` | `invenio_records_resources.resources.records.resource.RecordResource`, `invenio_drafts_resources.resources.records.resource.RecordResource` |
| `RecordServiceConfig` | `invenio_records_resources.services.records.config.RecordServiceConfig`, `invenio_drafts_resources.services.records.config.RecordServiceConfig` |
| `RDMRecordService` | `invenio_rdm_records.services.services.RDMRecordService` |
| `RDMRecordResource` | `invenio_rdm_records.resources.resources.RDMRecordResource` |
| `RDMRecordServiceConfig` | `invenio_rdm_records.services.config.RDMRecordServiceConfig` |

The `calls` and `configured by` arrows are drawn for the RDM level, the one you use at runtime. The same relation holds at the lower levels: a resource calls the service of its level, and the service is configured by the config of its level.

Methods shown are the ones that matter for this document. `RDMRecordService` has more (quotas, revisions, purge, ...).

### 3.3 Published records

What the **published record** (`RDMRecord`, `SolsetRecord`) needs from the service and the resource.

| Operation | Resource route (solset) | Resource method | Service method | Defined in |
|---|---|---|---|---|
| Search | `GET /api/solset` | `search` | `search` | `invenio_records_resources`, overridden in `invenio_rdm_records` |
| Read | `GET /api/solset/ID` | `read` | `read` | `invenio_records_resources`, overridden in `invenio_rdm_records` to handle deleted records |
| Update | `PUT /api/solset/ID` | `update` | `update` | raises `NotImplementedError` in `invenio_drafts_resources`: change the draft instead |
| Delete (hard) | `DELETE /api/solset/ID` | `delete` | `delete` | `invenio_records_resources`. Not the RDM way to delete, see below |
| Delete (soft, tombstone) | `DELETE /api/solset/ID/delete` | `delete_record` | `delete_record` | `invenio_rdm_records` |
| Request deletion | `POST /api/solset/ID/request-deletion` | `request_deletion` | `request_deletion` | `invenio_rdm_records` |
| Restore | `POST /api/solset/ID/restore` | `restore_record` | `restore_record` | `invenio_rdm_records` |

There is no create for a published record. A record only appears when a draft is published.

I did not check whether the RDM permission policy allows the plain `DELETE /api/solset/ID` route, so I can't say whether it is usable on solset. The sequence diagrams are in section 4.1.

### 3.4 Drafts

What the **draft** (`RDMDraft`, `SolsetDraft`) needs. All of this is added by `invenio_drafts_resources`, so the resource does handle drafts.

| Operation | Resource route (solset) | Resource method | Service method |
|---|---|---|---|
| Create | `POST /api/solset` | `create` | `create` (the drafts service overrides it to create a draft) |
| Read | `GET /api/solset/ID/draft` | `read_draft` | `read_draft` |
| Open for edit | `POST /api/solset/ID/draft` | `edit` | `edit` |
| Update | `PUT /api/solset/ID/draft` | `update_draft` | `update_draft` |
| Delete | `DELETE /api/solset/ID/draft` | `delete_draft` | `delete_draft` |
| Publish | `POST /api/solset/ID/draft/actions/publish` | `publish` | `publish` |
| New version | `POST /api/solset/ID/versions` | `new_version` | `new_version` |
| List versions | `GET /api/solset/ID/versions` | `search_versions` | `search_versions` |
| Import files from previous version | `POST /api/solset/ID/draft/actions/files-import` | `import_files` | `import_files` |
| Search own records and drafts | a route under the `user` prefix (`user-prefix` in the routes config) | `search_user_records` | `search_drafts` |

The base package's `create` would make a published record. The drafts service overrides it so the same `POST /api/solset` makes a **draft**. That is why the published-record table above has no create.

`invenio_rdm_records` overrides `read_draft`, `update_draft` and `publish` to add RDM rules, for example that a public record cannot be made restricted after the grace period.

Sequence diagrams for these are in section 4 and section 4.1.

### 3.5 Config and components

- **Config** (`RecordServiceConfig`) tells the service which classes to use (`record_cls`, `draft_cls`), which marshmallow schema to load, which `PermissionPolicy` to ask, and which components to run. The same three-level chain exists for the resource config (`RecordResourceConfig`), which holds the routes.
- **Components** are where most behaviour lives. For each operation the service calls the method of the same name on every component (metadata, access, files, PIDs, workflow, ...). Their order is set in the service config.

## 4. What happens on a request

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Resource
    participant S as Service
    participant U as UnitOfWork
    participant D as Record / Draft
    participant DB as PostgreSQL
    participant OS as OpenSearch

    Note over C,OS: Create a draft
    C->>R: POST /api/solset
    R->>S: create(identity, data)
    Note right of S: @unit_of_work creates the UoW
    S->>S: check permission, schema.load(data)
    S->>D: draft_cls.create({})
    S->>S: run_components("create")
    S->>U: register(RecordCommitOp(draft))
    U->>D: commit() (on_register)
    D->>DB: INSERT draft row, not yet committed
    S-->>R: result item
    Note right of S: leaving the method calls uow.commit()
    U->>DB: COMMIT
    U->>OS: index draft (on_commit)
    R-->>C: 201 + JSON

    Note over C,OS: Publish
    C->>R: POST /api/solset/ID/draft/actions/publish
    R->>S: publish(identity, id)
    S->>D: draft_cls.pid.resolve(id)
    S->>S: check permission, validate draft strictly
    S->>D: record_cls.publish(draft)
    D->>DB: create record row, same UUID, not yet committed
    S->>S: run_components("publish")
    S->>U: register(RecordCommitOp(record))
    U->>D: record.commit() (on_register)
    S->>U: register(RecordDeleteOp(draft))
    U->>D: draft.delete() (on_register, soft delete)
    S-->>R: result item
    Note right of S: leaving the method calls uow.commit()
    U->>DB: COMMIT
    U->>OS: index record (on_commit)
    U->>OS: delete draft from index (on_commit)
    R-->>C: 202 + JSON

    Note over C,OS: Read one record
    C->>R: GET /api/solset/ID
    R->>S: read(identity, id)
    S->>D: record_cls.pid.resolve(id)
    D->>DB: SELECT PID, then record by UUID
    S->>S: check permission, run read components
    S->>S: result_item, dumped with schema + links on to_dict()
    R-->>C: 200 + JSON

    Note over C,OS: Search
    C->>R: GET /api/solset?q=...
    R->>S: search(identity, params)
    S->>OS: query
    OS-->>S: hits
    S->>S: hits loaded with record_cls.loads(), dumped with schema
    R-->>C: 200 + JSON
```

The service never writes to Postgres or OpenSearch itself. It **registers operations** on a unit of work (`invenio_db/uow.py`, `UnitOfWork.register`):

- `register()` calls `op.on_register()` immediately. `RecordCommitOp` calls `record.commit()` here, and `RecordDeleteOp` calls `record.delete()`. These only flush into the open transaction.
- When the `@unit_of_work()` method returns, `uow.commit()` runs `db.session.commit()`, then every op's `on_commit()`. This is where `RecordCommitOp` indexes into OpenSearch and `RecordDeleteOp` removes from the index.

The order is database first, then search, so a failed transaction never reaches the index. The classes are in `invenio_records_resources/services/uow.py`.

### 4.1 CRUD of a published record

A published record (`RDMRecord`, so `SolsetRecord`) is **not** changed directly. Create and update go through a draft, and "delete" has two meanings: delete a draft, or soft delete a published record. The routes and service methods for every operation are listed in sections 3.3 (published records) and 3.4 (drafts). The diagrams below show what happens inside them.

Participants in all diagrams: `R` is the resource (`SolsetRecordResource`), `S` the service (`SolsetRecordService`), `U` the unit of work, `Dr` a draft (`SolsetDraft`), `Rec` a published record (`SolsetRecord`). Leaving a `@unit_of_work()` method always runs `uow.commit()`, as in section 4.

#### Create

Create is the "Create a draft" followed by the "Publish" flow in the diagram of section 4. The record row is created at publish, with the same UUID as the draft.

#### Read

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Resource
    participant S as Service
    participant Rec as SolsetRecord
    participant DB as PostgreSQL

    C->>R: GET /api/solset/ID
    R->>S: read(identity, id)
    S->>Rec: record_cls.pid.resolve(id)
    Rec->>DB: SELECT PID, then record row by UUID
    S->>S: require_permission("read")
    S->>S: run_components("read")
    alt record is soft deleted
        S-->>R: RecordDeletedException (tombstone, 410)
        R-->>C: 410 + tombstone
    else normal
        S->>S: result_item, to_dict() applies schema + links
        S-->>R: result item
        R-->>C: 200 + JSON
    end
```

Read does not use the unit of work, it only reads. The RDM service (`RDMRecordService.read`) adds the check on `deletion_status`. A user with `read_deleted` permission can read a deleted record with `include_deleted`. Reading the draft (`GET /api/solset/ID/draft`, `read_draft`) is the same flow with `draft_cls` and the `read_draft` permission.

#### Update

Three steps: open a draft, change the draft, publish it.

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Resource
    participant S as Service
    participant U as UnitOfWork
    participant Rec as SolsetRecord
    participant Dr as SolsetDraft
    participant DB as PostgreSQL
    participant OS as OpenSearch

    Note over C,OS: 1. Edit: open a draft of a published record
    C->>R: POST /api/solset/ID/draft
    R->>S: edit(identity, id)
    alt draft already exists
        S->>Dr: draft_cls.pid.resolve(id)
        S->>S: require_permission("edit")
        S-->>R: existing draft
    else no draft yet
        S->>Rec: record_cls.pid.resolve(id)
        S->>S: require_permission("edit")
        S->>Dr: draft_cls.edit(record)
        Dr->>DB: draft row, same UUID, data copied from record, not yet committed
        S->>S: run_components("edit")
        S->>U: register(RecordCommitOp(draft))
        S->>U: register(RecordIndexOp(record))
        Note right of S: reindex the record because computed values depend on having a draft
        U->>DB: COMMIT
        U->>OS: index draft
        U->>OS: reindex record
    end
    R-->>C: 201 + draft JSON

    Note over C,OS: 2. Update the draft (as many times as needed)
    C->>R: PUT /api/solset/ID/draft + JSON
    R->>S: update_draft(identity, id, data, revision_id)
    S->>Dr: draft_cls.pid.resolve(id)
    S->>S: RDM check: public record cannot become restricted after grace period
    S->>S: check_revision_id, require_permission("update_draft")
    S->>S: schema.load(data), raise_errors=False
    Note right of S: a draft may be invalid, errors are only reported
    S->>S: run_components("update_draft")
    S->>U: register(RecordCommitOp(draft))
    U->>Dr: draft.commit() (on_register)
    Dr->>DB: UPDATE draft row, not yet committed
    U->>DB: COMMIT
    U->>OS: index draft
    R-->>C: 200 + JSON (with errors, if any)

    Note over C,OS: 3. Publish: the draft overwrites the record
    C->>R: POST /api/solset/ID/draft/actions/publish
    R->>S: publish(identity, id)
    S->>Dr: draft_cls.pid.resolve(id)
    S->>S: require_permission("publish"), strict validation
    S->>Rec: record_cls.publish(draft)
    Rec->>DB: UPDATE record row (same UUID), version_id + 1, not yet committed
    S->>S: run_components("publish")
    S->>U: register(RecordCommitOp(record))
    S->>U: register(RecordDeleteOp(draft, force=False))
    U->>DB: COMMIT
    U->>OS: index record
    U->>OS: delete draft from index
    R-->>C: 202 + record JSON
```

Notes:
- In step 1 the draft gets the **same UUID and PID** as the record. That is how `publish` finds the record to overwrite.
- In step 3 the draft is soft deleted (`force=False`) so the `version_id` counter survives, for optimistic concurrency.
- A new **version** (`POST /api/solset/ID/versions`, `new_version`) is a separate flow: it creates a new draft with a new PID under the same parent, and does not touch the existing record until publish.
- `revision_id` (the `If-Match` header) protects against two clients overwriting each other. `check_revision_id` rejects the request if the stored revision differs.

#### Delete a draft

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Resource
    participant S as Service
    participant U as UnitOfWork
    participant Dr as SolsetDraft
    participant Rec as SolsetRecord
    participant DB as PostgreSQL
    participant OS as OpenSearch

    C->>R: DELETE /api/solset/ID/draft
    R->>S: delete_draft(identity, id, revision_id)
    S->>Dr: draft_cls.pid.resolve(id)
    S->>S: check_revision_id, require_permission("delete_draft")
    S->>Rec: record_cls.get_record(draft.id)
    alt no published record exists (force = True)
        S->>S: run_components("delete_draft", force=True)
        S->>U: register(RecordDeleteOp(draft, force=True))
        U->>Dr: draft.delete(force=True) (on_register)
        Dr->>DB: DELETE draft row, parent deleted too if it was the only draft
        S->>S: reindex latest version of the parent, if any
    else a published record exists (force = False)
        S->>S: run_components("delete_draft", force=False)
        S->>U: register(RecordDeleteOp(draft, force=False))
        U->>Dr: draft.delete() (on_register)
        Dr->>DB: soft delete draft row
        S->>U: register(RecordIndexOp(record))
        Note right of S: reindex the record, "has a draft" is now false
    end
    U->>DB: COMMIT
    U->>OS: delete draft from index (index refreshed at once)
    R-->>C: 204 No Content
```

The record is untouched: deleting the draft of a published record only throws away the unpublished changes.

#### Delete a published record

RDM never removes a published record from the database. It marks it as deleted and keeps a **tombstone** (reason, who, when), so the PID keeps resolving and shows "deleted" with HTTP 410.

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Resource
    participant S as Service
    participant U as UnitOfWork
    participant Rec as SolsetRecord
    participant DB as PostgreSQL
    participant OS as OpenSearch

    C->>R: DELETE /api/solset/ID/delete + tombstone JSON
    R->>S: delete_record(identity, id, data, revision_id)
    S->>Rec: record_cls.pid.resolve(id)
    S->>S: require_permission("delete"), check_revision_id
    S->>S: error if deletion_status is already deleted
    S->>S: schema_tombstone.load(data)
    S->>S: run_components("delete_record")
    Note right of S: components set deletion_status and the tombstone on the record
    opt record was the latest version
        S->>Rec: next_latest_published_record_by_parent(parent)
        S->>Rec: previous version.versions.set_latest()
    end
    S->>U: register(RecordCommitOp(record))
    S->>U: register(RecordIndexDeleteOp(draft)) if a draft exists
    S->>U: register(RecordCommitOp(new latest record)) if any
    U->>Rec: record.commit() (on_register)
    Rec->>DB: UPDATE record row, not yet committed
    U->>DB: COMMIT
    U->>OS: reindex record (now marked deleted)
    U->>OS: remove draft from index
    R-->>C: 204 No Content
```

Users normally do not call this URL. They call `POST /api/solset/ID/request-deletion`, which creates a `RecordDeletion` request (`invenio_rdm_records/requests/record_deletion.py`). When the deletion policy allows immediate deletion, or a moderator accepts the request, the request action calls `delete_record` for them. `POST /api/solset/ID/restore` (`restore_record`) reverses it.

For solset, the permission checks above are decided by the workflow policies from `invenio.cfg`, so who may call each step depends on the record's workflow state. I did not trace that part.

## 5. The same thing for solset

`model("solset", ...)` in `models/solset/model.py` builds the classes with `type()`. Your classes sit on top of the RDM ones:

| RDM class | solset class (attribute `solset_model.X` → class name) |
|---|---|
| `RDMRecord` | `Record` → `SolsetRecord` |
| `RDMDraft` | `Draft` → `SolsetDraft` |
| `RDMRecordMetadata` (not inherited, separate table) | `RecordMetadata` → `SolsetRecordMetadata`, table `solset_metadata` |
| `RDMDraftMetadata` (not inherited, separate table) | `DraftMetadata` → `SolsetDraftMetadata`, table `solset_draft_metadata` |
| `RDMRecordService` | `RecordService` → `SolsetRecordService` |
| `RDMRecordServiceConfig` | `RecordServiceConfig` → `SolsetRecordServiceConfig` |
| `RDMRecordResource` | `RecordResource` → `SolsetRecordResource` |

The generated classes report `__module__` as `runtime_models_solset`, not `models.solset`.

To see any generated class:

```python
# .venv/bin/invenio shell
from models.solset import solset_model as m

for cls in m.Record.__mro__:
    print(cls.__module__, cls.__name__)
```

## 6. The Invenio modules

The packages form a stack. Each one adds a layer on top of the one below and subclasses its classes. The names in the class diagrams above come from these packages.

```mermaid
flowchart BT
    records[invenio_records] --> rr[invenio_records_resources]
    rr --> dr[invenio_drafts_resources]
    dr --> rdm[invenio_rdm_records]
    rdm --> oarepo[oarepo_model]
    oarepo --> solset[models/solset]
```

| Module | What is inside | What it does |
|---|---|---|
| `invenio_records` | `api.py` (`RecordBase`, `Record`), `models.py` (`RecordMetadataBase`), `systemfields/`, `dumpers/` | The lowest layer. A record is a `dict` stored as JSON in one table row, with versioning. Defines the **system field** mechanism and **dumpers** (record to the JSON that goes to the search index and back). It knows nothing about HTTP, permissions or PIDs. |
| `invenio_pidstore` | `models.py` (`PersistentIdentifier`), `providers/`, `minters.py`, `fetchers.py`, `resolver.py` | Persistent identifiers. Stores the mapping `pid value -> record UUID` and its status (new, registered, deleted). The `pid` system field uses it to resolve a URL id to a record. |
| `invenio_db` | `shared.py` (`db`), `uow.py` (`UnitOfWork`) | SQLAlchemy setup, Alembic migrations and the **unit of work**: collects operations and commits them together (see section 4). |
| `invenio_indexer`, `invenio_search` | `api.py` (`RecordIndexer`), `engine.py` | Talk to OpenSearch. They create indices and mappings, and index, bulk-index and delete documents. The service calls them through the unit of work. |
| `invenio_access`, `invenio_records_permissions` | `permissions.py`, `generators` | Identity, needs and roles. A `PermissionPolicy` is built from **generators**, each returning the needs allowed to do an action. This is what the service asks "can this identity do X". |
| `invenio_files_rest` | `models.py` (`Bucket`, `ObjectVersion`, `FileInstance`), `storage/` | Low-level file storage: buckets, file versions, and storage backends (local disk, S3/MinIO). Record files are rows here. |
| `invenio_records_resources` | `records/api.py` (`Record`, `FileRecord`), `services/records/` (`RecordService`, `RecordServiceConfig`, `components/`, `schema.py`, `results.py`), `resources/records/` (`RecordResource`), `services/uow.py` | Adds the **service and resource layers**. `Record` gets the system fields and the PID field. The service does permission check, schema load, components, persistence, indexing and result serialization. The resource maps HTTP routes to service methods. Also holds the unit-of-work operations (`RecordCommitOp`, `RecordDeleteOp`, ...). |
| `invenio_drafts_resources` | `records/api.py` (`Record`, `Draft`, `ParentRecord`), `records/models.py` (`DraftMetadataBase`), `services/records/service.py` | Adds **drafts and versioning**. A `Draft` lives in its own table and index. Adds `edit`, `publish`, `new_version`, and the `parent` and `versions` fields that tie versions of one work together. |
| `invenio_rdm_records` | `records/api.py` (`RDMRecord`, `RDMDraft`, `RDMParent`, `CommonFieldsMixin`), `records/models.py`, `services/services.py`, `services/components/`, `resources/resources.py` | The **RDM product**: concrete record, draft and parent classes, DOIs, access (embargo, restricted), files, review, secret links, OAI-PMH, the RDM components and the REST API. |
| `invenio_vocabularies` | `records/`, `services/`, `contrib/` | Controlled lists (subjects, languages, and here the observatories and instruments). Vocabulary items are themselves records, referenced from other records through `relations`. |
| `invenio_communities` | `communities/`, `members/`, `records/` | Communities, memberships and roles. A record belongs to a community through its parent (`RDMParent.communities`). |
| `invenio_requests` | `records/`, `services/`, `customizations/` | Requests such as "review this draft" or "accept into community". Workflows are built on them. |
| `oarepo_model` | `api.py` (`model()`), `builder.py`, `presets/`, `datatypes/` | OARepo layer, not part of upstream Invenio. Builds the classes (record, draft, models, service, config, resource, mapping, schema) from presets and `metadata.yaml` using `type()`. This is why solset classes do not exist in a `.py` file. |

How they meet in one `create` call on solset:

1. `SolsetRecordResource` parses the request. The code is inherited from `RecordResource` (`invenio_records_resources`) through `RDMRecordResource` (`invenio_rdm_records`).
2. `SolsetRecordService` (`invenio_drafts_resources` and `invenio_rdm_records`) checks the `PermissionPolicy` (`invenio_access`), loads the schema, runs the components.
3. `SolsetDraft` (built on `Draft` from `invenio_drafts_resources` and the RDM fields from `invenio_rdm_records`) creates the row in `SolsetDraftMetadata`, a `RecordMetadataBase` subclass (`invenio_records`), and the PID through `invenio_pidstore`.
4. The `UnitOfWork` (`invenio_db`) commits PostgreSQL, then `invenio_indexer` writes to OpenSearch (`invenio_search`).

## 7. Reading order

All paths are under `.venv/lib/python3.14/site-packages/`.

1. `invenio_records/api.py`: `Record.create`, `get_record`, `commit`
2. `invenio_records/models.py`: the table columns
3. `invenio_records/systemfields/base.py`: how system fields work
4. `invenio_records_resources/services/records/service.py`: `create`, `read`, `search`
5. `invenio_drafts_resources/services/records/service.py`: `publish`, `edit`, `new_version`
6. `invenio_drafts_resources/records/api.py`: what `publish` does to the data
7. `invenio_rdm_records/records/api.py`: the RDM fields
8. `invenio_db/uow.py` and `invenio_records_resources/services/uow.py`: commit and indexing order

A good first exercise: set a `breakpoint()` in `read()` in step 4, request one solset record and step through it. Edits in `.venv` are lost on reinstall, so remove them afterwards.
