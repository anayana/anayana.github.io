#!/usr/bin/env python3
# =============================================================================
# LIZENZPRUEFUNG - BRICHT AB, STATT ZU WARNEN
#
# Liest ein Manifest und beendet sich mit Fehlercode, wenn auch nur EINE Zeile
# nicht benutzbar ist. Im Workflow steht dieser Aufruf vor dem Commit: ein
# Manifest, das hier durchfaellt, wird nie eingecheckt.
#
# Geprueft wird: Datei vorhanden und NICHT LEER, erlaubte Lizenz, nennbarer
# Urheber, Quellseite, Bild-URL, keine doppelte photo_id, Art steht in
# species.tsv, Pflichtfelder vorhanden. Mit --require-all muessen ausserdem
# alle Arten der Liste vertreten sein, mit --min-per-species eine Mindestzahl.
# =============================================================================
import argparse, json, os, re, sys, collections

ALLOWED = {'CC0', 'CC BY', 'CC BY-SA'}
BAD_NAME = re.compile(r'rights reserved|^uploaded by$|^$', re.I)
NEEDED = ('sci', 'de', 'group', 'photo_id', 'obs_id', 'url', 'licence', 'by', 'page')


def load_species(path):
    if not os.path.exists(path):
        raise SystemExit('Artenliste fehlt: %s' % path)
    names = []
    with open(path, encoding='utf-8') as f:
        for line in f:
            if not line.strip() or line.lstrip().startswith('#'):
                continue
            p = line.split('\t')
            if len(p) >= 3:
                names.append(p[0].strip())
    if not names:
        raise SystemExit('Artenliste ist leer: %s' % path)
    return names


def check(manifest, species_path, min_per=0, require_all=False, quiet=False):
    if not os.path.exists(manifest):
        print('ABBRUCH: Manifest fehlt: %s' % manifest)
        return 1
    known = load_species(species_path)
    known_set = set(known)
    faults, seen = [], set()
    per_sp, per_lic = collections.Counter(), collections.Counter()
    n = 0

    with open(manifest, encoding='utf-8') as f:
        for i, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            n += 1
            try:
                r = json.loads(line)
            except Exception as e:
                faults.append('Zeile %d: kein JSON (%s)' % (i, e))
                continue
            if not isinstance(r, dict):
                faults.append('Zeile %d: kein Objekt' % i)
                continue
            miss = [k for k in NEEDED if k not in r]
            if miss:
                faults.append('Zeile %d: Feld fehlt: %s' % (i, ', '.join(miss)))
                continue
            lic = r.get('licence', '')
            if lic not in ALLOWED:
                faults.append('Zeile %d: Lizenz "%s" nicht erlaubt' % (i, lic))
            if BAD_NAME.search((r.get('by') or '').strip()):
                faults.append('Zeile %d: kein nennbarer Urheber ("%s")' % (i, r.get('by')))
            if not (r.get('page') or '').startswith('http'):
                faults.append('Zeile %d: keine Quellseite' % i)
            if not (r.get('url') or '').startswith('http'):
                faults.append('Zeile %d: keine Bild-URL' % i)
            pid = r.get('photo_id') or ''
            if not pid:
                faults.append('Zeile %d: keine photo_id' % i)
            elif pid in seen:
                faults.append('Zeile %d: photo_id %s doppelt' % (i, pid))
            else:
                seen.add(pid)
            sci = r.get('sci') or ''
            if sci not in known_set:
                faults.append('Zeile %d: Art "%s" steht nicht in species.tsv' % (i, sci))
            per_sp[sci] += 1
            per_lic[lic] += 1

    # DAS war der Fehler: ein leeres Manifest bestand die Pruefung.
    if n == 0:
        print('ABBRUCH: Manifest ist leer (%s)' % manifest)
        return 1

    if not quiet:
        print('%d Zeilen geprueft, %d Arten' % (n, len(per_sp)))
        for lic, c in sorted(per_lic.items()):
            print('  %-8s %d' % (lic, c))

    if require_all:
        fehlt = [s for s in known if per_sp[s] == 0]
        if fehlt:
            faults.append('%d Arten ohne ein einziges Foto: %s'
                          % (len(fehlt), ', '.join(fehlt)))
    if min_per > 0:
        duenn = {s: c for s, c in per_sp.items() if c < min_per}
        if duenn:
            faults.append('unter --min-per-species=%d: %s' % (
                min_per, ', '.join('%s (%d)' % (s, c) for s, c in sorted(duenn.items()))))
    elif not quiet:
        thin = [s for s, c in per_sp.items() if c < 50]
        if thin:
            print('\nHINWEIS - unter 50 Fotos, fuers Training duenn: %s'
                  % ', '.join(sorted(thin)))

    if faults:
        print('\nABBRUCH - %d Beanstandungen:' % len(faults))
        for m in faults[:40]:
            print('  ' + m)
        if len(faults) > 40:
            print('  ... und %d weitere' % (len(faults) - 40))
        return 1
    if not quiet:
        print('\nLizenzpruefung bestanden: jede Zeile CC0, CC BY oder CC BY-SA,')
        print('jede mit nennbarem Urheber und Quellseite.')
    return 0


def selftest():
    import tempfile
    good = {'sci': 'Tilia cordata', 'de': 'Winterlinde', 'group': 'laub',
            'photo_id': '1', 'obs_id': '9', 'url': 'https://x/large.jpg',
            'licence': 'CC BY', 'by': 'Echte Person',
            'page': 'https://www.inaturalist.org/observations/9',
            'taxon': 'Tilia cordata', 'organ': 'unknown'}
    d = tempfile.mkdtemp()
    spp = os.path.join(d, 'sp.tsv')
    open(spp, 'w').write('Tilia cordata\tWinterlinde\tlaub\n'
                         'Acer platanoides\tSpitzahorn\tlaub\n')

    def write(name, lines):
        p = os.path.join(d, name)
        open(p, 'w', encoding='utf-8').write(''.join(lines))
        return p

    cases = []
    cases.append(('leeres Manifest', write('empty.jsonl', []), {}, 1))
    cases.append(('fehlende Datei', os.path.join(d, 'weg.jsonl'), {}, 1))
    cases.append(('eine saubere Zeile', write('ok.jsonl',
                  [json.dumps(good) + '\n']), {}, 0))
    bad_lic = dict(good, licence='CC BY-NC')
    cases.append(('NC-Lizenz', write('nc.jsonl', [json.dumps(bad_lic) + '\n']), {}, 1))
    dup = [json.dumps(good) + '\n', json.dumps(good) + '\n']
    cases.append(('doppelte photo_id', write('dup.jsonl', dup), {}, 1))
    no_field = {k: v for k, v in good.items() if k != 'by'}
    cases.append(('Feld fehlt', write('miss.jsonl',
                  [json.dumps(no_field) + '\n']), {}, 1))
    cases.append(('kein JSON', write('junk.jsonl', ['{kaputt\n']), {}, 1))
    cases.append(('require_all, Art fehlt', write('one.jsonl',
                  [json.dumps(good) + '\n']), {'require_all': True}, 1))
    cases.append(('min_per greift', write('one2.jsonl',
                  [json.dumps(good) + '\n']), {'min_per': 5}, 1))

    bad = 0
    for name, path, kw, want in cases:
        rc = check(path, spp, quiet=True, **kw)
        ok = 'ok ' if rc == want else 'FEHLER'
        if rc != want:
            bad += 1
        print('  %-6s %-24s Exitcode %d (erwartet %d)' % (ok, name, rc, want))
    if bad:
        print('%d Faelle falsch' % bad)
        return 1
    print('Selbsttest bestanden: %d Faelle, alle mit dem erwarteten Exitcode.'
          % len(cases))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--manifest', default='ml/manifest.jsonl')
    ap.add_argument('--species', default='ml/species.tsv')
    ap.add_argument('--min-per-species', type=int, default=0)
    ap.add_argument('--require-all', action='store_true')
    ap.add_argument('--selftest', action='store_true')
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    return check(a.manifest, a.species, a.min_per_species, a.require_all)


if __name__ == '__main__':
    sys.exit(main())
