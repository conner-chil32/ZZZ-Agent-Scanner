"""Exporting, importing and saving scans."""
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from agent_scanner.scanning import agent_workflow as w, export_json, import_json, review, scan_library

EFFECT = '2-Piece Set: CRIT Rate +8%. 4-Piece Set: ATK increases by 9%.'

def raw():
    """One agent as read by a scan, with four matching discs, one of another set and an empty slot."""
    discs = {}
    for number, slot in enumerate(w.SLOTS[1:], 1):
        discs[slot] = {'name': 'Woodpecker Electro' if number < 5 else 'Swing Jazz', 'slot': number, 'level': 15,
                       'base_stats': [{'name': 'HP', 'value': 2200, 'percent': False}],
                       'random_stats': [], 'effect': EFFECT, 'text': 'scratch', 'status': 'read'}
    discs[w.SLOTS[6]] = {'status': 'missing'}
    return {'characters': {'ellen': {'level': 60, 'stats': {'hp': 11000}, 'skills': {'core_skill': 6}, 'equipment': discs}}}

class Scans(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        quiet = redirect_stdout(StringIO())
        quiet.__enter__()
        self.addCleanup(quiet.__exit__, None, None, None)

    def save(self, data, name='data.json'):
        path = self.folder / name
        path.write_text(json.dumps(data), encoding='utf8')
        return path

    def test_compact(self):
        data = export_json.compact(raw())
        agent = data['characters']['ellen']
        self.assertEqual(agent['set_effects'], {'Woodpecker Electro': {'pieces': 4, 'active': [2, 4]}})
        self.assertEqual(data['disc_sets']['Woodpecker Electro'],
                         {'2_piece': 'CRIT Rate +8%.', '4_piece': 'ATK increases by 9%.'})
        self.assertEqual(agent['equipment']['upper_right'], {'status': 'missing'})
        self.assertFalse({'text', 'status', 'effect'} & set(agent['equipment']['upper_left']))

    def test_pack_and_unpack(self):
        data = export_json.compact(raw())
        packed = export_json.pack(data)
        self.assertNotIn('characters', packed)
        self.assertIn('ellen', packed['account']['characters'])
        self.assertEqual(export_json.unpack(packed), data)
        # The layout from before 0.10.2.
        self.assertEqual(export_json.unpack(data), data)

    def test_import_current_old_and_bare_files(self):
        data = export_json.compact(raw())
        for number, layout in enumerate((export_json.pack(data), data, raw(), raw()['characters'])):
            with self.subTest(number):
                path = import_json.create(self.save(layout, f'source{number}.json'), self.folder / 'scans')
                saved = json.loads(path.read_text(encoding='utf8'))['account']['characters']
                self.assertEqual(saved['ellen']['stats'], {'hp': 11000})
                self.assertEqual(saved['ellen']['set_effects']['Woodpecker Electro']['pieces'], 4)

    def test_import_refuses_other_files(self):
        for data in ([], {}, {'characters': {}}, {'name': 'something else'}):
            with self.subTest(data), self.assertRaises(ValueError):
                import_json.convert(data)
        path = self.folder / 'bad.json'
        path.write_text('{', encoding='utf8')
        with self.assertRaises(ValueError):
            import_json.create(path, self.folder / 'scans')
        self.assertFalse((self.folder / 'scans').exists())

    def test_saving_keeps_a_backup(self):
        path = self.save(export_json.pack(export_json.compact(raw())))
        before = path.read_bytes()
        file = review.File(path)
        file.save()
        self.assertEqual(path.read_bytes(), before)
        file.data['characters']['ellen']['level'] = 50
        file.save()
        self.assertEqual(review.File(path).data['characters']['ellen']['level'], 50)
        self.assertEqual(file.backup.read_bytes(), before)

    def test_saving_never_overwrites_outside_edits(self):
        path = self.save(export_json.pack(export_json.compact(raw())))
        file = review.File(path)
        path.write_bytes(path.read_bytes() + b'\n')
        edited = path.read_bytes()
        file.data['characters']['ellen']['level'] = 50
        with self.assertRaises(RuntimeError):
            file.save()
        self.assertEqual(path.read_bytes(), edited)

    def test_review_queue(self):
        data = export_json.compact(raw())
        # The W-Engine was never read, so it is the only item to check.
        self.assertEqual(w.review_queue(data, {}), [('ellen', 'engine')])
        data['characters']['ellen']['equipment']['left']['unread_fields'] = ['level']
        self.assertIn(('ellen', 'left'), w.review_queue(data, {}))

    def test_scan_folders(self):
        first, second = (scan_library.new_folder(self.folder) for _ in range(2))
        self.assertNotEqual(first, second)
        self.assertEqual(scan_library.title('scan-20261224-155930-t0pex87j/data.json'), 'scan_2026-12-24_15-59')
