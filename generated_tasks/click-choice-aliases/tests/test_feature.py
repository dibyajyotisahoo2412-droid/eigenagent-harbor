import pytest
import click
from click.testing import CliRunner


def test_choice_aliases_resolve_to_canonical():
    runner = CliRunner()

    @click.command()
    @click.option(
        "--env",
        type=click.Choice(
            ["development", "staging", "production"],
            case_sensitive=False,
            aliases={"dev": "development", "prod": "production"},
        ),
        required=True,
    )
    def deploy(env):
        click.echo(f"deploying={env}")

    res1 = runner.invoke(deploy, ["--env", "prod"])
    assert res1.exit_code == 0
    assert "deploying=production" in res1.output

    res2 = runner.invoke(deploy, ["--env", "DEV"])
    assert res2.exit_code == 0
    assert "deploying=development" in res2.output

    help_res = runner.invoke(deploy, ["--help"])
    assert "[development|staging|production]" in help_res.output


def test_choice_alias_unknown_target_raises():
    with pytest.raises(ValueError, match="unknown choice"):
        click.Choice(["a", "b"], aliases={"x": "z"})
