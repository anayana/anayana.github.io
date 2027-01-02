#!/usr/bin/env python3
# =============================================================================
# BILDER HOLEN - AUF DEM TRAININGSRECHNER, NICHT IM REPO
#
# Liest das Manifest und legt die Bilder unter <ziel>/<art>/ ab. Dieser Schritt
# laeuft bewusst NICHT in der GitHub-Action und nichts davon wird eingecheckt:
# die Bilder gehoeren anderen Leuten. Das Manifest ist der Nachweis, der Ordner
# ist Arbeitsmaterial.
#
# Erneuter Aufruf laedt nur, was fehlt.
# =============================================================================
import argparse, json, os, sys, time, urllib.request

UA = ('vta-field-app/1.0 (https://anayana.github.io/vta/; '
      'tree inspection teaching app)')

ap = argparse.ArgumentParser()
ap.add_argument('--manifest', default='ml/manifest.jsonl')
ap.add_argument('--out', default='ml/images')
ap.add_argument('--max-side', type=int, default=640)
ap.add_argument('--pause', type=float, default=0.25)
a = ap.parse_args()

try:
    from PIL import Image
except ImportError:
    print('Pillow fehlt:  pip install -r ml/requirements.txt')
    sys.exit(1)

rows = [json.loads(l) for l in open(a.manifest, encoding='utf-8') if l.strip()]
have = skip = bad = 0
for i, r in enumerate(rows, 1):
    d = os.path.join(a.out, r['sci'].replace(' ', '_'))
    os.makedirs(d, exist_ok=True)
    dst = os.path.join(d, r['photo_id'] + '.jpg')
    if os.path.exists(dst):
        skip += 1
        continue
    try:
        req = urllib.request.Request(r['url'], headers={'User-Agent': UA})
        with urllib.request.urlopen(req, timeout=90) as resp:
            raw = resp.read()
        tmp = dst + '.part'
        open(tmp, 'wb').write(raw)
        im = Image.open(tmp).convert('RGB')
        im.thumbnail((a.max_side, a.max_side))
        im.save(dst, 'JPEG', quality=85, optimize=True)
        os.remove(tmp)
        have += 1
    except Exception as e:
        bad += 1
        print('  FEHLT %s (%s): %s' % (r['photo_id'], r['sci'], e))
    if i % 100 == 0:
        print('  %d/%d  geladen %d, vorhanden %d, fehlgeschlagen %d'
              % (i, len(rows), have, skip, bad))
    time.sleep(a.pause)

print('\n%d geladen, %d schon da, %d fehlgeschlagen -> %s'
      % (have, skip, bad, a.out))
