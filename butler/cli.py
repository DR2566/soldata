"""`butler` command line interface."""
import click

from butler import log
from butler.config import (DEFAULT_RECORDS, DEFAULT_SIZES, DEFAULT_TRIES, FIXTURE, INDEX_TIMEOUT)


@click.group()
def main():
    """Development helpers for soldata: fixtures and benchmarks."""


# ---------------------------------------------------------------------------
# butler fixture ...
# ---------------------------------------------------------------------------

@main.group()
def fixture():
    """Generate solset fixtures and reload them into the repository."""


@fixture.command()
@click.option("-r", "--records", type=click.IntRange(min=1), required=True, help="number of records")
@click.option("-s", "--snapshots", type=click.IntRange(min=0), required=True,
              help="number of snapshots in each record")
@click.option("-o", "--output", type=click.Path(dir_okay=False), default=str(FIXTURE),
              show_default=True, help="output .jsonl file")
@click.option("--seed", type=int, default=42, show_default=True, help="random seed")
@click.option("--vocab-as-string", is_flag=True,
              help='write Observatory/Instrument as plain strings instead of {"id": ...}')
def generate(records, snapshots, output, seed, vocab_as_string):
    """Generate a fixture file (no running services needed)."""
    from butler import generator

    log.step(f"generating {records} records x {snapshots} snapshots -> {output}")
    generator.generate(records, snapshots, output, seed, vocab_as_string)


@fixture.command()
@click.option("-r", "--records", type=click.IntRange(min=1), help="generate a new fixture first")
@click.option("-s", "--snapshots", type=click.IntRange(min=0), help="snapshots per record of the new fixture")
@click.option("--seed", type=int, default=42, show_default=True, help="seed of the new fixture")
@click.option("--force", is_flag=True, help="reload even if -r/-s match what is already loaded")
@click.option("--dry-run", is_flag=True, help="only count the existing records")
@click.option("--no-verify", is_flag=True, help="do not wait for indexing")
@click.option("--timeout", type=int, default=INDEX_TIMEOUT, show_default=True,
              help="seconds to wait for indexing")
def rebuild(records, snapshots, seed, force, dry_run, no_verify, timeout):
    """Delete all solset records (DB + OpenSearch), load the fixture and index it.

    With -r and -s a new fixture is generated first, otherwise app_data/solset.jsonl
    is loaded as it is. Needs the docker services (and a celery worker for indexing).
    """
    from butler import fixture as fx
    from butler import generator

    if (records is None) != (snapshots is None):
        raise click.UsageError("-r and -s must be given together")
    if records is not None and not dry_run and not force and fx.is_loaded(records, snapshots):
        log.step(f"{records} records x {snapshots} snapshots already loaded, nothing to do (--force to reload)")
        return
    if records is not None and not dry_run:
        log.step(f"generating {records} records x {snapshots} snapshots")
        generator.generate(records, snapshots, FIXTURE, seed)
    if not dry_run and not FIXTURE.exists():
        log.die(f"{FIXTURE} does not exist; use -r/-s or `butler fixture generate`")

    if not fx.rebuild(dry_run=dry_run, verify=not no_verify, timeout=timeout):
        raise SystemExit(1)


# ---------------------------------------------------------------------------
# butler bench
# ---------------------------------------------------------------------------

def _snapshot_sizes(ctx, param, values):
    """-s 1000 / -s 1000,2000,3000 / -s 1000 -s 2000  ->  [1000, 2000, 3000] (None if absent)."""
    sizes = []
    for value in values:
        for part in value.replace(" ", "").split(","):
            if not part:
                continue
            if not part.isdigit():
                raise click.BadParameter(f"{part!r} is not a non-negative integer")
            if int(part) not in sizes:
                sizes.append(int(part))
    return sorted(sizes) or None


@main.group(invoke_without_command=True)
@click.option("-r", "--records", type=click.IntRange(min=1),
              help=f"records per fixture [default: {DEFAULT_RECORDS}]")
@click.option("-s", "--snapshots", multiple=True, callback=_snapshot_sizes, metavar="N[,N...]",
              help="snapshots per record: one number or a comma-separated list (e.g. 1000,2000,5000); "
                   "these are measured again and replace the cached results. "
                   f"Default: {DEFAULT_SIZES[0]}..{DEFAULT_SIZES[-1]}, cached ones skipped")
@click.option("--tries", type=click.IntRange(min=1), default=DEFAULT_TRIES, show_default=True,
              help="consecutive fetches of the measured record")
@click.option("--no-server", is_flag=True, help="do not start `./run.sh run`; it must already run")
@click.option("--no-charts", is_flag=True, help="do not write the HTML charts")
@click.option("--force", is_flag=True,
              help="regenerate and reload even if the requested records x snapshots are already loaded")
@click.pass_context
def bench(ctx, records, snapshots, tries, no_server, no_charts, force):
    """Benchmark GET /api/solset/<pid> against records and snapshots counts.

    Results are cached per (records, snapshots); only missing combinations are measured
    unless -s names some, which are then measured again and replaces the cached result.
    Each records count has its own folder, butler/data/bench/<records>/, with
    the CSVs, summary.md and the HTML charts (snapshots lengths in ascending order).
    """
    if ctx.invoked_subcommand:
        return
    from butler.bench import runner

    records = records or DEFAULT_RECORDS
    sizes = snapshots or DEFAULT_SIZES
    runner.run(records, sizes, tries,
               refresh=bool(snapshots), start_server=not no_server, charts=not no_charts, force=force)


@bench.command()
@click.option("-r", "--records", type=click.IntRange(min=1),
              help="only this records count [default: every cached one]")
@click.option("--show", is_flag=True, help="open the charts in the browser")
def charts(records, show):
    """Rebuild summary.md and the HTML charts from the cache, without measuring."""
    from butler.bench.cache import Cache, cached_records
    from butler.bench.charts import write_charts
    from butler.bench.summary import write_summary

    for n in [records] if records else cached_records():
        cache = Cache(n)
        click.echo(write_summary(cache))
        write_charts(cache, show)
