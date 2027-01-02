#!/usr/bin/env python3
# =============================================================================
# ERNTE: EIN MANIFEST, KEINE BILDER
#
# Holt von iNaturalist die Fotos, die als Trainingsdaten benutzt werden duerfen,
# und schreibt NUR ein Manifest: Art, Lizenz, Urheber, Beobachtungsseite, URL.
# Die Bilder selbst kommen nie ins Repo. Damit wird nichts weiterverbreitet,
# und die Herkunft jedes einzelnen Fotos bleibt nachweisbar.
#
# Jedes Foto wird auf SEINE EIGENE Lizenz geprueft. photo_license= filtert die
# BEOBACHTUNG - eine Beobachtung kann ueber ihr zweites Bild qualifizieren,
# waehrend das erste "all rights reserved" ist.
#
# Ein Foto ohne nennbaren Urheber wird verworfen. CC BY und CC BY-SA verlangen
# die Namensnennung; was nicht zugeordnet werden kann, ist nicht benutzbar.
#
# DREI DINGE, DIE EINEN LANGEN LAUF SONST KIPPEN:
#   * iNaturalist drosselt. Jede Abfrage wird bis zu RETRIES-mal wiederholt,
#     mit gedeckeltem Warten - nie unbegrenzt.
#   * Das Manifest wird erst am Ende an seinen Platz geschoben. Ein Absturz
#     hinterlaesst damit kein halbes Manifest, das die Pruefung besteht.
#   * taxon_name trifft nicht immer. Weicht die gelieferte Art von der
#     angefragten ab, steht das am Ende im Bericht.
# =============================================================================
import argparse, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request

API = 'https://api.inaturalist.org/v1/observations'
UA = ('vta-field-app/1.0 (https://anayana.github.io/vta/; '
      'tree inspection teaching app)')

# Nur diese drei. Kein NC, kein ND - ein NC-Bild macht ein verkauftes
# Produkt angreifbar, ein ND-Bild verbietet die Bearbeitung.
OK = {'cc0': 'CC0', 'cc-by': 'CC BY', 'cc-by-sa': 'CC BY-SA'}

RETRIES = 5          # hoechstens so oft, dann gibt die Seite auf
WAIT_CAP = 60        # Sekunden, Obergrenze fuer eine einzelne Wartezeit
MAX_PAGES = 25       # harte Schranke, damit keine Seitenschleife laeuft


def norm_name(n):
    """iNaturalist schreibt Hybriden mit dem echten Mal-Zeichen (U+00D7), eine
    von Hand gepflegte Liste mit einem ASCII-x. Ohne diese Angleichung waeren
    im echten Lauf alle 200 Platanen durchgefallen."""
    return (n or '').replace('\u00d7', 'x').replace('  ', ' ').strip().lower()


def accepts(sci, also):
    """Nimmt die Art selbst, ihre Unterarten und ausdruecklich genannte
    Synonyme an - und nichts sonst. Ein Bild unter falschem Namen ist als
    Trainingsbild schaedlicher als ein fehlendes."""
    ok = [norm_name(sci)] + [norm_name(x) for x in also if x.strip()]

    def take(got):
        g = norm_name(got)
        if not g:
            return True                   # ohne Angabe glauben wir der Abfrage
        return any(g == k or g.startswith(k + ' ') for k in ok)
    return take


def species(path):
    if not os.path.exists(path):
        raise SystemExit('Artenliste fehlt: %s' % path)
    out = []
    with open(path, encoding='utf-8') as f:
        for line in f:
            line = line.rstrip('\n')
            if not line.strip() or line.lstrip().startswith('#'):
                continue
            part = line.split('\t')
            if len(part) < 3:
                continue
            also = part[3].split(',') if len(part) > 3 else []
            out.append((part[0].strip(), part[1].strip(), part[2].strip(), also))
    if not out:
        raise SystemExit('Artenliste ist leer: %s' % path)
    return out


def who_from(photo, obs):
    """'(c) Some Name, some rights reserved (CC BY)' -> 'Some Name'.

    Ein CC0-Bild traegt oft gar keinen Namen; dann kommt die Nennung vom
    Beobachter. Was nie passieren darf: eine Nennung, die "no rights reserved"
    lautet, als waere das jemandes Name."""
    att = (photo.get('attribution') or '').strip()
    m = re.match(r'^\(c\)\s*(.+?),\s*(?:some|no|all)\s+rights', att, re.I)
    name = (m.group(1) if m else att).strip()
    if not name or re.search(r'rights reserved|^uploaded by$', name, re.I):
        u = obs.get('user') or {}
        name = (u.get('name') or u.get('login') or '').strip()
    return name


def rows_from(payload, sci, de, group, take=None):
    """Eine API-Antwort -> Manifestzeilen. Getrennt, damit sie ohne Netz
    gegen eine gespeicherte Antwort geprueft werden kann."""
    if take is None:
        take = accepts(sci, [])
    rows = []
    skip = {'licence': 0, 'author': 0, 'url': 0, 'taxon': 0}
    other = {}
    for o in payload.get('results', []):
        got = ((o.get('taxon') or {}).get('name') or '').strip()
        # taxon_name zieht Unterarten UND Hybriden mit herein. "Pinus nigra
        # nigra" ist noch diese Art, "Quercus x rosacea" ist es nicht - und ein
        # Bild, das unter dem falschen Namen ins Training geht, ist schlimmer
        # als ein fehlendes.
        if not take(got):
            other[got] = other.get(got, 0) + 1
            skip['taxon'] += len(o.get('photos') or [])
            continue
        for p in (o.get('photos') or []):
            lic = (p.get('license_code') or '').lower()
            if lic not in OK:
                skip['licence'] += 1
                continue
            url = (p.get('url') or '').replace('/square.', '/large.')
            if not url:
                skip['url'] += 1
                continue
            name = who_from(p, o)
            if not name:
                skip['author'] += 1
                continue
            rows.append({
                'sci': sci, 'de': de, 'group': group,
                'photo_id': str(p.get('id') or ''),
                'obs_id': str(o.get('id') or ''),
                'url': url, 'licence': OK[lic], 'by': name,
                'page': o.get('uri') or '', 'taxon': got,
                'organ': 'unknown',
            })
    return rows, skip, other


def get(url, fetch=None, sleep=time.sleep):
    """Eine Abfrage mit begrenztem Backoff. fetch/sleep sind einsetzbar,
    damit der Selbsttest das ohne Netz und ohne Warten pruefen kann."""
    if fetch is None:
        def fetch(u):
            req = urllib.request.Request(u, headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
    last = None
    for k in range(RETRIES):
        try:
            return fetch(url)
        except urllib.error.HTTPError as e:
            last = e
            if e.code not in (429, 500, 502, 503, 504):
                raise                       # 404 o.ae. wiederholt man nicht
            wait = min(WAIT_CAP, 2 ** k * 2)
            print('    HTTP %d - warte %ds (%d/%d)' % (e.code, wait, k + 1, RETRIES))
        except Exception as e:
            last = e
            wait = min(WAIT_CAP, 2 ** k * 2)
            print('    %s - warte %ds (%d/%d)'
                  % (type(e).__name__, wait, k + 1, RETRIES))
        if k < RETRIES - 1:
            sleep(wait)
    raise last


def harvest(sci, de, group, want, per_page=200, fetch=None,
            sleep=time.sleep, also=None):
    rows, page, seen, other = [], 1, set(), {}
    take = accepts(sci, also or [])
    while len(rows) < want and page <= MAX_PAGES:
        q = urllib.parse.urlencode({
            'taxon_name': sci, 'quality_grade': 'research',
            'photo_license': 'cc0,cc-by,cc-by-sa', 'photos': 'true',
            'order_by': 'votes', 'per_page': per_page, 'page': page,
        })
        try:
            payload = get(API + '?' + q, fetch=fetch, sleep=sleep)
        except Exception as e:
            print('    Seite %d endgueltig fehlgeschlagen: %s' % (page, e))
            break
        if not payload.get('results'):
            break
        got, skip, oth = rows_from(payload, sci, de, group, take)
        for k, v in oth.items():
            other[k] = other.get(k, 0) + v
        fresh = 0
        for r in got:
            if r['photo_id'] in seen:
                continue
            seen.add(r['photo_id'])
            rows.append(r)
            fresh += 1
        print('    Seite %d: %d neu, verworfen %d Lizenz / %d ohne Urheber'
              ' / %d andere Art' % (page, fresh, skip['licence'],
                                    skip['author'], skip['taxon']))
        if fresh == 0 and page > 1:
            break                      # keine neuen mehr, weiterblaettern zwecklos
        page += 1
        sleep(1.1)                     # iNaturalist bittet um hoechstens 1/s
    return rows[:want], other


def dedupe_across(per_species_rows):
    """photo_id -> unter welchen Arten es auftauchte. Was unter mehr als einer
    auftaucht, wird ueberall verworfen: ein Bild mit zwei Artnamen ist als
    Trainingsbild wertlos und als falsches Etikett schaedlich."""
    where = {}
    for sci, rows in per_species_rows:
        for r in rows:
            where.setdefault(r['photo_id'], set()).add(sci)
    clashes = {p: n for p, n in where.items() if len(n) > 1}
    kept, seen = [], set()
    for sci, rows in per_species_rows:
        for r in rows:
            pid = r['photo_id']
            if pid in clashes or pid in seen:
                continue
            seen.add(pid)
            kept.append(r)
    return kept, clashes


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--species', default='ml/species.tsv')
    ap.add_argument('--out', default='ml/manifest.jsonl')
    ap.add_argument('--per-species', type=int, default=400)
    ap.add_argument('--only', default='', help='nur diese Art (wiss. Name)')
    ap.add_argument('--selftest', action='store_true')
    a = ap.parse_args(argv)

    if a.selftest:
        return selftest()
    if a.per_species < 1:
        raise SystemExit('--per-species muss mindestens 1 sein')

    sp = species(a.species)
    only = a.only.strip()                       # der Workflow reicht "" durch
    if only:
        sp = [s for s in sp if s[0].lower() == only.lower()]
        if not sp:
            raise SystemExit('Art "%s" steht nicht in %s' % (only, a.species))

    tmp = a.out + '.part'
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    total, empty, mismatch = 0, [], {}
    per_species_rows = []
    for sci, de, group, also in sp:
        print('=== %s (%s)' % (sci, de))
        rows, other = harvest(sci, de, group, a.per_species, also=also)
        per_species_rows.append((sci, rows))
        if not rows:
            empty.append(sci)
        if other:
            mismatch[sci] = other
        print('    -> %d Fotos' % len(rows))

    # Dasselbe Foto kann unter ZWEI Arten auftauchen, wenn sich die Abfragen
    # ueberschneiden. Welches Etikett dann stimmt, weiss niemand - also fliegt
    # es auf beiden Seiten raus, mit Namen.
    kept, clashes = dedupe_across(per_species_rows)
    with open(tmp, 'w', encoding='utf-8') as f:
        for r in kept:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    total = len(kept)
    os.replace(tmp, a.out)              # erst jetzt an seinen Platz
    if clashes:
        print('\nDOPPELT UNTER MEHREREN ARTEN - aus allen entfernt (%d Fotos):'
              % len(clashes))
        for pid, names in sorted(clashes.items())[:20]:
            print('  %s: %s' % (pid, ', '.join(sorted(names))))
        if len(clashes) > 20:
            print('  ... und %d weitere' % (len(clashes) - 20))

    print('\n%d Fotos von %d Arten in %s' % (total, len(sp) - len(empty), a.out))
    if empty:
        print('\nOHNE EIN EINZIGES FOTO (%d):' % len(empty))
        for s in empty:
            print('  ' + s)
    if mismatch:
        print('\nNAME WEICHT AB - taxon_name hat etwas anderes geliefert:')
        for s, o in sorted(mismatch.items()):
            print('  %s -> %s' % (s, ', '.join('%s (%d)' % (k, v)
                                               for k, v in sorted(o.items()))))
    if total == 0:
        print('\nABBRUCH: kein einziges Foto geerntet')
        return 1
    return 0


def selftest():
    P = {'results': [{
        'id': 1, 'uri': 'https://www.inaturalist.org/observations/1',
        'user': {'login': 'beobachter', 'name': ''},
        'taxon': {'name': 'Tilia cordata'},
        'photos': [
            {'id': 11, 'license_code': None, 'url': 'https://x/square.jpg',
             'attribution': '(c) A, all rights reserved'},
            {'id': 12, 'license_code': 'cc-by', 'url': 'https://x/square.jpg',
             'attribution': '(c) Echte Person, some rights reserved (CC BY)'},
            {'id': 13, 'license_code': 'cc-by-nc', 'url': 'https://x/square.jpg',
             'attribution': '(c) B, some rights reserved (CC BY-NC)'},
            {'id': 14, 'license_code': 'cc0', 'url': 'https://x/square.jpg',
             'attribution': 'no rights reserved'},
            {'id': 15, 'license_code': 'cc-by-nd', 'url': 'https://x/square.jpg',
             'attribution': '(c) C, some rights reserved'},
        ]}]}
    rows, skip, other = rows_from(P, 'Tilia cordata', 'Winterlinde', 'laub')
    assert [r['photo_id'] for r in rows] == ['12', '14']
    assert rows[0]['by'] == 'Echte Person'
    assert rows[1]['by'] == 'beobachter' and rows[1]['licence'] == 'CC0'
    assert all('/large.' in r['url'] for r in rows)
    assert skip['licence'] == 3 and other == {}
    print('  Lizenzauswahl: NC, ND und all-rights fliegen raus, CC0 ohne Namen')
    print('                 geht auf den Beobachter.')

    p2 = {'results': [{'id': 2, 'uri': 'u', 'user': {}, 'taxon': {},
                       'photos': [{'id': 21, 'license_code': 'cc0',
                                   'url': 'https://x/square.jpg',
                                   'attribution': 'no rights reserved'}]}]}
    r2, s2, _ = rows_from(p2, 'X', 'X', 'laub')
    assert r2 == [] and s2['author'] == 1
    print('  Ohne nennbaren Urheber: verworfen.')

    # eine ANDERE Art wird gemeldet UND verworfen, nicht falsch etikettiert
    p3 = json.loads(json.dumps(P))
    p3['results'][0]['taxon']['name'] = 'Tilia platyphyllos'
    r3, s3, o3 = rows_from(p3, 'Tilia cordata', 'Winterlinde', 'laub')
    assert o3 == {'Tilia platyphyllos': 1}, o3
    assert r3 == [], r3
    assert s3['taxon'] == 5, s3
    print('  Andere Art: gemeldet und verworfen, nicht falsch etikettiert.')

    # Unterart bleibt: "Pinus nigra nigra" IST noch Pinus nigra
    p4 = json.loads(json.dumps(P))
    p4['results'][0]['taxon']['name'] = 'Pinus nigra nigra'
    r4, _, o4 = rows_from(p4, 'Pinus nigra', 'Schwarzkiefer', 'nadel')
    assert len(r4) == 2 and o4 == {}, (r4, o4)
    print('  Unterart: bleibt drin.')

    # DER ZWEITE FEHLER AUS DEM ECHTEN LAUF: iNaturalist schreibt das
    # Mal-Zeichen als U+00D7, die Liste als ASCII-x. Ohne Angleichung waeren
    # alle 200 Platanen durchgefallen.
    assert norm_name('Platanus \u00d7 hispanica') == norm_name('Platanus x hispanica')
    p6 = json.loads(json.dumps(P))
    p6['results'][0]['taxon']['name'] = 'Platanus \u00d7 hispanica'
    r6, _, _ = rows_from(p6, 'Platanus x hispanica', 'Platane', 'laub',
                         accepts('Platanus x hispanica', []))
    assert len(r6) == 2, r6
    print('  Mal-Zeichen x vs %s: angeglichen, Platane bleibt.' % '\u00d7')

    # DER DRITTE: eine umbenannte Art. Scandosorbus intermedia ist Sorbus
    # intermedia - ohne Synonym waeren es ebenfalls 200 verlorene Fotos.
    p7 = json.loads(json.dumps(P))
    p7['results'][0]['taxon']['name'] = 'Scandosorbus intermedia'
    r7, _, _ = rows_from(p7, 'Sorbus intermedia', 'Mehlbeere', 'laub',
                         accepts('Sorbus intermedia', ['Scandosorbus intermedia']))
    assert len(r7) == 2, r7
    r7b, _, _ = rows_from(p7, 'Sorbus intermedia', 'Mehlbeere', 'laub',
                          accepts('Sorbus intermedia', []))
    assert r7b == [], r7b
    print('  Umbenannte Art: mit Synonym angenommen, ohne verworfen.')

    # die Artenliste liest die vierte Spalte
    import tempfile as _tf
    _p = os.path.join(_tf.mkdtemp(), 'sp.tsv')
    open(_p, 'w', encoding='utf-8').write(
        'Sorbus intermedia\tMehlbeere\tlaub\tScandosorbus intermedia\n'
        'Tilia cordata\tWinterlinde\tlaub\n')
    sp = species(_p)
    assert sp[0][3] == ['Scandosorbus intermedia'], sp[0]
    assert sp[1][3] == [], sp[1]
    print('  species.tsv: vierte Spalte wird gelesen, dritte bleibt gueltig.')

    # Hybride fliegt: "Quercus x rosacea" ist nicht Quercus robur
    p5 = json.loads(json.dumps(P))
    p5['results'][0]['taxon']['name'] = 'Quercus x rosacea'
    r5, _, _ = rows_from(p5, 'Quercus robur', 'Stieleiche', 'laub')
    assert r5 == [], r5
    print('  Hybride: fliegt raus.')

    # DER FEHLER AUS DEM ECHTEN LAUF: dasselbe Foto unter zwei Arten
    A = [{'photo_id': '1', 'sci': 'Quercus robur'},
         {'photo_id': '2', 'sci': 'Quercus robur'}]
    B = [{'photo_id': '2', 'sci': 'Quercus petraea'},
         {'photo_id': '3', 'sci': 'Quercus petraea'}]
    kept, clashes = dedupe_across([('Quercus robur', A), ('Quercus petraea', B)])
    assert sorted(r['photo_id'] for r in kept) == ['1', '3'], kept
    assert clashes == {'2': {'Quercus robur', 'Quercus petraea'}}, clashes
    print('  Foto unter zwei Arten: aus BEIDEN entfernt und benannt.')

    # Backoff: 429 wird wiederholt und gibt nach RETRIES auf - nicht endlos
    calls = {'n': 0}; waits = []
    def always429(u):
        calls['n'] += 1
        raise urllib.error.HTTPError(u, 429, 'Too Many Requests', {}, None)
    try:
        get('http://x', fetch=always429, sleep=waits.append)
        raise AssertionError('haette aufgeben muessen')
    except urllib.error.HTTPError:
        pass
    assert calls['n'] == RETRIES, calls
    assert len(waits) == RETRIES - 1 and max(waits) <= WAIT_CAP, waits
    print('  HTTP 429: %d Versuche, Wartezeiten %s, dann Schluss.'
          % (calls['n'], waits))

    # 404 wird NICHT wiederholt
    calls404 = {'n': 0}
    def always404(u):
        calls404['n'] += 1
        raise urllib.error.HTTPError(u, 404, 'Not Found', {}, None)
    try:
        get('http://x', fetch=always404, sleep=lambda s: None)
    except urllib.error.HTTPError:
        pass
    assert calls404['n'] == 1, calls404
    print('  HTTP 404: genau ein Versuch.')

    # zwei Versuche, dann Erfolg
    seq = {'n': 0}
    def flaky(u):
        seq['n'] += 1
        if seq['n'] < 3:
            raise urllib.error.HTTPError(u, 503, 'x', {}, None)
        return {'results': []}
    assert get('http://x', fetch=flaky, sleep=lambda s: None) == {'results': []}
    print('  Vorbeigehender 503: wird ueberstanden.')

    # Seitenschleife bricht ab, wenn nichts Neues mehr kommt
    hit = {'n': 0}
    def same_page(u):
        hit['n'] += 1
        return P
    rows4, _ = harvest('Tilia cordata', 'W', 'laub', 9999,
                       fetch=same_page, sleep=lambda s: None)
    assert hit['n'] == 2, hit['n']          # Seite 1, Seite 2 ohne Neues -> Ende
    assert len(rows4) == 2, len(rows4)
    print('  Seitenschleife: endet bei %d Abfragen statt bei MAX_PAGES.' % hit['n'])
    print('Selbsttest bestanden.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
