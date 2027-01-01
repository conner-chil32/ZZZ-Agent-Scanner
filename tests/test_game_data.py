"""The lookup files, their artwork and the tool that edits them."""
import unittest

from agent_scanner.gamedata import character_keys as ck, disc_catalog, engine_catalog, skin_catalog
from game_data import store

class GameData(unittest.TestCase):
    def test_every_item_is_complete(self):
        self.assertEqual(store.problems(), [])

    def test_lookups_are_loaded(self):
        # A broken file is read as an empty one, so check that nothing was lost.
        self.assertEqual(len(disc_catalog.INDEX), len(store.load(store.DISCS)))
        self.assertEqual(set(skin_catalog.INDEX), set(store.load(store.SKINS)))
        for name in store.load(store.ENGINES):
            with self.subTest(name):
                self.assertEqual(engine_catalog.find(name)[0], name)

    def test_agent_folders_match_their_keys(self):
        for folder in ck.KNOWN:
            with self.subTest(folder):
                self.assertEqual(ck.key(folder), folder)

    def test_agent_names(self):
        self.assertEqual(ck.key(' Jane '), 'jane_doe')
        self.assertEqual(ck.display('jane_doe'), 'Jane')
        self.assertEqual(ck.key('Astra  Yao'), 'astra_yao')

    def test_duplicate_agents_are_refused(self):
        with self.assertRaises(ValueError):
            ck.convert({'characters': {'Jane': {}, 'jane_doe': {}}})

    def test_overclock_is_read_from_the_effect(self):
        for name, record in store.load(store.ENGINES).items():
            for level, info in record['overclock'].items():
                # Some effects are not fully known, or are the same at two levels.
                found = engine_catalog.overclock({'name': name, 'effect': info['effect']})
                with self.subTest(name, level=level):
                    self.assertIn(found, (int(level), None))
        name, record = 'Angel in the Shell', store.load(store.ENGINES)['Angel in the Shell']
        self.assertEqual(engine_catalog.overclock({'name': name, 'effect': record['overclock']['3']['effect']}), 3)

    def test_expand_rejects_a_bad_progression(self):
        for effect in ('ATK increases by 10%.', 'ATK increases by 1/2/3%.', 'ATK increases by 1%/2/3/4/5%.'):
            with self.subTest(effect), self.assertRaises(ValueError):
                store.expand(effect)
