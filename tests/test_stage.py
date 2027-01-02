"""The Stage: where figures stand, and their shadows. Nothing here opens a window."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
from PIL import Image, ImageDraw

from agent_scanner.gamedata import skin_catalog
from agent_scanner.ui import portraits, space, styles, theme

def someone(far=0):
    """A body on two legs. far is how much higher the right foot is."""
    im = Image.new('RGBA', (300, 800))
    pen = ImageDraw.Draw(im)
    pen.rectangle((80, 20, 220, 450), 'red')
    pen.rectangle((90, 450, 130, 790), 'blue')
    pen.rectangle((170, 450, 210, 790 - far), 'green')
    return im

class Standing(unittest.TestCase):
    def test_both_feet_are_found(self):
        mask = np.asarray(someone(60).getchannel('A')) > 0
        found = space.feet(mask, 770)
        self.assertEqual([(round(x), y) for x, y in found], [(110, 790), (190, 730)])

    def test_known_props_are_not_feet(self):
        self.assertEqual(len(space.Figure(someone(60), 'kafka').feet), 2)
        self.assertEqual(len(space.Figure(someone(60), 'caesar').feet), 1)

    def test_odd_pictures_still_have_a_place(self):
        thin = Image.new('RGBA', (200, 300))
        ImageDraw.Draw(thin).line((100, 0, 100, 299), 'red')
        for im in (thin, Image.new('RGBA', (400, 100), 'red'), Image.new('RGBA', (40, 40), 'red')):
            figure = space.Figure(im)
            self.assertLessEqual(figure.place.w, (space.WINGSPAN if figure.wings else space.LARGEST[1]) + 1)
            figure.floor(True)

    def test_every_figure_fits(self):
        for name, path in sorted(portraits.FIGURES.items())[::4]:
            place = space.Figure(portraits.load(path, original=True), name).place
            self.assertGreaterEqual(place.y, 40, name)
            self.assertLess(place.y + place.h, space.TALL, name)

class Wings(unittest.TestCase):
    def test_heads_are_found_between_wings(self):
        store = portraits.Store()
        for look in (None, *skin_catalog.INDEX['remielle']):
            store.set_look('remielle', look)
            im = store.figure('remielle')
            x, y = portraits.spot(store, 'remielle', im)
            # Hair and face, and not what is below them.
            self.assertLess(y, .1, look)
            self.assertGreater(im.getpixel((round(x * im.width), round(y * im.height)))[3], 200, look)

    def test_a_head_under_a_tall_crown(self):
        store = portraits.Store()
        x, y = portraits.spot(store, 'pyrois', store.figure('pyrois'))
        self.assertTrue(.5 < x < .6 and .08 < y < .18, (x, y))

    def test_wings_do_not_make_someone_tiny(self):
        figure = space.Figure(portraits.Store().figure('remielle'), 'remielle')
        self.assertTrue(figure.wings)
        self.assertGreater(figure.tall, 450)
        self.assertFalse(space.Figure(someone()).wings)

class Shadows(unittest.TestCase):
    def setUp(self):
        self.figure = space.Figure(someone(60))
        self.floor = self.figure.floor(True)

    def test_it_ends_before_the_sky(self):
        shadow = np.asarray(self.floor.shadow)
        self.assertEqual(shadow[:space.HORIZON - space.TOP].max(), 0)
        self.assertGreater(shadow.max(), 120)

    def test_it_is_darkest_at_the_feet(self):
        shadow = np.asarray(self.floor.shadow, int)
        x0, y0 = self.figure.place[:2]
        for x, y in self.figure.feet:
            self.assertGreater(shadow[round(y + y0 - space.TOP), round(x + x0)], 100)

    def test_no_edges(self):
        # Away from the feet, neighbors are nearly the same.
        shadow = np.asarray(self.floor.shadow, int)[:90]
        self.assertLess(max(np.abs(np.diff(shadow, axis=0)).max(), np.abs(np.diff(shadow, axis=1)).max()), 24)

    def test_kept_on_disk(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(space, 'CACHE', Path(folder)):
            name = space.name_of(self.figure, True)
            self.assertNotEqual(name, space.name_of(self.figure, False))
            self.assertIsNone(space.saved(name))
            space.keep(name, self.floor)
            again = space.saved(name)
            self.assertEqual(again.shadow.tobytes(), self.floor.shadow.tobytes())
            solid = np.asarray(again.reflection)[..., 3] > 0
            self.assertTrue((np.asarray(again.reflection)[solid] == np.asarray(self.floor.reflection)[solid]).all())
            (Path(folder) / (name + '.png')).write_bytes(b'broken')
            self.assertIsNone(space.saved(name))

class Looks(unittest.TestCase):
    def test_it_has_its_own_pages(self):
        style = styles.find('The Stage')
        self.assertEqual((style.id, style.design), ('', 'The Stage'))
        self.assertEqual(styles.copy('The Stage').name, 'My Stage')

    def test_sky(self):
        with theme.using(styles.find('The Stage')):
            for size in ((1310, 820), (790, 644), (320, 90)):
                self.assertEqual(theme.wall(size, '#000000').size, size)
        with theme.using(styles.find('Cover Story')):
            self.assertIsNone(theme.wall((100, 100), '#000000'))

if __name__ == '__main__':
    unittest.main()
