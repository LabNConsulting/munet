# -*- coding: utf-8 eval: (blacken-mode 1) -*-
# SPDX-License-Identifier: GPL-2.0-or-later
#
# December 9 2026, Liam Brady <lbrady@labn.net>
#
# Copyright 2026, LabN Consulting, L.L.C.
#
"""Test CLI host selection diagnostics."""

import io

import pytest

from munet import cli
from munet.exceptions import MunetCliInvalidRegexError


@pytest.mark.parametrize("unet", [True, False], indirect=["unet"])
@pytest.mark.parametrize(
    "line",
    [
        "count",
        "count zzzz",
        "count zzzz r2",
        "count r2 zzzz",
        "count /absent.*/",
        "count /[abc/",
        "count /[abc/ r1",
        "count r1 /[abc/",
        "count * r1",
        "count . r1",
        "count r",
        "count rr1",
        "count r2 rr1",
        "ssh-count r2",
        "ssh-count r1 r2",
        "ssh-count rr1",
        "ssh-count rr2",
        "window-echo text",
    ],
)
async def test_window_errors(unet, line):
    stdout = io.StringIO()
    assert await cli.doline(unet, line, stdout)
    # All CLI errors here begin with %
    assert "%" in stdout.getvalue()


@pytest.mark.parametrize("unet", [True, False], indirect=["unet"])
@pytest.mark.parametrize(
    "line",
    [
        "rr1 r2 sh echo hello",
        "r2 rr1 sh echo hello",
        "zzzz sh echo hello",
    ],
)
async def test_inline_errors(unet, line):
    default = unet.cli_run_cmds.pop("")
    try:
        stdout = io.StringIO()
        assert await cli.doline(unet, line, stdout)
        # All CLI errors begin with %
        assert "%" in stdout.getvalue()
    finally:
        unet.cli_run_cmds[""] = default


@pytest.mark.parametrize("unet", [True, False], indirect=["unet"])
async def test_inline_execution(unet):
    stdout = io.StringIO()
    assert await cli.doline(unet, "r1 sh echo rr2", stdout)
    assert stdout.getvalue().strip() == "rr2"

    stdout = io.StringIO()
    assert await cli.doline(unet, "r1 rr2", stdout)
    assert stdout.getvalue().strip() == "name:r1 echo:rr2"


def test_ambiguous_host_suggestion():
    stdout = io.StringIO()
    cli.suggest_host(stdout, "node", {"node1", "node2"})
    assert stdout.getvalue() == ""


def test_unique_host_suggestion():
    stdout = io.StringIO()
    cli.suggest_host(stdout, "nde1", {"node1", "node2"})
    assert "node1" in stdout.getvalue()


@pytest.mark.parametrize("unet", [True, False], indirect=["unet"])
@pytest.mark.parametrize(
    "line",
    [
        "/absent.*/",
        "/absent.*/ sh echo executed",
        "/[abc/ sh echo executed",
        "/[abc/ r1 sh echo executed",
        "r1 /[abc/ sh echo executed",
    ],
)
async def test_selection_errors(unet, line):
    stdout = io.StringIO()
    assert await cli.doline(unet, line, stdout)
    output = stdout.getvalue()
    assert "%" in output
    assert "executed" not in output.splitlines()


@pytest.mark.parametrize("unet", [True, False], indirect=["unet"])
@pytest.mark.parametrize("arg", ["/[abc/", "/r1/"])
async def test_selector_in_command_arguments(unet, arg):
    # Regex should not be expanded into hosts when provided as command args
    stdout = io.StringIO()
    assert await cli.doline(unet, f"r1 sh echo {arg}", stdout)
    assert stdout.getvalue().strip() == arg


def test_invalid_host_regex():
    with pytest.raises(MunetCliInvalidRegexError):
        cli.get_host_regex("/[abc/")
