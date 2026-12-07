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
guard let bearer = issueRoomDisplayToken(in: directory) else { exit(1) }
let expected = SHA256.hash(data: Data(bearer.utf8)).map { String(format: "%02x", $0) }.joined()
let path = directory.appendingPathComponent("room-display-verifier")
let stored = try String(contentsOf: path, encoding: .utf8)
guard bearer.utf8.count == 64, stored == expected, stored != bearer else { exit(2) }

""")
    executable = tmp_path / 'test-writer'
    subprocess.run(['xcrun', 'swiftc', str(harness), '-o', str(executable)], check=True)
    state = tmp_path / 'only-this-test'
    state.mkdir(mode=0o700)
    legacy = state / 'room-display-token'
    legacy.write_text('synthetic obsolete fixture')
    subprocess.run([str(executable), str(state)], check=True)
    assert not legacy.exists()
    verifier = state / 'room-display-verifier'
    assert stat.S_IMODE(verifier.stat().st_mode) == 0o600
    original_inode = verifier.stat().st_ino
    before = verifier.read_bytes()
    assert re.fullmatch(b'[0-9a-f]{64}', before) is not None
    subprocess.run([str(executable), str(state)], check=True)
    assert verifier.stat().st_ino != original_inode
    assert verifier.read_bytes() != before
    assert stat.S_IMODE(verifier.stat().st_mode) == 0o600
    assert list(state.iterdir()) == [verifier]
    target = tmp_path / 'sentinel'
    target.write_text('unchanged')
    verifier.unlink()
    verifier.symlink_to(target)
    subprocess.run([str(executable), str(state)], check=True)
    assert not verifier.is_symlink() and target.read_text() == 'unchanged'
    before = verifier.read_bytes()
    state.chmod(0o777)
    assert subprocess.run([str(executable), str(state)]).returncode != 0
    assert verifier.read_bytes() == before
