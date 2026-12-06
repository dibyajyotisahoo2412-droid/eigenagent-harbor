import pytest
import click
from click.testing import CliRunner


def test_intrange_step_without_min():
    runner = CliRunner()

    @click.command()
    @click.option("--workers", type=click.IntRange(step=4))
    def cli(workers):
        click.echo(f"workers={workers}")

    ok = runner.invoke(cli, ["--workers", "12"])
    assert ok.exit_code == 0
    assert "workers=12" in ok.output

    bad = runner.invoke(cli, ["--workers", "10"])
    assert bad.exit_code == 2
    assert "step of 4" in bad.output


def test_intrange_step_with_min_anchor():
    runner = CliRunner()

    @click.command()
    @click.option("--port", type=click.IntRange(min=8000, max=8050, step=10))
    def cli(port):
        click.echo(f"port={port}")

    assert runner.invoke(cli, ["--port", "8030"]).exit_code == 0
    bad = runner.invoke(cli, ["--port", "8025"])
    assert bad.exit_code == 2
    assert "step of 10" in bad.output


def test_intrange_invalid_step_raises():
    with pytest.raises(ValueError, match="positive integer"):
        click.IntRange(min=0, max=10, step=0)
    with pytest.raises(ValueError, match="positive integer"):
        click.IntRange(min=0, max=10, step=-2)
