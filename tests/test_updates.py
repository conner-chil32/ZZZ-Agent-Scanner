"""The update check and download. Nothing here goes online."""
import hashlib
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest import mock

from agent_scanner import updates

FILE = b'installer' * 1000
URL = 'https://github.com/conner-chil32/ZZZ-Agent-Scanner/releases/download/v2.0.0/'

def release(tag, **extra):
    name = f'AgentScanner-{tag.lstrip("v.")}-{updates.SETUP}'
    return {'tag_name': tag, 'assets': [{'name': name, 'browser_download_url': URL + name, 'size': len(FILE),
                                         'digest': 'sha256:' + hashlib.sha256(FILE).hexdigest()}], **extra}

class Updates(unittest.TestCase):
    def newest(self, *releases, current='1.0.0'):
        return updates.newest(list(releases), updates.SETUP, current)

    def test_versions_compare_as_numbers(self):
        self.assertEqual(self.newest(release('v1.9.0'), release('v1.10.0')).version, '1.10.0')
        self.assertIsNone(self.newest(release('v1.0.0')))
        self.assertIsNone(self.newest(release('v2.0.0', draft=True)))
        self.assertIsNone(updates.number('nightly'))

    def test_a_file_needs_a_checksum_and_a_github_address(self):
        self.assertTrue(self.newest(release('v2.0.0')).url)
        for field, value in (('digest', None), ('browser_download_url', 'https://example.com/file.exe')):
            data = release('v2.0.0')
            data['assets'][0][field] = value
            with self.subTest(field):
                found = self.newest(data)
                self.assertEqual((found.version, found.url), ('2.0.0', ''))

    def test_allowed_addresses(self):
        self.assertTrue(updates.allowed(URL))
        for url in ('http://github.com/x', 'https://github.com.example.com/x', 'https://example.com/github.com'):
            self.assertFalse(updates.allowed(url), url)

    def test_download(self):
        found = self.newest(release('v2.0.0'))
        for body, good in ((FILE, True), (FILE[:-1], False), (FILE[:-1] + b'!', False), (FILE + b'!', False)):
            with self.subTest(size=len(body), good=good), tempfile.TemporaryDirectory() as folder, \
                    mock.patch.object(updates, 'fetch', return_value=BytesIO(body)):
                if good:
                    self.assertEqual(updates.download(found, into=folder).read_bytes(), FILE)
                else:
                    with self.assertRaises(updates.UpdateError):
                        updates.download(found, into=folder)
                    self.assertEqual(list(Path(folder).iterdir()), [])
