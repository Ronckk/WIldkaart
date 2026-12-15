#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Menubalk en voettekst: één sjabloon voor alle pagina's.

Elke pagina heeft twee blokken tussen markeringen:
    <!-- shell:nav --> ... <!-- /shell:nav -->
    <!-- shell:footer --> ... <!-- /shell:footer -->
Dit script schrijft daar de menubalk en voettekst in (met de juiste actieve pagina en de eigen voetnoten van die pagina).
Pas je iets aan in het sjabloon hieronder, draai dan dit script; niet met de hand in de pagina's wijzigen.

  python3 tools/build_shell.py            # schrijf alle pagina's bij
  python3 tools/build_shell.py --check    # alleen controleren (exit 1 als een pagina achterloopt); draait ook in de tests
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

PLACE_NOTE = ('De plaatsnaam wordt automatisch bepaald op basis van de locatie die de melder heeft aangegeven; de stip staat op die '
              'aangegeven plek. Meerdere meldingen op precies dezelfde plek vormen samen één bolletje ter grootte van het aantal; '
              'klik erop voor de volledige lijst.')

# pagina -> welk menu-item actief is, en de eigen voetnoten van die pagina (ruwe HTML)
PAGES = {
    'index.html':   {'active': 'home',    'notes': []},
    'wolven.html':  {'active': 'wolven',  'notes': ['<div>Klopt er iets niet? Laat het ons weten via <a href="over#contact">Over deze site</a>.</div>']},
    'zwijnen.html': {'active': 'zwijnen', 'notes': ['<div>%s</div>' % PLACE_NOTE]},
    'herten.html':  {'active': 'herten',  'notes': ['<div>%s</div>' % PLACE_NOTE]},
    'overig.html':  {'active': 'overig',  'notes': ['<div>%s</div>' % PLACE_NOTE]},
    'over.html':    {'active': None,      'notes': []},
    '404.html':     {'active': None,      'notes': []},
    'melden-9b34b8ed9b.html':  {'active': None,      'notes': []},
    'voorspelling.html': {'active': 'voorspelling', 'notes': []},
}

MENU = [('home', 'Home', './'), ('wolven', 'Wolven', 'wolven'), ('zwijnen', 'Zwijnen', 'zwijnen'), ('herten', 'Herten', 'herten')]

# submenu's onder een hoofditem: hoofditem -> [(sleutel, label, adres)]
SUBMENU = {'wolven': [('voorspelling', 'Voorspelling', 'voorspelling')]}


def nav_html(active):
    def item(key, label, href):
        subs = SUBMENU.get(key, [])
        in_sub = any(active == k for k, _, _ in subs)      # we zijn op een subpagina: het hoofditem is "ouder" van de huidige pagina
        if active == key:
            link = '<button type="button" class="nav-link active" aria-current="page">%s</button>' % label
        else:
            link = '<a href="%s" class="nav-link">%s</a>' % (href, label)
        if not subs:
            return link
        sub_id = 'navSub-' + key
        lis = '\n          '.join(
            '<li><a href="%s" class="nav-sub-link"%s>%s</a></li>' % (h, ' aria-current="page"' if active == k else '', l) for k, l, h in subs)
        return ('<div class="nav-item has-sub%s">\n        %s\n'
                '        <button type="button" class="nav-sub-toggle" aria-label="Submenu van %s" aria-expanded="false" aria-controls="%s"><span aria-hidden="true">&#9662;</span></button>\n'
                '        <ul class="nav-sub" id="%s" hidden>\n          %s\n        </ul>\n      </div>'
                % (' active' if (active == key or in_sub) else '', link, label, sub_id, sub_id, lis))
    links = [item(*m) for m in MENU]
    links.append(item('overig', 'Overig', 'overig'))
    return '''<a class="skip-link" href="#main">Ga naar de inhoud</a>
<header class="site-header"><div class="site-header-inner">
  <a class="brand" href="./"><span class="brand-mark" aria-hidden="true"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#ffffff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 21s-7-6.2-7-11a7 7 0 0 1 14 0c0 4.8-7 11-7 11z"/><circle cx="12" cy="10" r="2.5"/></svg></span><span class="brand-name">Wilde Dieren in Kaart</span></a>
  <button type="button" class="nav-toggle" id="navToggle" aria-label="Menu" aria-expanded="false" aria-controls="siteNav"><svg class="icon-open" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg><svg class="icon-close" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg></button>
  <nav class="navbar" id="siteNav" aria-label="Hoofdmenu">
    <div class="nav-links">
      %s
    </div>
  </nav>
</div></header>''' % '\n      '.join(links)


def footer_html(notes):
    ext = 'target="_blank" rel="noopener noreferrer"'
    notes_html = ''
    if notes:
        notes_html = '\n    <div class="footer-notes">\n      %s\n    </div>' % '\n      '.join(notes)
    return '''<footer class="site-footer"><div class="site-footer-inner">
    <div class="footer-cols">
      <div class="footer-col footer-brand">
        <p class="fb-name">Wilde Dieren in Kaart</p>
        <p>Gecontroleerde meldingen van wolven, zwijnen, herten en andere wilde dieren in Nederland.</p>
      </div>
      <nav class="footer-col" aria-label="Kaarten">
        <h2>Kaarten</h2>
        <ul>
          <li><a href="./">Home</a></li>
          <li><a href="wolven">Wolven</a></li>
          <li><a href="voorspelling">Voorspelling wolf</a></li>
          <li><a href="zwijnen">Zwijnen</a></li>
          <li><a href="herten">Herten</a></li>
          <li><a href="overig">Overig</a></li>
        </ul>
      </nav>
      <nav class="footer-col" aria-label="Over de site">
        <h2>Over de site</h2>
        <ul>
          <li><a href="over">Over deze site</a></li>
          <li><a href="over#controle">Hoe controleren we meldingen?</a></li>
          <li><a href="over#bronnen">Waar komen de gegevens vandaan?</a></li>
          <li><a href="over#privacy">Privacy</a></li>
          <li><a href="over#contact">Contact</a></li>
        </ul>
      </nav>
    </div>%(notes)s
    <div class="footer-bottom">
      <div>&copy; 2026 Wilde Dieren in Kaart &middot; Gebouwd door <a href="https://rlode.nl/" %(ext)s>rlode.nl</a></div>
      <div>Kaart: <a href="https://www.openstreetmap.org/copyright" %(ext)s>OpenStreetMap</a>-bijdragers, <a href="https://carto.com/attributions" %(ext)s>CARTO</a> &middot; Plaatsnamen: <a href="https://www.pdok.nl/" %(ext)s>PDOK</a></div>
    </div>
  </div></footer>''' % {'ext': ext, 'notes': notes_html}


def block(name, inner):
    return '<!-- shell:%s -->\n%s\n<!-- /shell:%s -->' % (name, inner, name)


def render(page, cfg):
    s = (ROOT / page).read_text(encoding='utf-8')
    for name, inner in (('nav', nav_html(cfg['active'])), ('footer', footer_html(cfg['notes']))):
        pat = re.compile(r'<!-- shell:%s -->.*?<!-- /shell:%s -->' % (name, name), re.S)
        if not pat.search(s):
            raise SystemExit('%s: markering <!-- shell:%s --> ontbreekt' % (page, name))
        s = pat.sub(lambda m: block(name, inner), s, count=1)
    return s


def main(argv):
    check = '--check' in argv
    stale = []
    for page, cfg in PAGES.items():
        new = render(page, cfg)
        old = (ROOT / page).read_text(encoding='utf-8')
        if new != old:
            stale.append(page)
            if not check:
                (ROOT / page).write_text(new, encoding='utf-8')
    if check:
        if stale:
            print('Loopt achter op het sjabloon: %s. Draai: python3 tools/build_shell.py' % ', '.join(stale))
            return 1
        print('Menubalk en voettekst zijn overal gelijk aan het sjabloon.')
        return 0
    print('Bijgewerkt: %s' % (', '.join(stale) if stale else 'niets (alles was al gelijk)'))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
