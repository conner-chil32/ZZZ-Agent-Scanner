"""Stylesheets: reading, editing, checking, saving and sharing them. Nothing here opens a window."""
import base64
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from PIL import Image

from agent_scanner.ui import boxes, css, css_reference, layout_pictures, styles

def picture(size=(8, 8), kind='PNG', color='teal', **more):
    out = io.BytesIO()
    Image.new('RGB', size, color).save(out, kind, **more)
    return out.getvalue()

def packed(**entries):
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w') as z:
        for name, raw in entries.items():
            z.writestr(name.replace('__', '/'), raw)
    return out.getvalue()

class Reading(unittest.TestCase):
    def sheet(self, text):
        return css.Sheet(text, styles.base_sheet())

    def problems(self, text):
        return [p.text for p in self.sheet(text).problems]

    def test_built_in_styles_have_no_problems(self):
        self.assertEqual(styles.base_sheet().problems, [])
        for name, style in styles.BUILT_IN.items():
            self.assertEqual(style.design, name)
            self.assertEqual(styles.checks(style), [], name)

    def test_reference_examples_all_work(self):
        for title, _, rows in css_reference.sections():
            for name, _, _, example in rows:
                if '{' in example:
                    self.assertEqual(self.problems(example), [], name)
        for p in css.PROPERTIES:
            part = '.dashboard' if p.name == 'grid-template' else '.agent'
            self.assertEqual(self.problems(part + ' { ' + p.example + ' }'), [], p.name)

    def test_reference_covers_everything_that_is_read(self):
        self.assertEqual(set(css.READERS), set(css.PROPERTY))
        for s in css.SETTINGS:
            if isinstance(s.choices, dict):
                self.assertEqual(set(layout_pictures.DRAW[s.parts, s.name]), set(s.choices))

    def test_names_and_light_mode(self):
        sheet = self.sheet(':root { --accent: #112233; --mine: var(--accent); } .light { --accent: #445566; } .count { color: var(--mine); }')
        self.assertEqual(sheet.look('.count', (), True).color, (0x11, 0x22, 0x33, 255))
        self.assertEqual(sheet.look('.count', (), False).color, (0x44, 0x55, 0x66, 255))

    def test_names_in_a_circle_are_a_problem(self):
        sheet = self.sheet(':root { --a: var(--b); --b: var(--a); } .count { color: var(--a); }')
        self.assertTrue(any('circle' in p.text for p in sheet.problems))

    def test_states_beat_plain_rules_and_later_rules_win(self):
        sheet = self.sheet('.agent.picked { background: red; } .agent { background: blue; } .agent { background: lime; }')
        self.assertEqual(sheet.look('.agent', ('picked',)).fill, (255, 0, 0, 255))
        self.assertEqual(sheet.look('.agent').fill, (0, 255, 0, 255))

    def test_text_passes_down_but_boxes_do_not(self):
        sheet = self.sheet('.agent.review { color: red; background: blue; }')
        name = sheet.look('.agent .name', ('review',))
        self.assertEqual(name.color, (255, 0, 0, 255))
        self.assertIsNone(name.fill)

    def test_problems_are_explained(self):
        self.assertIn('Did you mean .count?', self.problems('.cont { color: red; }')[0])
        self.assertIn('isn’t supported', self.problems('.agent { box-shadow: none; }')[0])
        self.assertIn('not a color', self.problems('.agent { color: nope; }')[0])
        self.assertIn('needs px', self.problems('.agent { font-size: 12; }')[0])
        self.assertIn('internet', self.problems('.window { background: url(https://example.com/a.png); }')[0])
        self.assertIn('missing its }', self.problems('.agent { color: red;')[0])

    def test_a_bad_line_does_not_spoil_the_rest(self):
        sheet = self.sheet('.agent { color: nope; background: red; wobble: 1; }')
        self.assertEqual(sheet.look('.agent').fill, (255, 0, 0, 255))
        self.assertEqual([p.line for p in sheet.problems], [1, 1])

    def test_pictures_stay_inside_the_style(self):
        for name in ('../../secret.png', 'file:///c:/a.png', '//host/a.png', 'images/../../a.png', 'C:/a.png', 'images/a.svg'):
            self.assertTrue(self.problems(f'.window {{ background: url({name}); }}'), name)

    def test_grid(self):
        g = css.grid('"poster headline" auto "poster roster" 1fr / 30% 1fr')
        self.assertEqual(g.areas['poster'], (0, 0, 2, 1))
        for bad in ('"poster" 1fr', '"roster poster" "poster roster"', '"roster other"', '"roster" / 1fr 1fr'):
            with self.assertRaises(css.Bad, msg=bad):
                css.grid(bad)

    def test_boxes(self):
        sheet = self.sheet('.agent { background: linear-gradient(90deg, red 50%, blue 50%); border: 2px solid lime; border-radius: 6px; }')
        im = boxes.paint(sheet.look('.agent'), 60, 30, ('#ffffff', '#000000'), lambda f: None)
        self.assertEqual(im.getpixel((0, 0))[3], 0)
        self.assertEqual(im.getpixel((10, 15))[:3], (255, 0, 0))
        self.assertEqual(im.getpixel((50, 15))[:3], (0, 0, 255))
        self.assertEqual(im.getpixel((30, 0))[:3], (0, 255, 0))

class Editing(unittest.TestCase):
    text = '/* Mine */\n.agent {\n  color: red; /* color: no; */\n  border: none\n}\n'

    def test_changes_keep_the_rest(self):
        new = css.put(self.text, '.agent', 'color', 'blue')
        self.assertEqual(new, self.text.replace('color: red', 'color: blue'))
        new = css.put(self.text, '.agent', 'opacity', '50%')
        self.assertIn('/* Mine */', new)
        self.assertEqual(css.get(new, '.agent', 'opacity'), '50%')
        self.assertEqual(css.get(new, '.agent', 'border'), 'none')

    def test_taking_out_and_adding_rules(self):
        self.assertNotIn('red', css.put(self.text, '.agent', 'color', ''))
        new = css.put(self.text, '.agent.picked .name', 'color', 'blue')
        self.assertEqual(css.get(new, '.agent.picked .name', 'color'), 'blue')
        self.assertEqual(css.get(new, '.agent', 'color'), 'red')

    def test_similar_names_are_not_mixed_up(self):
        text = '.agent { background-color: red; }'
        new = css.put(text, '.agent', 'color', 'blue')
        self.assertEqual(css.get(new, '.agent', 'background-color'), 'red')
        self.assertEqual(css.get(new, '.agent', 'color'), 'blue')

class Files(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        for patch in (mock.patch.object(styles, 'FOLDER', self.folder / 'Styles'), mock.patch.dict(styles.library, clear=True)):
            patch.start()
            self.addCleanup(patch.stop)

    def made(self):
        style = styles.copy('Night Signal')
        style.add('My paper!.png', picture())
        style.css = css.put(style.css, '.window', 'background', 'url(images/My paper.png), var(--bg)')
        return style

    def test_save_load_and_delete(self):
        style = styles.save(self.made())
        styles.load()
        again = styles.library[style.id]
        self.assertEqual((again.name, again.base, again.css, again.files), (style.name, 'Night Signal', style.css, style.files))
        other = styles.save(self.made())
        self.assertNotEqual(other.name, style.name)
        styles.delete(again)
        self.assertEqual([p.name for p in styles.folders()], [other.id])

    def test_removed_files_leave_the_folder(self):
        style = styles.save(self.made())
        style.remove('images/My paper.png')
        styles.save(style)
        self.assertEqual(styles.added(styles.location(style)), [])

    def test_share(self):
        style = self.made()
        path = self.folder / 'x.agentstyle'
        styles.export(path, style)
        again = styles.read(path)
        self.assertEqual((again.name, again.css, list(again.files)), (style.name, style.css, list(style.files)))
        self.assertEqual(again.id, '')

    def test_shared_files_are_not_trusted(self):
        info = json.dumps(dict(format=2, name='X' * 99 + '\n', base='Nope', author='A'))
        style = styles.parse(packed(**{'style.json': info, 'style.css': '', '../../evil.png': picture(), 'images/run.exe': b'MZ', 'images/a.png': picture()}))
        self.assertEqual(list(style.files), ['images/a.png'])
        self.assertEqual((len(style.name), style.base), (styles.LONGEST, 'Cover Story'))
        for raw in (b'', b'PK', b'{}', b'[' * 100000, packed(a=b'x'), packed(**{'style.json': info, 'style.css': '', 'images/a.png': b'no'}),
                    packed(**{'style.json': info.replace('2', '3', 1), 'style.css': ''}), packed(**{'style.json': '[]', 'style.css': ''})):
            with self.assertRaises(ValueError):
                styles.parse(raw)

    def test_pictures_lose_hidden_details(self):
        exif = Image.Exif()
        exif[0x010e] = 'where I live'
        style = styles.copy('Cover Story')
        name = style.add('a.jpg', picture(kind='JPEG', exif=exif))
        self.assertNotIn(b'where I live', style.files[name])

    def test_styles_from_before(self):
        old = dict(format=1, name='Old', base='Cover Story', strength=30, picture=base64.b64encode(picture(kind='JPEG')).decode(),
                   colors=dict(dark=dict(accent='#123456'), light=dict(bg='#ABCDEF'), both=dict(main='#006600')))
        styles.FOLDER.mkdir()
        file = styles.FOLDER / ('0123456789ab' + styles.SUFFIX)
        file.write_text(json.dumps(old), encoding='utf8')
        styles.load()
        style = styles.library['0123456789ab']
        self.assertEqual([style.sheet.token(n, d) for n, d in (('--accent', True), ('--bg', False), ('--cover', True))], ['#123456', '#abcdef', '#006600'])
        self.assertEqual(style.sheet.look('.window').get('--picture-strength'), .3)
        self.assertEqual(styles.checks(style), [])
        # It stays, for anyone who goes back to 1.0.0.
        self.assertTrue(file.is_file())
        styles.delete(style)
        styles.load()
        self.assertEqual(styles.library, {})

class Checks(unittest.TestCase):
    def found(self, name, value, part='.window', fonts=None):
        style = styles.copy('Cover Story')
        style.css = css.put(style.css, part, name, value)
        return ' '.join(text for _, text in styles.checks(style, fonts))

    def test_things_that_are_easy_to_miss(self):
        self.assertIn('Add it under Files', self.found('background', 'url(images/none.png)'))
        self.assertIn('isn’t on this PC', self.found('font-family', 'Nofont', fonts={'montserrat', 'barlow condensed', 'dm mono'}))
        self.assertIn('hard to read', self.found('color', 'var(--cover)', '.start'))

if __name__ == '__main__':
    unittest.main()
