"""Turning text read from the page into stats."""
import unittest

from agent_scanner.scanning import statpanel
from agent_scanner.scanning.fields import issues, parse_stats, sections

DISC = '''Base Stats HP 2200
Random Stats CRIT Rate 4.8% ATK 19 PEN 9 Anomaly Proficency 18
Set Effect 2-Piece Set: CRIT Rate +8%.'''

class Reading(unittest.TestCase):
    def test_disc(self):
        found = sections(DISC, False)
        self.assertEqual(found['base_stats'], [{'name': 'HP', 'value': 2200, 'percent': False}])
        self.assertEqual([(s['name'], s['value'], s['percent']) for s in found['random_stats']],
                         [('CRIT Rate', 4.8, True), ('ATK', 19, False), ('PEN', 9, False), ('Anomaly Proficiency', 18, False)])
        self.assertEqual(found['effect'], '2-Piece Set: CRIT Rate +8%.')
        disc = dict(found, name='Woodpecker Electro', level=15, slot=1)
        self.assertEqual(issues(disc, 1), [])
        self.assertIn('slot', issues(disc, 2))
        self.assertIn('level', issues(dict(disc, level=16), 1))
        self.assertIn('random_stats', issues(dict(disc, random_stats=disc['random_stats'][:3]), 1))

    def test_engine(self):
        found = sections('Base Stats Base ATK 713 Advanced Stats CRIT Rate 24% W-Engine Effect Deals more DMG.', True)
        self.assertEqual(issues(dict(found, name='Example', level=60), 0), [])

    def test_unreadable_text(self):
        self.assertEqual(sections('Nothing useful', False), {})
        self.assertEqual(parse_stats('CRIT Rate ??%'), [])

    def test_stat_rows(self):
        self.assertEqual(statpanel.parse('CRIT Rate', '60.2%'), ('crit_rate', 60.2))
        self.assertEqual(statpanel.parse('HP', '11,000'), ('hp', 11000))
        self.assertIsNone(statpanel.parse('HP', 'l1000'))

    def test_a_stat_never_replaces_an_unrelated_one(self):
        values = {'hp': 11000, 'atk': 2900}
        self.assertFalse(statpanel.assign(values, 1, 'hp', 5))
        self.assertEqual(values, {'hp': 11000, 'atk': 2900})
        self.assertTrue(statpanel.assign(values, 1, 'laceration_dmg', 2900))
        self.assertEqual(values, {'hp': 11000, 'laceration_dmg': 2900})
