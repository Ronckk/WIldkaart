#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Test van tools/check_live.py met een lokale nep-site (geen internet nodig).  Draai:  python3 tools/test_check_live.py"""
import contextlib
import gzip
import io
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_live  # noqa: E402

PAGE = '<link href="assets/a.css?v=1"><script src="data/d.js?v=2"></script>'


class Site(BaseHTTPRequestHandler):
    empty = set()        # {(pad, encoding)} dat leeg terugkomt
    missing = set()
    empty_times = {}     # pad -> zo vaak nog leeg

    def do_GET(self):
        path = self.path.split('?')[0].lstrip('/')
        enc = 'gzip' if self.headers.get('Accept-Encoding') == 'gzip' else 'identity'
        if path in self.missing:
            return self.send_error(404)
        body = b'inhoud'
        if enc == 'gzip':
            body = gzip.compress(body)
        if (path, enc) in self.empty:
            body = b''
        if self.empty_times.get(path, 0) > 0:
            self.empty_times[path] -= 1
            body = b''
        self.send_response(200)
        if enc == 'gzip' and body:
            self.send_header('Content-Encoding', 'gzip')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


class CheckLiveTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), Site)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = 'http://127.0.0.1:%d/' % cls.server.server_address[1]
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        for name in ('index.html', 'wolven.html', '404.html'):
            (cls.root / name).write_text(PAGE, encoding='utf-8')
        (cls.root / 'robots.txt').write_text('x', encoding='utf-8')

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.tmp.cleanup()

    def setUp(self):
        Site.empty, Site.missing, Site.empty_times = set(), set(), {}

    def run_check(self, **kw):
        kw.setdefault('sleep', lambda s: None)
        return check_live.check(self.base, check_live.urls_to_check(self.root), **kw)

    def test_checks_the_pages_as_visitors_open_them_and_their_files(self):
        self.assertEqual(check_live.urls_to_check(self.root), ['', 'assets/a.css?v=1', 'data/d.js?v=2', 'robots.txt', 'wolven'])

    def test_a_healthy_site_passes(self):
        self.assertEqual(self.run_check(), [])

    def test_an_empty_file_is_reported_even_if_only_one_encoding_is_empty(self):
        Site.empty = {('assets/a.css', 'gzip'), ('data/d.js', 'identity')}
        self.assertEqual([(u, e) for u, e, _ in self.run_check()], [('assets/a.css?v=1', 'gzip'), ('data/d.js?v=2', 'identity')])

    def test_a_missing_file_is_reported(self):
        Site.missing = {'wolven'}
        self.assertEqual({u for u, _, _ in self.run_check()}, {'wolven'})

    def test_a_file_that_appears_a_moment_later_is_no_problem(self):
        Site.empty_times = {'wolven': 1}
        self.assertEqual(self.run_check(), [])

    def test_exit_code(self):
        args = ['--root', str(self.root), '--base', self.base, '--wait', '0']
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(check_live.main(args), 0)
            Site.empty = {('', 'gzip')}
            self.assertEqual(check_live.main(args), 1)


if __name__ == '__main__':
    unittest.main(verbosity=2)
