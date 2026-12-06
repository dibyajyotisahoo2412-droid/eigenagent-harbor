import click
from click.testing import CliRunner


def test_envvar_prefixes_priority_and_fallback():
    runner = CliRunner()

    @click.command()
    @click.option("--host", default="localhost")
    def serve(host):
        click.echo(f"host={host}")

    res1 = runner.invoke(
        serve,
        [],
        env={"APP_V2_HOST": "v2.internal", "APP_V1_HOST": "v1.internal"},
        envvar_prefixes=["APP_V2", "APP_V1"],
    )
    assert res1.exit_code == 0
    assert "host=v2.internal" in res1.output

    res2 = runner.invoke(
        serve,
        [],
        env={"APP_V1_HOST": "v1.internal"},
        envvar_prefixes=["APP_V2", "APP_V1"],
    )
    assert res2.exit_code == 0
    assert "host=v1.internal" in res2.output
