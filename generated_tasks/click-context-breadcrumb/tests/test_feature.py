import click
from click.testing import CliRunner


def test_context_command_breadcrumb_nested():
    runner = CliRunner()

    @click.group()
    def app():
        pass

    @app.group()
    def db():
        pass

    @db.command()
    @click.pass_context
    def migrate(ctx):
        click.echo(ctx.command_breadcrumb())
        click.echo(ctx.command_breadcrumb(sep="/"))

    res = runner.invoke(app, ["db", "migrate"], prog_name="mycli")
    assert res.exit_code == 0
    lines = res.output.strip().splitlines()
    assert lines[0] == "mycli > db > migrate"
    assert lines[1] == "mycli/db/migrate"


def test_context_command_breadcrumb_root():
    runner = CliRunner()

    @click.command()
    @click.pass_context
    def single(ctx):
        click.echo(ctx.command_breadcrumb())

    res = runner.invoke(single, [], prog_name="tool")
    assert res.exit_code == 0
    assert res.output.strip() == "tool"
