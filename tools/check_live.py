#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Controleert na een publicatie of de live site geen lege of ontbrekende bestanden uitlevert.

Aanleiding (december 2026): GitHub Pages leverde na een geslaagde publicatie een deel van de bestanden uit als 0 bytes met
status "200 OK", waardoor de opmaak en de meldingen wegvielen. Dat verschilde per bestand en per manier van opvragen
(met of zonder gzip), dus we vragen elk adres op beide manieren op.

Welke adressen: elke pagina zoals een bezoeker hem opent (/, /wolven, ...), alle scripts, stijlbladen en data die in die
pagina's staan (met ?v=...), plus robots.txt en sitemap.xml.

  python3 tools/check_live.py --root _site                 # controleert https://wildkaart.rlode.nl/
  python3 tools/check_live.py --root . --base http://localhost:8000/

Exit 0 = alles gevuld, exit 1 = er is iets leeg of niet op te halen (na een paar pogingen).
"""
import argparse
import gzip
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

BASE = 'https://wildkaart.rlode.nl/'
ENCODINGS = ('gzip', 'identity')           # browsers vragen gzip; andere programma's vaak niet
REF = re.compile(r'(?:src|href)="((?:assets|data)/[^"]+)"')


def urls_to_check(root):
    """-> gesorteerde lijst adressen (relatief aan de basis) die volgens de bestanden in `root` gevuld moeten zijn."""
    urls = set()
    for page in sorted(root.glob('*.html')):
        if page.name.startswith('google'):
            continue
        if page.name != '404.html':
            urls.add('' if page.name == 'index.html' else page.stem)
        urls.update(REF.findall(page.read_text(encoding='utf-8')))
    urls.update(f for f in ('robots.txt', 'sitemap.xml') if (root / f).is_file())
    return sorted(urls)


def problem(url, encoding):
    """-> None als het adres gevuld terugkomt, anders een korte omschrijving."""
    req = urllib.request.Request(url, headers={'User-Agent': 'wildkaart-check', 'Accept-Encoding': encoding})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read()
            if body and r.headers.get('Content-Encoding') == 'gzip':
                body = gzip.decompress(body)
    except (OSError, EOFError, ValueError) as e:       # HTTPError en URLError zijn ook OSError
        return 'niet op te halen (%s)' % e
    return None if body else 'leeg (0 bytes)'


def check(base, urls, tries=3, wait=30, sleep=time.sleep):
    """-> [(adres, encoding, omschrijving)] van wat na `tries` pogingen nog steeds niet goed is."""
    todo = [(u, e) for u in urls for e in ENCODINGS]
    bad = []
    for attempt in range(tries):
        bad = []
        for u, e in todo:
            why = problem(urllib.parse.urljoin(base, u), e)
            if why:
                bad.append((u, e, why))
        if not bad or attempt == tries - 1:
            break
        sleep(wait)          # vlak na een publicatie kan het even duren voor alles er is
        todo = [(u, e) for u, e, _ in bad]
    return bad


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--root', default=str(Path(__file__).resolve().parent.parent), help='map met de gepubliceerde bestanden')
    ap.add_argument('--base', default=BASE, help='adres van de live site')
    ap.add_argument('--tries', type=int, default=3)
    ap.add_argument('--wait', type=int, default=30, help='seconden tussen de pogingen')
    args = ap.parse_args(argv)
    urls = urls_to_check(Path(args.root))
    if not urls:
        print('Geen adressen gevonden in %s: klopt --root?' % args.root)
        return 1
    bad = check(args.base, urls, args.tries, args.wait)
    if not bad:
        print('Live site in orde: %d adressen, allemaal gevuld.' % len(urls))
        return 0
    for u, e, why in bad:
        print('::warning::/%s (%s): %s' % (u, e, why))       # ::warning:: verschijnt als melding bij de run op GitHub
    print('%d van de %d opvragingen mislukt.' % (len(bad), len(urls) * len(ENCODINGS)))
    return 1


if __name__ == '__main__':
    sys.exit(main())
