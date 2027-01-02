"""The Wanted style's easter egg, which holds a scan while Kafka speaks."""
import random
import time
import unittest
import wave
from queue import Queue
from threading import Event, Timer
from unittest import mock

from agent_scanner.paths import ASSETS
from agent_scanner.scanning.lifecycle import ScanGate
from agent_scanner.ui import voice_lines as v

LINES = sorted((ASSETS / 'audio' / v.AGENT).glob('*.wav'))

class VoiceLines(unittest.TestCase):
    def test_one_in_four(self):
        random.seed(1)
        self.addCleanup(random.seed)
        heard = [v.pick('Wanted', 'kafka', 'complete') for _ in range(4000)]
        self.assertAlmostEqual(sum(map(bool, heard)) / len(heard), .25, delta=.03)
        self.assertEqual({line for line in heard if line}, set(LINES))
        self.assertEqual(len(LINES), 4)

    def test_only_for_kafka_in_wanted(self):
        with mock.patch.object(v.random, 'random', return_value=0):
            self.assertTrue(v.pick('Wanted', 'kafka', 'complete'))
            for other in (('Cover Story', 'kafka', 'complete'), ('Wanted', 'ellen', 'complete'), ('Wanted', 'kafka', 'failed'), ('Wanted', 'kafka', 'scanning')):
                self.assertIsNone(v.pick(*other))

    @unittest.skipUnless(v.os.name == 'nt', 'Asks Windows')
    def test_silent_behind_other_windows(self):
        import ctypes
        owner = []
        def process(window, out):
            out._obj.value = owner[0]
        user = mock.Mock(GetWindowThreadProcessId=process)
        with mock.patch.object(ctypes, 'WinDLL', return_value=user):
            for owner[:], front in (([v.os.getpid()], True), ([v.os.getpid() + 1], False)):
                self.assertIs(v.in_front(None), front)

    def test_waits_for_the_line_but_not_after_a_stop(self):
        shortest = min(LINES, key=lambda path: path.stat().st_size)
        with wave.open(str(shortest)) as f:
            length = f.getnframes() / f.getframerate()
        for delay in (None, .2):
            stop, quiet = Event(), mock.Mock()
            if delay:
                Timer(delay, stop.set).start()
            begun = time.monotonic()
            with mock.patch.object(v, 'start', return_value=quiet):
                v.play(shortest, stop)
            took = time.monotonic() - begun
            quiet.assert_called_once()
            self.assertTrue(took < 1 if delay else length <= took < length + 1, took)

    def test_goes_on_when_sound_fails(self):
        begun = time.monotonic()
        with mock.patch.object(v, 'start', side_effect=RuntimeError):
            v.play(LINES[0], Event())
        v.play(ASSETS / 'missing.wav', Event())
        self.assertLess(time.monotonic() - begun, 1)

    def test_the_wait_is_not_scan_time(self):
        gate = ScanGate()
        with gate.waiting():
            before = gate.clock()
            time.sleep(.1)
            self.assertEqual(gate.clock(), before)
        self.assertGreaterEqual(gate.excluded, .09)
        gate.request.set()
        Timer(.15, gate.release.set).start()
        events = Queue()
        gate.checkpoint(Event(), events)
        self.assertEqual([events.get()[0], events.get()[0]], ['paused', 'resumed'])
        self.assertFalse(gate.request.is_set())

if __name__ == '__main__':
    unittest.main()
