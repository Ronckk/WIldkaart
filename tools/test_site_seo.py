#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SEO-controle van de statische pagina's: unieke titels en beschrijvingen, canonical en Open Graph kloppen, structured data
is geldig JSON, sitemap en robots.txt zijn compleet, interne links en ankers bestaan, en de workflow publiceert alle bestanden.

Draai:  python3 tools/test_site_seo.py
"""
import datetime
import json
import os
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = 'https://wildkaart.rlode.nl/'
# De meldpagina is bewust verborgen: geen link ernaar, niet in de sitemap, noindex. Het adres is niet te raden.
HIDDEN = 'melden-9b34b8ed9b.html'
INDEXABLE = {'index.html': '', 'wolven.html': 'wolven', 'zwijnen.html': 'zwijnen', 'herten.html': 'herten', 'overig.html': 'overig', 'voorspelling.html': 'voorspelling', 'over.html': 'over'}


NOINDEX = []     # pagina's die in menu en publicatie staan maar (nog) niet voor zoekmachines bedoeld zijn


def read(name):
    return (ROOT / name).read_text(encoding='utf-8')


def meta(s, attr, key):
    m = re.search(r'<meta %s="%s" content="([^"]*)"' % (attr, re.escape(key)), s)
    return m.group(1) if m else None


class SeoTest(unittest.TestCase):
    def test_each_indexable_page_has_complete_metadata(self):
        for page, path in INDEXABLE.items():
            s = read(page)
            with self.subTest(page=page):
                self.assertIn('<html lang="nl">', s)
                title = re.search(r'<title>([^<]*)</title>', s).group(1)
                self.assertTrue(15 <= len(title) <= 65, 'titel %d tekens: %s' % (len(title), title))
                desc = meta(s, 'name', 'description')
                self.assertTrue(70 <= len(desc) <= 165, 'beschrijving %d tekens' % len(desc))
                self.assertIn('index', meta(s, 'name', 'robots'))
                self.assertEqual(re.search(r'<link rel="canonical" href="([^"]*)"', s).group(1), BASE + path)
                self.assertEqual(meta(s, 'property', 'og:url'), BASE + path)
                self.assertEqual(meta(s, 'property', 'og:title'), title.replace('&', '&amp;') if '&' in title else title)
                self.assertEqual(meta(s, 'property', 'og:description'), desc)
                self.assertEqual(meta(s, 'name', 'twitter:description'), desc)
                self.assertTrue(meta(s, 'property', 'og:image').startswith('https://'))
                self.assertEqual(len(re.findall(r'<h1[ >]', s)), 1, 'precies één <h1>')
                for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', s, re.S):
                    self.assertEqual(json.loads(block)['@context'], 'https://schema.org')

    def test_titles_and_descriptions_are_unique(self):
        titles = [re.search(r'<title>([^<]*)</title>', read(p)).group(1) for p in INDEXABLE]
        descs = [meta(read(p), 'name', 'description') for p in INDEXABLE]
        self.assertEqual(len(set(titles)), len(titles))
        self.assertEqual(len(set(descs)), len(descs))

    def test_404_is_not_indexed(self):
        s = read('404.html')
        self.assertIn('noindex', meta(s, 'name', 'robots'))
        self.assertNotIn('rel="canonical"', s)

    def test_sitemap_lists_exactly_the_indexable_pages(self):
        ns = {'s': 'http://www.sitemaps.org/schemas/sitemap/0.9'}
        urls = {u.text for u in ET.parse(ROOT / 'sitemap.xml').getroot().findall('s:url/s:loc', ns)}
        self.assertEqual(urls, {BASE + p for p in INDEXABLE.values()})

    def test_sitemap_lastmod_is_a_valid_date_when_present(self):
        ns = {'s': 'http://www.sitemaps.org/schemas/sitemap/0.9'}
        for u in ET.parse(ROOT / 'sitemap.xml').getroot().findall('s:url', ns):
            day = u.findtext('s:lastmod', default=None, namespaces=ns)
            if day is not None:
                with self.subTest(url=u.findtext('s:loc', namespaces=ns)):
                    self.assertRegex(day, r'^\d{4}-\d{2}-\d{2}$')
                    datetime.date.fromisoformat(day)

    def test_build_sitemap_covers_exactly_the_indexable_pages(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        try:
            import build_sitemap
        finally:
            sys.path.pop(0)
        self.assertEqual({(path, page) for path, page, _ in build_sitemap.PAGES}, {(path, page) for page, path in INDEXABLE.items()})
        for _, page, data in build_sitemap.PAGES:
            for f in [page] + data:
                self.assertTrue((ROOT / f).exists(), f)
        urls = set(re.findall(r'<loc>([^<]+)</loc>', build_sitemap.build()))
        self.assertEqual(urls, {BASE + p for p in INDEXABLE.values()})

    def test_robots_points_to_the_sitemap_and_blocks_nothing(self):
        r = read('robots.txt')
        self.assertIn('Sitemap: ' + BASE + 'sitemap.xml', r)
        self.assertNotRegex(r, r'(?m)^Disallow:\s*/\s*$')

    def test_internal_links_and_anchors_exist(self):
        pages = {'', 'wolven', 'zwijnen', 'overig', 'over', 'voorspelling'}
        over_ids = set(re.findall(r'id="([^"]+)"', read('over.html')))
        scripts = sorted(str(f.relative_to(ROOT)) for f in (ROOT / 'assets').glob('*.js'))
        for name in list(INDEXABLE) + ['404.html'] + scripts:
            text = read(name)
            for href in re.findall(r'href="((?:\./|wolven|zwijnen|overig|over|voorspelling)[^"]*)"', text.replace('\\"', '"')):
                path, _, frag = href.partition('#')
                with self.subTest(page=name, href=href):
                    self.assertIn(path.replace('./', ''), pages)
                    if path == 'over' and frag:
                        self.assertIn(frag, over_ids)

    def test_workflow_publishes_every_file_the_site_needs(self):
        wf = read('.github/workflows/site.yml')
        for f in list(INDEXABLE) + ['404.html', 'robots.txt', 'sitemap.xml']:
            self.assertIn(f, wf, f + ' ontbreekt in de publicatie-stap van site.yml')
        self.assertIn('tools/build_sitemap.py', wf, 'de publicatie moet sitemap.xml met <lastmod> maken')
        self.assertIn('--stamp --assets --root _site', wf, 'de publicatie moet ?v= achter scripts en stijlbladen zetten (cache)')
        self.assertIn('fetch-depth: 0', wf, '<lastmod> komt uit de git-geschiedenis, dus de publicatie heeft de volledige geschiedenis nodig')
        for f in list(INDEXABLE) + ['404.html', 'robots.txt', 'sitemap.xml', 'assets/og-image.png']:
            self.assertTrue((ROOT / f).exists(), f)

    def test_hidden_report_page_is_published_but_not_findable(self):
        page, wf = read(HIDDEN), read('.github/workflows/site.yml')
        self.assertIn(HIDDEN, wf, 'de verborgen meldpagina moet wel gepubliceerd worden')
        self.assertIn('noindex', meta(page, 'name', 'robots'))
        self.assertNotIn('rel="canonical"', page)
        slug = HIDDEN[:-len('.html')]
        self.assertRegex(slug, r'^melden-[0-9a-f]{10}$', 'het adres moet onraadbaar blijven')
        for name in ['sitemap.xml', 'robots.txt'] + [p for p in os.listdir(ROOT) if p.endswith('.html') and p != HIDDEN]:
            self.assertNotIn(slug, read(name), name + ' mag niet naar de verborgen pagina verwijzen')
        for js in (ROOT / 'assets').glob('*.js'):
            self.assertNotIn(slug, js.read_text(encoding='utf-8'), js.name)
        self.assertNotIn('melden?', ''.join(read(p) for p in INDEXABLE), 'geen publieke meldlinks op de site')
        self.assertNotIn('reportCta', ''.join(read(p) for p in INDEXABLE))

    def test_hidden_page_uses_the_forms_and_columns_the_sync_reads(self):
        js = read('assets/site.js')
        forms = dict(re.findall(r"(zichtmelding|aanval):\s*\{[^}]*?url:'([^']+)'", js))
        self.assertEqual(set(forms), {'zichtmelding', 'aanval'})
        # zonder JavaScript staan de directe formulierlinks in de <noscript> van de meldpagina: die horen bij dezelfde formulieren
        noscript = re.search(r'<noscript>(.*?)</noscript>', read(HIDDEN), re.S).group(1)
        self.assertEqual(set(re.findall(r'href="(https://cloud\.seatable\.io/dtable/forms/[^"]+)"', noscript)), set(forms.values()))
        # de kolommen die de kaartpagina invult moeten dezelfde zijn als die de sync leest
        lat, lon = re.search(r"PREFILL = \{ lat:'([^']+)', lon:'([^']+)' \}", js).groups()
        cols = json.loads(read('tools/seatable.config.json'))['columns']
        self.assertIn(lat.lower(), [c.lower() for c in cols['lat']])
        self.assertIn(lon.lower(), [c.lower() for c in cols['lon']])

    def test_search_console_verification_file_is_published_unchanged(self):
        """Google Search Console controleert of dit bestand op de site staat, met precies deze inhoud."""
        name = 'google3490471582df8f40.html'
        self.assertEqual(read(name).strip(), 'google-site-verification: ' + name)
        self.assertIn(name, read('.github/workflows/site.yml'), 'de publicatie moet het verificatiebestand meenemen')

    def test_site_is_one_light_theme_with_the_colours_in_one_place(self):
        """Geen licht/donker-schakelaar; alle kleurdefinities staan in assets/tokens.css en nergens anders."""
        css = {f: read('assets/' + f) for f in os.listdir(ROOT / 'assets') if f.endswith('.css')}
        self.assertIn('tokens.css', css)
        for name, text in css.items():
            with self.subTest(css=name):
                for gone in ('prefers-color-scheme', 'data-theme', 'theme-toggle', 'icon-moon'):
                    self.assertNotIn(gone, text)
                if name != 'tokens.css':
                    self.assertNotRegex(text, r'(?m)^\s*--[a-z0-9-]+\s*:', name + ' mag geen eigen kleurvariabelen definiëren')
        self.assertFalse((ROOT / 'assets' / 'species.css').exists(), 'species.css is opgegaan in base.css')
        for page in list(INDEXABLE) + ['404.html', HIDDEN]:
            s = read(page)
            with self.subTest(page=page):
                self.assertNotIn('themeToggle', s)
                self.assertNotIn('wolvenkaart-theme', s)
                self.assertNotIn('prefers-color-scheme', s)
                self.assertLess(s.index('assets/tokens.css'), s.index('assets/base.css'), 'tokens.css moet vóór base.css')
                self.assertLess(s.index('assets/base.css'), s.index('assets/shell.css'))

    def test_every_page_has_a_strict_content_security_policy(self):
        """GitHub Pages kan geen headers sturen, dus het beleid staat als <meta> in elke pagina (zonder frame-ancestors: dat werkt alleen als header)."""
        for page in list(INDEXABLE) + ['404.html', HIDDEN]:
            s = read(page)
            with self.subTest(page=page):
                csp = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]*)"', s).group(1)
                self.assertIn("default-src 'self'", csp)
                self.assertIn("script-src 'self'", csp)
                self.assertIn("object-src 'none'", csp)
                self.assertNotRegex(csp, r"script-src[^;]*'unsafe-(inline|eval)'")
                self.assertNotIn('frame-ancestors', csp)
                self.assertIn('<meta name="referrer" content="strict-origin-when-cross-origin">', s)
                # het beleid verbiedt inline scripts en handlers: ze mogen er dan ook niet in staan
                self.assertNotRegex(s, r'<script(?![^>]*\b(src|type)=)[^>]*>')
                self.assertNotRegex(s, r'\son[a-z]+="')

    def test_security_txt_is_published_and_not_expired(self):
        txt = read('.well-known/security.txt')
        self.assertRegex(txt, r'(?m)^Contact: (https://|mailto:)')
        expires = re.search(r'(?m)^Expires: (\d{4}-\d{2}-\d{2})', txt).group(1)
        self.assertGreater(datetime.date.fromisoformat(expires), datetime.date.today(), 'security.txt is verlopen: verleng Expires (maximaal een jaar vooruit)')
        self.assertIn('cp -r .well-known _site/', read('.github/workflows/site.yml'))

    def test_font_is_served_from_the_site_and_preloaded(self):
        font = ROOT / 'assets' / 'fonts' / 'atkinson-hyperlegible-next-latin.woff2'
        self.assertTrue(font.exists())
        self.assertEqual(font.read_bytes()[:4], b'wOF2', 'geen geldig woff2-bestand')
        tokens = read('assets/tokens.css')
        self.assertIn('@font-face', tokens)
        self.assertIn('fonts/atkinson-hyperlegible-next-latin.woff2', tokens)
        self.assertIn('"Atkinson Hyperlegible Next"', tokens)
        for page in list(INDEXABLE) + ['404.html', HIDDEN]:
            self.assertIn('<link rel="preload" href="assets/fonts/atkinson-hyperlegible-next-latin.woff2" as="font" type="font/woff2" crossorigin>', read(page), page)

    def test_every_page_has_a_skip_link_a_main_landmark_and_a_menu_button(self):
        for page in list(INDEXABLE) + ['404.html', HIDDEN]:
            s = read(page)
            with self.subTest(page=page):
                self.assertIn('<a class="skip-link" href="#main">Ga naar de inhoud</a>', s)
                self.assertEqual(s.count('<main class="page" id="main">'), 1)
                self.assertIn('id="navToggle"', s)
                self.assertIn('aria-controls="siteNav"', s)
                self.assertIn('assets/nav.js', s)

    def test_report_types_have_a_shape_not_only_a_colour(self):
        """Kleur is nooit de enige aanwijzing: elk type melding heeft een vorm in legenda, filter, kaart en lijst."""
        for page in list(INDEXABLE) + ['404.html']:
            self.assertNotRegex(read(page), r'class="swatch" style="background:var\(--(s-|pal-4)', page + ': legenda zonder vorm')
        base = read('assets/base.css')
        for cls in ('sw-zicht', 'sw-aanval', 'sw-jonkies', 'sw-overig'):
            self.assertIn('.' + cls, base)
        self.assertIn('rt-type-jonkies', read('assets/home.css'))
        base_js = read('assets/map-base.js')
        for shape in ('circle', 'diamond', 'triangle', 'square'):
            self.assertIn(shape, base_js)
        # de lijst op de homepage wordt ook door de sync vooraf geschreven: dezelfde klassen als home-stats.js
        sync = read('tools/seatable_sync.py')
        self.assertIn("'jonkies': 'jonkies'", sync)
        self.assertIn("rt-type-' + ({ zichtmelding:'zicht', aanval:'aanval', jonkies:'jonkies' }", read('assets/home-stats.js'))

    def test_menu_and_footer_match_the_shared_template(self):
        import subprocess, sys
        r = subprocess.run([sys.executable, str(ROOT / 'tools' / 'build_shell.py'), '--check'], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_forecast_page_loads_the_model_and_its_data(self):
        s = read('voorspelling.html')
        for src in ('data/wolven-data.js', 'assets/site.js', 'assets/risk-model.js', 'assets/vendor/leaflet/leaflet.js', 'assets/voorspelling-page.js'):
            self.assertIn('src="%s' % src, s, src)
        self.assertTrue(s.index('assets/site.js') < s.index('assets/risk-model.js') < s.index('assets/voorspelling-page.js'))
        self.assertIn('voorspelling.html', read('.github/workflows/site.yml'))

    def test_wolven_submenu_links_to_the_forecast_page_on_every_page(self):
        for page in list(INDEXABLE) + ['404.html'] + NOINDEX:
            with self.subTest(page=page):
                s = read(page)
                self.assertEqual(len(re.findall(r'<a href="voorspelling" class="nav-sub-link"', s)), 1)
                self.assertIn('Submenu van Wolven', s)

    def test_every_page_links_the_shell_stylesheet_and_has_both_blocks(self):
        for page in list(INDEXABLE) + ['404.html']:
            s = read(page)
            with self.subTest(page=page):
                self.assertIn('href="assets/shell.css"', s)
                for marker in ('shell:nav', 'shell:footer'):
                    self.assertEqual(s.count('<!-- %s -->' % marker), 1)
                    self.assertEqual(s.count('<!-- /%s -->' % marker), 1)

    def test_pages_load_fonts_and_leaflet_from_the_site_itself(self):
        """Privacy en snelheid: geen verbinding met Google Fonts of unpkg; alleen de kaarttegels komen van een externe dienst.
        Het enige lettertypebestand is Atkinson Hyperlegible Next, van de site zelf (zie test_font_is_served_from_the_site_and_preloaded)."""
        for page in list(INDEXABLE) + ['404.html']:
            s = read(page)
            with self.subTest(page=page):
                for host in ('fonts.googleapis.com', 'fonts.gstatic.com', 'unpkg.com'):
                    self.assertNotIn(host, s)
                self.assertEqual(set(re.findall(r'assets/fonts/([\w.-]+)', s)), {'atkinson-hyperlegible-next-latin.woff2'})
        for page in ('index.html', 'wolven.html', 'zwijnen.html', 'herten.html', 'overig.html'):
            s = read(page)
            self.assertIn('src="assets/vendor/leaflet/leaflet.js"', s, page)
            self.assertIn('href="assets/vendor/leaflet/leaflet.css"', s, page)
        for f in ('leaflet.js', 'leaflet.css', 'LICENSE', 'images/layers.png', 'images/marker-icon.png'):
            self.assertTrue((ROOT / 'assets' / 'vendor' / 'leaflet' / f).exists(), f)

    def test_every_local_asset_a_page_references_exists(self):
        for page in list(INDEXABLE) + ['404.html']:
            s = read(page)
            for ref in re.findall(r'(?:src|href)="(assets/[^"?#]+)', s):
                with self.subTest(page=page, ref=ref):
                    self.assertTrue((ROOT / ref).exists(), ref)
        for css in (ROOT / 'assets').glob('*.css'):
            for ref in re.findall(r'url\(["\']?(?!data:|https?:|#)([^)"\']+)', css.read_text(encoding='utf-8')):
                with self.subTest(css=css.name, ref=ref):
                    self.assertTrue((css.parent / ref).exists(), ref)

    def test_pages_keep_css_and_scripts_in_assets(self):
        """De opmaak en de scripts staan in assets/ (gedeeld en gecachet); in de pagina blijft alleen kleine inline-code."""
        for page in list(INDEXABLE) + ['404.html']:
            s = read(page)
            with self.subTest(page=page):
                self.assertNotIn('<style', s, 'zet CSS in een bestand in assets/')
                for body in re.findall(r'<script>(.*?)</script>', s, re.S):
                    self.assertLess(len(body), 600, 'inline script te groot; zet het in assets/')


if __name__ == '__main__':
    unittest.main(verbosity=2)
