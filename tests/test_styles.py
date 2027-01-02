"""Stylesheets: reading, editing, checking, saving and sharing them. Nothing here opens a window."""
import base64
import io
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from PIL import Image

from agent_scanner.ui import art_picker, boxes, css, css_reference, dialogs, layout_pictures, portraits, sections, styles, theme

ROOT = Path(__file__).resolve().parents[1]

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

class Builds(unittest.TestCase):
    def drawn(self, text, root='.build'):
        """A stat box at twice its size: red, with a blue edge, unless the style says otherwise."""
        style = styles.Style('Cover Story', 'Test', text)
        with theme.using(style):
            im = Image.new('RGB', (200, 100))
            parts = sections.Sections(root, im, 2, ('#ffffff', '#000000'))
            usual = []
            shown = parts.box('.stat', 10, 10, 80, 30, lambda: usual.append(1), '#ff0000', 0, '#0000ff')
            words = parts.words('.stat .value', 'Abc', 14, '#ffffff', sections.F)
        return im, parts, bool(usual), shown, words

    def test_nothing_changes_until_a_style_says_so(self):
        im, parts, usual, shown, words = self.drawn('.window { color: lime; font-family: Cinzel; } .stat { color: red; }')
        self.assertEqual((usual, shown, words), (True, True, ('Abc', 14, '#ffffff', sections.F)))
        self.assertIsNone(im.getbbox())
        self.assertEqual(parts.marks, [('.build .stat', 10, 10, 80, 30)])

    def test_the_rest_of_a_box_stays_as_it_was(self):
        im, _, usual, _, _ = self.drawn('.build .stat { border: 3px solid lime; }')
        self.assertFalse(usual)
        self.assertEqual([im.getpixel(p) for p in ((25, 50), (26, 50), (100, 50))], [(0, 255, 0), (255, 0, 0), (255, 0, 0)])
        im = self.drawn('.build .stat { background: lime; }')[0]
        self.assertEqual([im.getpixel(p) for p in ((22, 50), (100, 50))], [(0, 0, 255), (0, 255, 0)])

    def test_text(self):
        value, size, color, face = self.drawn('.build { text-transform: uppercase; font-family: DM Mono; } .build .stat { color: lime; } .build .stat .value { font-size: 20px; content: "9999"; }')[4]
        # Numbers from a scan cannot be rewritten.
        self.assertEqual((value, size, str(color)), ('ABC', 20, '#00ff00'))
        self.assertEqual(face(20).getname()[0], 'DM Mono')

    def test_hiding(self):
        im, parts, usual, shown, words = self.drawn('.build .stat { display: none; }')
        self.assertEqual((usual, shown, words, parts.marks), (False, False, None, []))
        sheet = '.build .button, .share .credit { display: none; }'
        for root, name in (('.build', '.button'), ('.share', '.credit')):
            with theme.using(styles.Style('Cover Story', 'Test', sheet)):
                self.assertFalse(sections.Sections(root, Image.new('RGB', (9, 9)), 1, ('#ffffff', '#000000')).hidden(name))

    def test_saved_pictures_follow_the_build(self):
        sheet = css.Sheet('.build .stat { color: red; background: blue; } .share .stat { color: lime; }', styles.base_sheet())
        look = sheet.look('.share .stat')
        self.assertEqual((look.color, look.fill), ((0, 255, 0, 255), (0, 0, 255, 255)))
        self.assertEqual(sheet.look('.build .stat').color, (255, 0, 0, 255))

    def test_what_a_build_opens_follows_it(self):
        sheet = css.Sheet('.build { color: red; background: blue; } .build .stat { background: lime; } .build .note { color: blue; } .detail h3 { color: lime; }', styles.base_sheet())
        # The color of its text, but not what is behind it.
        self.assertEqual(sheet.look('.detail').color, (255, 0, 0, 255))
        self.assertIsNone(sheet.look('.detail').fill)
        self.assertEqual(sheet.look('.detail .stat').fill, (0, 255, 0, 255))
        self.assertEqual(sheet.look('.detail .note').color, (255, 0, 0, 255))
        self.assertIsNone(sheet.look('.detail .mark').color)
        self.assertEqual(sheet.look('.build h3').color, (255, 0, 0, 255))

    def test_states_of_a_card(self):
        with theme.using(styles.Style('Cover Story', 'Test', '.picker .card.on { background: lime; } .picker .card { display: none; }')):
            parts = sections.Sections('.picker', Image.new('RGB', (40, 20)), 1, ('#ffffff', '#000000'))
            self.assertTrue(parts.box('.card', 0, 0, 20, 20, None, '#ff0000', states=('on',)))
            self.assertEqual(parts.known()['.picker .card'].fill, (255, 0, 0, 255))
            self.assertTrue(parts.box('.card', 20, 0, 20, 20, None, '#0000ff'))
        self.assertEqual(parts.im.getpixel((5, 5)), (0, 255, 0))
        # How it looks without a state counts first.
        self.assertEqual(parts.known()['.picker .card'].fill, (0, 0, 255, 255))

    def test_cards_say_which_art_they_are_for(self):
        class Picker(art_picker.ArtPicker):
            look, art_page = None, 0
            choices = [(None, 'Default', 'owned', None), ('Veil', 'Veil', 'owned', Image.new('RGBA', (20, 40), 'teal')), (portraits.OWN, 'Your own picture', 'own', Image.new('RGBA', (20, 40), 'teal'))]
        tone = dict.fromkeys(('back', 'strip', 'on', 'line'), '#000000') | dict.fromkeys(('fg', 'muted', 'edge'), '#ffffff') | dict(radius=0, name=sections.F, note=sections.F)
        for text in ('', '.picker .card { background: lime; border-radius: 4px; }'):
            with theme.using(styles.Style('Cover Story', 'Test', text)):
                im = Image.new('RGB', (600, 500))
                spots = Picker().draw_cards(im, 1, 0, 0, 600, 500, sections.Sections('.picker', im, 1, ('#ffffff', '#000000')), tone)
            self.assertEqual([key[2] for *_, key in spots if key[:2] == ('art', 'wear')], [None, 'Veil', portraits.OWN])

    def test_hard_to_read(self):
        for text, count in (('.build .stat { color: #111111; background: black; }', 1), ('.build .stat { color: #111111; }', 0), ('.build .stat { color: white; background: black; }', 0)):
            found = {words for _, words in styles.checks(styles.Style('Cover Story', 'Test', text)) if '.build' in words}
            self.assertEqual(len(found), count * 2, text)

class Pages(unittest.TestCase):
    """Activity, Import, Settings and Review."""

    def test_nothing_changes_until_a_style_says_so(self):
        # What the rest of the app looks like says nothing about these pages, except for their buttons.
        sheet = css.Sheet('.window { color: lime; } .agent { background: red; } .button { color: red; }', styles.base_sheet())
        for part in css.PARTS:
            if css.area(part.selector) not in ('.activity', '.import', '.settings', '.review', '.dialog'):
                continue
            look = sheet.look(part.selector)
            self.assertEqual(look.get('color'), (255, 0, 0, 255) if part.parent == '.button' else None, part.selector)

    def test_every_part_is_listed_once_under_its_page(self):
        for area in css.AREAS:
            found = []
            def add(parent):
                for p in css.PARTS:
                    if css.within(p.selector) == parent and css.area(p.selector) == area:
                        found.append(p.selector)
                        add(p.selector)
            add('')
            self.assertEqual(sorted(found), sorted(p for p in css.PART if css.area(p) == area))
            self.assertEqual(found[0], area)

    def test_round_corners_are_the_same_at_every_size(self):
        # Large boxes are put together from their corners, which must look as if they were drawn whole.
        for size in ((40, 30), (41, 90), (300, 120)):
            for r in (1, 7.5, 9, 15):
                whole = boxes._mask(*size, r)
                self.assertEqual(boxes.mask(*size, r).tobytes(), whole.tobytes(), (size, r))

    def test_plain_parts(self):
        def problems(text):
            return len(css.Sheet(text, styles.base_sheet()).problems)
        for part in ('.settings', '.settings .button', '.activity .log', '.review', '.review .flag', '.dialog', '.dialog .field'):
            self.assertEqual(problems(part + ' { background: red; }'), 0, part)
            self.assertEqual(problems(part + ' { background: linear-gradient(red, blue); }'), 1, part)
            self.assertEqual(problems(part + ' { border-radius: 4px; }'), 1, part)
        self.assertEqual(problems('.activity .panel { background: linear-gradient(red, blue); border-radius: 4px; }'), 0)

    def test_nothing_on_the_small_windows_can_be_hidden(self):
        for part in css.PARTS:
            if css.area(part.selector) == '.dialog':
                sheet = css.Sheet(part.selector + ' { display: none; }', styles.base_sheet())
                self.assertEqual(len(sheet.problems), 1, part.selector)

    def test_small_windows_have_their_own_progress_bar(self):
        sheet = css.Sheet('.dialog .meter { color: red; }\n.dialog { color: blue; }', styles.base_sheet())
        self.assertEqual(sheet.look('.dialog .meter').color, (255, 0, 0, 255))
        self.assertEqual(sheet.look('.dialog .note').color, (0, 0, 255, 255))
        self.assertNotEqual(sheet.look('.meter').color, (255, 0, 0, 255))

    def test_every_kind_of_widget_on_the_small_windows_has_a_part(self):
        for style in styles.BUILT_IN.values():
            with theme.using(style, True):
                for kind, (part, *_) in dialogs.looks(style.design, True).items():
                    self.assertIn(('.dialog ' + part).strip(), css.PART, kind)

    def test_what_a_page_is_for_cannot_be_hidden(self):
        sheet = css.Sheet('.import .note { display: none; }\n.import .row { display: none; }\n.settings .field { display: none; }', styles.base_sheet())
        self.assertEqual([p.line for p in sheet.problems], [2, 3])

    def test_lines_and_switches_keep_their_color(self):
        sheet = css.Sheet('.settings { color: red; }', styles.base_sheet())
        self.assertEqual(sheet.look('.settings .note').color, (255, 0, 0, 255))
        self.assertIsNone(sheet.look('.settings .line').color)
        self.assertIsNone(sheet.look('.settings .switch').color)

    def test_review_is_a_page_and_a_state(self):
        sheet = css.Sheet('.review { color: red; }\n.review .flag.on { color: blue; }\n.light .review .note { color: lime; }\n.agent.review { color: lime; }', styles.base_sheet())
        self.assertEqual(sheet.problems, [])
        self.assertEqual(sheet.look('.review .who').color, (255, 0, 0, 255))
        self.assertEqual(sheet.look('.review .flag .name', ('on',)).color, (0, 0, 255, 255))
        self.assertEqual(sheet.look('.agent .name', ('review',)).color, (0, 255, 0, 255))
        self.assertNotEqual(sheet.look('.agent .name').color, (0, 255, 0, 255))
        new = css.put('', '.review .field.flagged', 'color', 'blue')
        self.assertEqual(css.get(new, '.review .field.flagged', 'color'), 'blue')

    def test_every_page_can_be_imported_first(self):
        # Settings opens the Style Editor, and the editor shows Settings.
        for name in ('settings_view', 'review_editor', 'style_editor', 'page_preview'):
            code = f'import sys; sys.path.insert(0, {str(ROOT / "src")!r}); import agent_scanner.ui.{name}'
            self.assertEqual(subprocess.run([sys.executable, '-c', code], capture_output=True).returncode, 0, name)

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
