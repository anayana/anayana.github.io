#!/usr/bin/env python3
# =============================================================================
# LIZENZPRUEFUNG - BRICHT AB, STATT ZU WARNEN
#
# Liest ein Manifest und beendet sich mit Fehlercode, wenn auch nur EINE Zeile
# nicht benutzbar ist. Im Workflow steht dieser Aufruf vor dem Commit: ein
# Manifest, das hier durchfaellt, wird nie eingecheckt.
#
# Geprueft wird: erlaubte Lizenz, nennbarer Urheber, Quellseite vorhanden,
# Bild-URL vorhanden, keine doppelte photo_id, Art steht in species.tsv.
# =============================================================================
import argparse, json, re, sys, collections

ALLOWED = {'CC0', 'CC BY', 'CC BY-SA'}
BAD_NAME = re.compile(r'rights reserved|^uploaded by$|^$', re.I)


def load_species(path):
    names = set()
    with open(path, encoding='utf-8') as f:
        for line in f:
            if not line.strip() or line.lstrip().startswith('#'):
                continue
            p = line.split('\t')
            if len(p) >= 3:
                names.add(p[0].strip())
    return names


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--manifest', default='ml/manifest.jsonl')
    ap.add_argument('--species', default='ml/species.tsv')
    a = ap.parse_args()

    known = load_species(a.species)
    faults, seen, per_sp, per_lic = [], set(), collections.Counter(), collections.Counter()
    n = 0

    with open(a.manifest, encoding='utf-8') as f:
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
            if sci not in known:
                faults.append('Zeile %d: Art "%s" steht nicht in species.tsv' % (i, sci))
            per_sp[sci] += 1
            per_lic[lic] += 1

    print('%d Zeilen geprueft, %d Arten' % (n, len(per_sp)))
    for lic, c in sorted(per_lic.items()):
        print('  %-8s %d' % (lic, c))
    thin = [s for s, c in per_sp.items() if c < 50]
    if thin:
        print('\nWARNUNG - unter 50 Fotos, fuer das Training zu duenn:')
        for s in sorted(thin):
            print('  %-28s %d' % (s, per_sp[s]))

    if faults:
        print('\nABBRUCH - %d Beanstandungen:' % len(faults))
        for m in faults[:40]:
            print('  ' + m)
        if len(faults) > 40:
            print('  ... und %d weitere' % (len(faults) - 40))
        return 1
    print('\nLizenzpruefung bestanden: jede Zeile CC0, CC BY oder CC BY-SA,')
    print('jede mit nennbarem Urheber und Quellseite.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
