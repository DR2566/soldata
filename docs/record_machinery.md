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

```mermaid
classDiagram
    direction TB

    class dict
    class RecordBase {
        +model_cls
        +dumps()
        +loads(data)
    }
    class Record {
        +create(data)
        +get_record(id)
        +get_records(ids)
        +commit()
        +delete()
    }
    class ResourcesRecord["records_resources.Record"] {
        +metadata
        +dumper
    }
    class DraftsRecord["drafts_resources.Record"] {
        +pid
        +parent
        +versions
        +publish(draft)
    }
    class DraftsDraft["drafts_resources.Draft"] {
        +fork_version_id
        +expires_at
        +new_version(record)
        +edit(record)
    }
    class CommonFieldsMixin {
        +access
        +pids
        +custom_fields
        +relations
        +bucket
        +review
    }
    class RDMRecord {
        +index
        +files
        +media_files
        +deletion_status
        +tombstone
        +stats
    }
    class RDMDraft {
        +index
        +files
        +media_files
    }
    class RDMParent {
        +access
        +communities
        +pids
    }

    dict <|-- RecordBase
    RecordBase <|-- Record
    Record <|-- ResourcesRecord
    ResourcesRecord <|-- DraftsRecord
    DraftsRecord <|-- DraftsDraft
    DraftsRecord <|-- RDMRecord
    DraftsDraft <|-- RDMDraft
    CommonFieldsMixin <|-- RDMRecord
    CommonFieldsMixin <|-- RDMDraft
    RDMRecord --> RDMParent : parent
    RDMDraft --> RDMParent : parent

    class RecordMetadataBase {
        +id UUID
        +json JSONB
        +version_id
        +created
        +updated
    }
    class RDMRecordMetadata {
        rdm_records_metadata
        +parent_id
        +index
        +bucket_id
        +deletion_status
    }
    class RDMDraftMetadata {
        rdm_drafts_metadata
        +parent_id
        +fork_version_id
        +expires_at
    }
    class RDMParentMetadata {
        rdm_parents_metadata
    }

    RecordMetadataBase <|-- RDMRecordMetadata
    RecordMetadataBase <|-- RDMDraftMetadata
    RecordMetadataBase <|-- RDMParentMetadata
    RDMRecord --> RDMRecordMetadata : model_cls
    RDMDraft --> RDMDraftMetadata : model_cls
    RDMParent --> RDMParentMetadata : model_cls
```

`RDMDraftMetadata` actually inherits from `DraftMetadataBase`, a subclass of `RecordMetadataBase`.

### System fields

`pid`, `access`, `files`, `parent` and the others are **system fields**: Python descriptors declared on the class. Each one turns part of the JSON or a table column into an object, and can hook into the record's life cycle (`post_create`, `pre_commit`, `pre_dump`, `post_load`, ...).

```python
record["metadata"]["title"]   # plain dict access to the JSON
record.access.protection      # system field: an object built from record["access"]
record.parent                 # system field: loaded through the parent_id column
```

## 3. Service and resource layer

```mermaid
classDiagram
    direction TB

    class ResourcesService["records_resources.RecordService"] {
        +create()
        +read()
        +search()
        +update()
        +delete()
    }
    class DraftsService["drafts_resources.RecordService"] {
        +read_draft()
        +update_draft()
        +edit()
        +publish()
        +new_version()
    }
    class RDMRecordService {
        +delete_record()
        +restore_record()
        +lift_embargo()
    }
    class RecordServiceConfig {
        +record_cls
        +draft_cls
        +schema
        +permission_policy_cls
        +components
        +search
    }
    class ServiceComponent {
        +create()
        +update_draft()
        +publish()
    }
    class RecordResource {
        +create_url_rules()
        +read()
        +search()
        +create()
    }
    class RDMRecordResource

    ResourcesService <|-- DraftsService
    DraftsService <|-- RDMRecordService
    RecordResource <|-- RDMRecordResource
    RDMRecordResource --> RDMRecordService : calls
    RDMRecordService --> RecordServiceConfig : configured by
    RDMRecordService o-- "many" ServiceComponent : run_components
```

**Components** are where most behaviour lives. For each operation the service calls the method of the same name on every component (metadata, access, files, PIDs, workflow, ...).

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

## 5. The same thing for solset

`model("solset", ...)` in `models/solset/model.py` builds the classes with `type()`. Your classes sit on top of the RDM ones:

| RDM class | solset class (`solset_model.X`) |
|---|---|
| `RDMRecord` | `Record` |
| `RDMDraft` | `Draft` |
| `RDMRecordMetadata` (not inherited, separate table) | `RecordMetadata`, table `solset_metadata` |
| `RDMRecordService` | `RecordService` |
| `RDMRecordServiceConfig` | `RecordServiceConfig` |
| `RDMRecordResource` | `RecordResource` |

To see any generated class:

```python
# .venv/bin/invenio shell
from models.solset import solset_model as m

for cls in m.Record.__mro__:
    print(cls.__module__, cls.__name__)
```

## 6. Reading order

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
