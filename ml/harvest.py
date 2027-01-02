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
# waehrend das erste "all rights reserved" ist. Das ist der Fehler, der einmal
# schon drin war.
#
# Ein Foto ohne nennbaren Urheber wird verworfen. CC BY und CC BY-SA verlangen
# die Namensnennung; was nicht zugeordnet werden kann, ist nicht benutzbar.
# =============================================================================
import argparse, json, os, re, sys, time, urllib.parse, urllib.request

API = 'https://api.inaturalist.org/v1/observations'
UA = ('vta-field-app/1.0 (https://anayana.github.io/vta/; '
      'tree inspection teaching app)')

# Nur diese drei. Kein NC, kein ND - ein NC-Bild macht ein verkauftes
# Produkt angreifbar, ein ND-Bild verbietet die Bearbeitung.
OK = {'cc0': 'CC0', 'cc-by': 'CC BY', 'cc-by-sa': 'CC BY-SA'}


def species(path):
    out = []
    with open(path, encoding='utf-8') as f:
        for line in f:
            line = line.rstrip('\n')
            if not line.strip() or line.lstrip().startswith('#'):
                continue
            part = line.split('\t')
            if len(part) < 3:
                continue
            out.append((part[0].strip(), part[1].strip(), part[2].strip()))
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


def rows_from(payload, sci, de, group):
    """Eine API-Antwort -> Manifestzeilen. Getrennt, damit sie ohne Netz
    gegen eine gespeicherte Antwort geprueft werden kann."""
    rows, skip = [], {'licence': 0, 'author': 0, 'url': 0}
    for o in payload.get('results', []):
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
                'sci': sci,
                'de': de,
                'group': group,
                'photo_id': str(p.get('id') or ''),
                'obs_id': str(o.get('id') or ''),
                'url': url,
                'licence': OK[lic],
                'by': name,
                'page': o.get('uri') or '',
                'taxon': ((o.get('taxon') or {}).get('name') or ''),
                'organ': 'unknown',
            })
    return rows, skip


def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def harvest(sci, de, group, want, per_page=200):
    rows, page, seen = [], 1, set()
    while len(rows) < want and page <= 20:
        q = urllib.parse.urlencode({
            'taxon_name': sci,
            'quality_grade': 'research',
            'photo_license': 'cc0,cc-by,cc-by-sa',
            'photos': 'true',
            'order_by': 'votes',
            'per_page': per_page,
            'page': page,
        })
        try:
            payload = get(API + '?' + q)
        except Exception as e:
            print('    Abbruch bei Seite %d: %s' % (page, e))
            break
        got, skip = rows_from(payload, sci, de, group)
        if not payload.get('results'):
            break
        for r in got:
            if r['photo_id'] in seen:
                continue
            seen.add(r['photo_id'])
            rows.append(r)
        print('    Seite %d: %d brauchbar, verworfen %d Lizenz / %d ohne Urheber'
              % (page, len(got), skip['licence'], skip['author']))
        page += 1
        time.sleep(1.1)          # iNaturalist bittet um hoechstens 1 Abfrage/s
    return rows[:want]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--species', default='ml/species.tsv')
    ap.add_argument('--out', default='ml/manifest.jsonl')
    ap.add_argument('--per-species', type=int, default=400)
    ap.add_argument('--only', default='', help='nur diese Art (wiss. Name)')
    ap.add_argument('--selftest', action='store_true')
    a = ap.parse_args()

    if a.selftest:
        return selftest()

    sp = species(a.species)
    if a.only:
        sp = [s for s in sp if s[0].lower() == a.only.lower()]
    if not sp:
        print('keine Art zu ernten'); return 1

    total = 0
    with open(a.out, 'w', encoding='utf-8') as f:
        for sci, de, group in sp:
            print('=== %s (%s)' % (sci, de))
            rows = harvest(sci, de, group, a.per_species)
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + '\n')
            total += len(rows)
            print('    -> %d Fotos' % len(rows))
    print('\n%d Fotos von %d Arten in %s' % (total, len(sp), a.out))
    return 0


def selftest():
    """Prueft die Auswahl ohne Netz gegen eine gebaute Antwort."""
    payload = {'results': [{
        'id': 1, 'uri': 'https://www.inaturalist.org/observations/1',
        'user': {'login': 'beobachter', 'name': ''},
        'taxon': {'name': 'Tilia cordata'},
        'photos': [
            {'id': 11, 'license_code': None,
             'url': 'https://x/square.jpg', 'attribution': '(c) A, all rights reserved'},
            {'id': 12, 'license_code': 'cc-by',
             'url': 'https://x/square.jpg', 'attribution': '(c) Echte Person, some rights reserved (CC BY)'},
            {'id': 13, 'license_code': 'cc-by-nc',
             'url': 'https://x/square.jpg', 'attribution': '(c) B, some rights reserved (CC BY-NC)'},
            {'id': 14, 'license_code': 'cc0',
             'url': 'https://x/square.jpg', 'attribution': 'no rights reserved'},
            {'id': 15, 'license_code': 'cc-by-nd',
             'url': 'https://x/square.jpg', 'attribution': '(c) C, some rights reserved'},
        ]}]}
    rows, skip = rows_from(payload, 'Tilia cordata', 'Winterlinde', 'laub')
    ids = [r['photo_id'] for r in rows]
    assert ids == ['12', '14'], ids
    assert rows[0]['by'] == 'Echte Person', rows[0]['by']
    # CC0 ohne Namen faellt auf den Beobachter zurueck, nie auf "no rights reserved"
    assert rows[1]['by'] == 'beobachter', rows[1]['by']
    assert rows[1]['licence'] == 'CC0'
    assert all('/large.' in r['url'] for r in rows)
    assert skip['licence'] == 3, skip
    # ein CC0-Foto, dem niemand zuzuordnen ist, wird verworfen
    p2 = {'results': [{'id': 2, 'uri': 'u', 'user': {}, 'taxon': {},
                       'photos': [{'id': 21, 'license_code': 'cc0',
                                   'url': 'https://x/square.jpg',
                                   'attribution': 'no rights reserved'}]}]}
    rows2, skip2 = rows_from(p2, 'X', 'X', 'laub')
    assert rows2 == [], rows2
    assert skip2['author'] == 1, skip2
    print('Selbsttest bestanden: NC, ND und "all rights reserved" fliegen raus,')
    print('CC0 ohne Namen wird dem Beobachter zugeordnet oder verworfen.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
