"""Exercise the real native writer in an isolated directory without starting AppKit."""
import re
import stat
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.skipif(sys.platform != 'darwin', reason='Samuel HQ.app uses macOS frameworks')
def test_native_credentials_are_rotated_and_atomically_published(tmp_path):
    source = (Path(__file__).resolve().parents[1] / 'app-bundle' / 'SamuelHQ.swift').read_text()
    declarations, marker, _ = source.partition('let application = NSApplication.shared')
    assert marker
    harness = tmp_path / 'RoomTokenTest.swift'
    harness.write_text(declarations + """
let directory = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true)
umask(0)
if issueRoomDisplayToken(in: directory) == nil { exit(1) }
""")
    executable = tmp_path / 'test-writer'
    subprocess.run(['xcrun', 'swiftc', str(harness), '-o', str(executable)], check=True)
    state = tmp_path / 'only-this-test'
    subprocess.run([str(executable), str(state)], check=True)
    token = state / 'room-display-token'
    assert stat.S_IMODE(token.stat().st_mode) == 0o600
    original_inode = token.stat().st_ino
    before = token.read_bytes()
    assert re.fullmatch(b'[0-9a-f]{64}', before) is not None
    subprocess.run([str(executable), str(state)], check=True)
    assert token.stat().st_ino != original_inode
    assert token.read_bytes() != before
    assert stat.S_IMODE(token.stat().st_mode) == 0o600
    assert list(state.iterdir()) == [token]
    target = tmp_path / 'sentinel'
    target.write_text('unchanged')
    token.unlink()
    token.symlink_to(target)
    subprocess.run([str(executable), str(state)], check=True)
    assert not token.is_symlink() and target.read_text() == 'unchanged'
    before = token.read_bytes()
    state.chmod(0o777)
    assert subprocess.run([str(executable), str(state)]).returncode != 0
    assert token.read_bytes() == before
