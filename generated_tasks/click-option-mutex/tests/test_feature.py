import click
from click.testing import CliRunner


def test_mutually_exclusive_flags_conflict():
    runner = CliRunner()

    @click.command()
    @click.option("--json", "fmt_json", is_flag=True, mutually_exclusive=["fmt_yaml"])
    @click.option("--yaml", "fmt_yaml", is_flag=True, mutually_exclusive=["fmt_json"])
    def export(fmt_json, fmt_yaml):
        click.echo(f"json={fmt_json},yaml={fmt_yaml}")

    res_single = runner.invoke(export, ["--json"])
    assert res_single.exit_code == 0
    assert "json=True,yaml=False" in res_single.output

    res_conflict = runner.invoke(export, ["--json", "--yaml"])
    assert res_conflict.exit_code == 2
    assert "mutually exclusive" in res_conflict.output


def test_mutually_exclusive_ignores_static_defaults():
    runner = CliRunner()

    @click.command()
    @click.option("--mode-a", default="alpha", mutually_exclusive=["mode_b"])
    @click.option("--mode-b", default=None, mutually_exclusive=["mode_a"])
    def run(mode_a, mode_b):
        click.echo(f"{mode_a}:{mode_b}")

    res = runner.invoke(run, ["--mode-b", "beta"])
    assert res.exit_code == 0
    assert "alpha:beta" in res.output
