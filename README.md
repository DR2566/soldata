# Soldata

A data repository for solar observations from ASU CAS, at daily granularity: one record (**Solset**) holds the
observations of one day, and each image in it is a **Snapshot**. Soldata is built on InvenioRDM with the CESNET
OARepo / NRP stack.

## Requirements

- Docker with Docker Compose
- [`uv`](https://github.com/astral-sh/uv) and Python 3.14
- Node.js and `pnpm`

All commands go through `./run.sh`. On its first run it installs `oarepo-cli` into `.tools/venv`. OARepo packages
come from the CESNET GitLab package index, which `run.sh` configures for you.

## Install and initialize

```bash
# 1. generate the sample records (app_data/solset.jsonl is not in git)
./butler.sh fixture generate -r 100 -s 100

# 2. install, create the services and database, load vocabularies and records
./run.sh reset          # asks for "yes"

# 3. start the services and the development server
./run.sh run            # https://127.0.0.1:5000
```

Generate the records **before** `reset`, because the setup loads `app_data/solset.jsonl` if it exists.

`reset` is also the way to initialize a fresh clone. Be aware of what it does:

- **It wipes all data** of the local instance.
- It removes `.venv`, `uv.lock` and `.invenio.private`, cleans the `uv` cache, and reinstalls. `uv.lock` is tracked
  in git, so check `git diff uv.lock` afterwards.
- It creates the administrator `user@demo.org` with the password `123456` (local development only).

To install the Python and JavaScript packages without touching data, use `./run.sh install`.

Local ports and credentials are in the `variables` file.

## Fixtures

### Vocabularies

`app_data/vocabularies.yaml` registers the two Soldata vocabularies, `observatories` and `instruments`
(files in `app_data/vocabularies/`, IDs in the `spase://` form). The general vocabularies (resource types, languages,
licenses and so on) come from the `ccmm-invenio` package.

### Butler

`butler` is a small CLI in the `butler/` package. After `./run.sh install` it is available as `.venv/bin/butler`;
`./butler.sh` works even before that.

```bash
butler fixture generate -r <records> -s <snapshots per record>   # write app_data/solset.jsonl
butler fixture rebuild                                           # delete all solset records, load the fixture, wait for indexing
butler fixture rebuild -r 100 -s 100                             # generate a new fixture first
butler fixture rebuild --dry-run                                 # only count the existing records
butler bench                                                     # read benchmark, default sizes, cached ones skipped
butler bench -r 1000 -s 1000                                     # measure (and refresh the cache for) this combination
butler bench -r 1000 -s 500,1000,2000                            # several snapshots lengths for one records count
```

`fixture generate` options: `-o/--output` (default `app_data/solset.jsonl`, the only file that is loaded),
`--seed` (default `42`), `--vocab-as-string` (observatory and instrument as strings instead of `{"id": ...}`).
Enum and vocabulary values are spread evenly over the records, and a summary is written to `generator_report.txt`
next to the output. The observatory and instrument IDs are listed in `butler/generator.py` and must match
`app_data/vocabularies/*.yaml`.

`fixture rebuild` needs the services running (`./run.sh run` in another terminal), **deletes all solset records**
including drafts, and needs a Celery worker for indexing. If records are missing after `reset`, run it once the
server is up.

`bench` starts `./run.sh run` itself unless a server already answers (`--no-server` forbids starting one). It
measures `GET /api/solset/<pid>` and caches results per (records, snapshots). Every records count has its own folder,
`butler/data/bench/<records>/`, holding the CSVs, `summary.md` and the HTML charts (`fetch_times.html`,
`load_times.html`) with snapshots lengths in ascending order. Before generating, `bench` and `fixture rebuild -r -s` check what is loaded (record count, snapshots length of the middle record, index count); if it already matches, generate + load are skipped (`--force` overrides). `-r` is a single number; `-s` is a number or a comma-separated list, and the named lengths are measured again; `--no-charts` skips the charts and `butler bench charts [-r N] [--show]` rebuilds them from the cache.
Charts need pandas and plotly (in the `dev` extra).

A change of a field type in the model (`models/solset/metadata.yaml`) changes the search index mapping, which needs
`./run.sh reset`.

## Metadata model

The record metadata has two parts:

- **CCMM**, from the `ccmm_preset_1_1_0` preset of
  [`ccmm-invenio`](https://github.com/NRP-CZ/ccmm-invenio/blob/main/src/ccmm_invenio/models/1.1.0-2026-01-29/ccmm-invenio.yaml)
  (type `CCMMDataset`). It reuses the InvenioRDM fields where they exist.
- **Soldata**, from [`models/solset/metadata.yaml`](models/solset/metadata.yaml): `spase`, `snapshots`,
  `preview_movie`, `file_count` and `total_size`.

The preset merges both into one `metadata` object. In the class diagram this is `Solset` inheriting from
`CCMMDataset`.

### Class diagram

The Visual Paradigm project [`docs/solset_class_diagram_v3.vpp`](docs/solset_class_diagram_v3.vpp) contains the class
diagram of the data model (*Soldata data model*) and the use case diagram. It is maintained by hand: update it when
the model changes.

## Field mapping to the proposed schema

The working document with the daily record schema proposes field names that differ from the implemented ones.
The tables map each proposed field to its counterpart here.

### CCMM part

| Proposed | In Soldata (`metadata.` unless noted) | Difference |
|---|---|---|
| `identifier.ark` | `identifiers[]` with `scheme: ark` | a list of identifiers; ARKs are not assigned automatically |
| `title` | `title` | required |
| `qualified_attribution[].attributed_agent.person.name` | `creators[].person_or_org.name`, `contributors[]...` | `type: personal` |
| `...person.identifier.orcid` | `creators[].person_or_org.identifiers[]` with `scheme: orcid` | |
| `...organization.name` | `creators[].person_or_org.name` | `type: organizational` |
| `qualified_attribution[].role.iri`, `.label` | `creators[].role`, `contributors[].role` | vocabulary `contributorsroles` (`creator`, `publisher`, `datamanager`); the publisher name also has its own field `publisher` |
| `publication_year` | `publication_date` | a date, required; the year is derived from it |
| `time_reference[].type` | `dates[].type` | vocabulary `datetypes` (`collected`, `created`) |
| `time_reference[].start`, `.end` | `dates[].date` | one interval, `start/end` |
| `time_reference[].date` | `dates[].date` | a single date |
| `access_rights.iri` | record `access` settings, outside `metadata` | public or restricted, not an IRI |
| `license` | `rights[]` | vocabulary `licenses`, e.g. `cc-by-4.0` |
| `subject[].id`, `.scheme` | `subjects[]` | vocabulary `subjects`, e.g. `ford:10308` (the scheme is part of the entry) |
| `description` | `description` | a plain string |
| `relation[].related_resource.iri` | `related_resources[].iri` | |
| `relation[].relation_type.iri`, `.label` | `related_resources[].relation_type` | vocabulary `relationtypes` (`ispartof`, `isdescribedby`) |
| `conforms_to` | `metadata_identifications[].conforms_to_standards[]` | meant for the metadata record of harvested datasets |

`resource_type` and `creators` are required by the implemented schema.

### SPASE part

| Proposed | In Soldata (`metadata.spase.`) | Difference |
|---|---|---|
| `ObservatoryID` (IRI) | `Observatory` | vocabulary `observatories`, the ID is the SPASE identifier |
| `InstrumentID` (IRI) | `Instrument` | vocabulary `instruments` |
| `InstrumentType` | `Instrument` → `props.type` | a property of the instrument, not a record field |
| `MeasurementType` | `MeasurementType` | enum `ImageIntensity`, `Spectrum` |
| `PhenomenonType` | `PhenomenonType` | enum `SolarFlare`, `ActiveRegion` |
| `ProviderProcessingLevel` (free text) | `ProviderProcessingLevel` | enum `Level 0`, `Level 1`, `Level 2` |
| `Keyword` (free text) | `Keyword` | enum `Full Disc`, `Detail` (the proposal writes `Full disc`) |
| `Wave` | `Parameter.Wave` | one level deeper |
| `Wave.WaveQuantity` | `Parameter.Wave.WaveQuantity` | `Wavelength` or `Frequency`, selects the variant |
| `Wave.WavelengthRange.Low`, `.High`, `.Units` | `Parameter.Wave.WavelengthRange.*` | `double`; units `nm`, `Angstrom` |
| `Wave.FrequencyRange.Low`, `.High`, `.Units` | `Parameter.Wave.FrequencyRange.*` | `double`; units `MHz`, `GHz` |
| `StartDate`, `StopDate` | `StartDate`, `StopDate` | |

### Technical fields

| Proposed | In Soldata (`metadata.`) | Difference |
|---|---|---|
| `file_count` | `file_count` | |
| `total_size` | `total_size` | bytes |
| `snapshots[]` | `snapshots[]` | nested objects |
| `snapshots[].datetime` | `snapshots[].datetime` | |
| `snapshots[].data_url` (IRI) | `snapshots[].data_url` | URL |
| `snapshots[].preview_url` (IRI or `null`) | `snapshots[].preview_url` | omit the field when there is no preview |
| `snapshots[].fov` `[[X1,Y1],[X2,Y2]]` | `snapshots[].field_of_view` | `{bottom_left: {x, y}, top_right: {x, y}}`, floats in arcsec |
| not proposed | `preview_movie` | URL of a preview video |
