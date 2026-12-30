# SPDX-License-Identifier: GPL-2.0-or-later
"""Check configured environments in running Linux namespace nodes."""

import os
import shlex

from unittest.mock import patch

import pytest

pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("unet_share", ["munet-env"], indirect=True),
]

QUOTED = """a 'quoted' "$value" with spaces"""


async def test_node_env(unet_share):
    r1 = unet_share.hosts["r1"]
    r2 = unet_share.hosts["r2"]
    assert r1.cmd_raises(["printenv", "NODE_VAR", "EMPTY"]) == "value for r1\n\n"
    assert await r1.async_cmd_raises("printenv QUOTED") == f"{QUOTED}\n"
    assert r2.cmd_raises("printenv NODE_VAR") == "value for r2\n"


async def test_inherited_env(unet_share):
    # Pytest supplies a host variable without requiring changes to os.environ.
    inherited = os.environ["PYTEST_CURRENT_TEST"]
    r1 = unet_share.hosts["r1"]
    r2 = unet_share.hosts["r2"]
    cmd = "printenv PYTEST_CURRENT_TEST"
    assert r1.cmd_raises(cmd).rstrip() == inherited
    assert r2.cmd_raises(cmd) == "configured\n"
    assert r2.cmd_raises_nsonly(cmd).rstrip() == inherited
    assert (await r2.async_cmd_raises_nsonly(cmd)).rstrip() == inherited


async def test_explicit_env(unet_share):
    node = unet_share.hosts["r1"]
    assert node.cmd_raises("printenv NODE_VAR", env={"NODE_VAR": "call"}) == "call\n"
    assert node.cmd_raises("printenv NODE_VAR", env={}) == "value for r1\n"
    rc, _, _ = node.cmd_status("printenv PYTEST_CURRENT_TEST", env={}, warn=False)
    assert rc == 1
    assert node.cmd_raises("printenv NODE_VAR") == "value for r1\n"


async def test_reserved_env(unet_share):
    node = unet_share.hosts["r1"]
    assert node.cmd_raises("printenv MUNET_NODENAME", env={}) == "r1\n"
    assert node.cmd_raises("printenv MUNET_PID") == os.environ["MUNET_PID"] + "\n"


@pytest.mark.parametrize("ns_only", [False, True])
async def test_window_env(unet_share, monkeypatch, ns_only):
    node = unet_share.hosts["r1"]
    monkeypatch.setenv("TMUX", "test")

    # Capture the host-side tmux command without opening a window.
    with patch("munet.base.commander") as host:
        host.get_exec_path.return_value = "/usr/bin/tool"
        host.cmd_raises.return_value = "pane"
        node.run_in_window("bash", new_window=True, ns_only=ns_only)

    # tmux receives the shell command as its final argument.
    tmux_cmd = host.cmd_raises.call_args.args[0]
    args = shlex.split(tmux_cmd[-1])
    assert "MUNET_NODENAME=r1" in args
    if ns_only:
        assert not any(arg.startswith("QUOTED=") for arg in args)
    else:
        assert f"QUOTED={QUOTED}" in args
