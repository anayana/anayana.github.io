#!/usr/bin/env python3
# Schreibt die Namensnennung fuer jedes benutzte Foto. CC BY und CC BY-SA
# verlangen sie; CC0 nicht, aber sie steht trotzdem drin, weil die Herkunft
# nachweisbar bleiben soll.
import argparse, json, collections, os

ap = argparse.ArgumentParser()
ap.add_argument('--manifest', default='ml/manifest.jsonl')
ap.add_argument('--out', default='ml/ATTRIBUTION.md')
a = ap.parse_args()

if not os.path.exists(a.manifest):
    raise SystemExit('Manifest fehlt: %s  (erst ml/harvest.py)' % a.manifest)

by_sp = collections.defaultdict(list)
lic = collections.Counter()
with open(a.manifest, encoding='utf-8') as f:
    for line in f:
        line = line.strip()
        if not line:
            continue
        r = json.loads(line)
        by_sp[(r['sci'], r.get('de', ''))].append(r)
        lic[r['licence']] += 1

with open(a.out, 'w', encoding='utf-8') as o:
    o.write('# Namensnennung der Trainingsdaten\n\n')
    o.write('Die Fotos stammen von iNaturalist. Jedes ist einzeln auf seine\n')
    o.write('eigene Lizenz geprueft. Es sind ausschliesslich CC0, CC BY und\n')
    o.write('CC BY-SA enthalten - kein NC, kein ND.\n\n')
    o.write('Die Bilder selbst liegen nicht in diesem Repository. Hier steht,\n')
    o.write('woher jedes kam und wem es gehoert.\n\n')
    o.write('| Lizenz | Fotos |\n|---|---|\n')
    for k, c in sorted(lic.items()):
        o.write('| %s | %d |\n' % (k, c))
    o.write('\n')
    for (sci, de), rows in sorted(by_sp.items()):
        o.write('## %s (%s) - %d Fotos\n\n' % (sci, de, len(rows)))
        for r in sorted(rows, key=lambda x: x['by'].lower()):
            o.write('- %s, %s, [Beobachtung %s](%s)\n'
                    % (r['by'], r['licence'], r['obs_id'], r['page']))
        o.write('\n')
if not by_sp:
    raise SystemExit('Manifest ist leer: %s' % a.manifest)
print('%s geschrieben: %d Fotos, %d Arten' % (a.out, sum(lic.values()), len(by_sp)))
