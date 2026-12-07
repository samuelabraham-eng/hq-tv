"""Exercise the native launch policy with a fake clock, listener and app registry."""
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.skipif(sys.platform != 'darwin', reason='Samuel HQ.app uses macOS frameworks')
def test_native_helper_recovery(tmp_path):
    source = Path(__file__).resolve().parents[1] / 'app-bundle' / 'SamuelHQ.swift'
    declarations, marker, _ = source.read_text().partition('let application = NSApplication.shared')
    assert marker
    harness = tmp_path / 'RecoveryTest.swift'
    harness.write_text(declarations + """
@main
struct RecoveryTest {
    @MainActor
    static func main() async {
        let old = MondayHelperRecovery.Running.installed(pid: 42, launched: .distantPast)
        let new = MondayHelperRecovery.Running.installed(pid: 42, launched: Date())
        var current = old
        var elapsed: Int64 = 0
        var responseAt: Int64? = nil
        var response: MondayHelperRecovery.Response = .unresponsive
        var signals: [(time: Int64, force: Bool)] = []
        var openings: [Int64] = []
        var exitAt: Int64? = nil
        var replaceAt: Int64? = nil
        var canExit = true
        var cancelOnPause = false

        let recovery = MondayHelperRecovery(probe: {
            if let responseAt, elapsed >= responseAt { return .reachable }
            return current == .absent ? .noListener : response
        }, running: {
            current
        }, openInstalled: {
            openings.append(elapsed)
            if openings.count == 2 {
                current = new
                responseAt = elapsed + 4
            }
            return true
        }, stopInstalled: { expected, force in
            precondition(current == expected && expected == old)
            signals.append((elapsed, force))
            return true
        }, pause: { delay in
            elapsed += delay.components.seconds
            if elapsed == replaceAt { current = new }
            if elapsed == exitAt { current = .absent }
            if canExit, let signal = signals.last, signal.force, elapsed == signal.time + 2 {
                current = .absent
            }
            if cancelOnPause { withUnsafeCurrentTask { $0?.cancel() } }
        })

        // A reachable daemon and a cold daemon that begins answering both keep their PID.
        responseAt = 0
        let healthy = await recovery.check()
        precondition(!healthy && elapsed == 0 && signals.isEmpty && openings.isEmpty)
        responseAt = 20
        let warming = await recovery.check()
        precondition(!warming && elapsed == 20 && signals.isEmpty && openings.isEmpty)

        // Neither an unknown app nor the same PID with a different launch identity can be stopped.
        responseAt = nil
        current = .other
        let other = await recovery.check()
        precondition(!other && signals.isEmpty && openings.isEmpty)
        elapsed = 0
        current = old
        replaceAt = 4
        let replaced = await recovery.check()
        precondition(!replaced && elapsed == 4 && signals.isEmpty && openings.isEmpty)

        // If the old helper exits by itself during warmup, bring it back without sending a signal.
        elapsed = 0
        current = old
        replaceAt = nil
        exitAt = 4
        let exited = await recovery.check()
        precondition(exited && current == new && signals.isEmpty && openings == [4, 10])

        elapsed = 0
        current = old
        responseAt = nil
        openings = []
        exitAt = nil
        cancelOnPause = true
        let cancelled = await Task { await recovery.check() }.value
        precondition(!cancelled && signals.isEmpty && openings.isEmpty)
        cancelOnPause = false

        // Try normal quit, force only the surviving original app, then wait for
        // exit. LaunchServices may claim it opened the replacement too early.
        elapsed = 0
        let recovered = await recovery.check()
        precondition(recovered && current == new && elapsed == 48)
        precondition(signals.map { $0.time } == [30, 36] && signals.map { $0.force } == [false, true])
        precondition(openings == [38, 44])

        // If force-quit does not make the old helper disappear, never open a duplicate.
        current = old
        elapsed = 0
        signals = []
        openings = []
        responseAt = nil
        response = .noListener
        canExit = false
        let attempted = await recovery.check()
        precondition(attempted && elapsed == 42 && current == old && openings.isEmpty)
        precondition(signals.count == 2)
    }
}
""")
    executable = tmp_path / 'test-recovery'
    subprocess.run(['xcrun', 'swiftc', '-parse-as-library', str(harness), '-o', str(executable)], check=True)
    subprocess.run([str(executable)], check=True, timeout=10)
