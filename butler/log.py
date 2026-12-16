"""Tiny console helpers."""
import click


def step(msg: str) -> None:
    click.secho(f"→ {msg}", fg="green")


def info(msg: str) -> None:
    click.echo(f"  {msg}")


def warn(msg: str) -> None:
    click.secho(f"  !! {msg}", fg="yellow", err=True)


def die(msg: str) -> None:
    raise click.ClickException(msg)
