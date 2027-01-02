"""The Wanted style's easter egg, which holds a scan while Kafka speaks."""
import random
import time
import unittest
from pathlib import Path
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

    def test_line_follows_its_build_up(self):
        for path in LINES:
            line, rate = v.read(path)
            voice = v.Voice(path)
            try:
                sound, same = v.read(voice.path)
            finally:
                voice.remove()
            self.assertEqual((same, len(sound)), (rate, round(v.LEAD * rate) + len(line)))
            self.assertAlmostEqual(voice.length, v.LEAD + len(line) / rate)
            # Something is heard before the voice, and it is never louder than the voice.
            before = abs(sound[:round(v.LEAD * rate)]).max()
            self.assertTrue(.1 < before < abs(line).max())
            # It grows toward the first word.
            self.assertLess(voice.loud(.2), voice.loud(v.LEAD - .1))
            self.assertGreater(voice.loud(v.LEAD - .1), .2)
            self.assertEqual((voice.loud(-1), voice.loud(voice.length + 1)), (0, 0))
            self.assertFalse(Path(voice.path).exists())

    def test_scan_waits_for_the_line_but_not_after_a_stop(self):
        for which in (0, 1):
            events = Event(), Event()
            Timer(.2, events[which].set).start()
            begun = time.monotonic()
            v.hold(*events)
            self.assertTrue(.15 < time.monotonic() - begun < 1)
        begun = time.monotonic()
        v.hold(Event(), Event(), .1)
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
