#!/usr/bin/env python3
# =============================================================================
# BILDER HOLEN - AUF DEM TRAININGSRECHNER, NICHT IM REPO
#
# Liest das Manifest und legt die Bilder unter <ziel>/<art>/ ab. Dieser Schritt
# laeuft bewusst NICHT in der GitHub-Action und nichts davon wird eingecheckt:
# die Bilder gehoeren anderen Leuten. Das Manifest ist der Nachweis, der Ordner
# ist Arbeitsmaterial.
#
# Fuer einen Lauf ueber 16.000 Bilder zaehlt, was bei einem Aussetzer passiert:
#   * Jeder Download wird bis zu --retries-mal wiederholt, mit gedeckeltem
#     Warten - nie unbegrenzt.
#   * Eine angefangene Datei wird in JEDEM Fehlerfall weggeraeumt, sonst
#     sammeln sich .part-Leichen an.
#   * Ein vorhandenes, aber kaputtes oder zu kleines Bild wird neu geladen
#     statt fuer immer uebersprungen.
#   * Erneuter Aufruf laedt nur, was fehlt. Abbrechen und fortsetzen ist
#     ausdruecklich vorgesehen.
# =============================================================================
import argparse, json, os, sys, time, urllib.error, urllib.request

UA = ('vta-field-app/1.0 (https://anayana.github.io/vta/; '
      'tree inspection teaching app)')
MIN_BYTES = 3000          # darunter ist es kein brauchbares Foto
WAIT_CAP = 30


def load(manifest):
    if not os.path.exists(manifest):
        raise SystemExit('Manifest fehlt: %s  (erst ml/harvest.py)' % manifest)
    rows = []
    with open(manifest, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    if not rows:
        raise SystemExit('Manifest ist leer: %s' % manifest)
    return rows


def usable(path, Image):
    """Vorhandene Datei nur behalten, wenn sie auch wirklich ein Bild ist."""
    try:
        if os.path.getsize(path) < MIN_BYTES:
            return False
        with Image.open(path) as im:
            im.verify()
        return True
    except Exception:
        return False


def one(row, dst, Image, retries, wait_base, max_side, sleep):
    tmp = dst + '.part'
    for k in range(retries):
        try:
            req = urllib.request.Request(row['url'], headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=90) as resp:
                raw = resp.read()
            if len(raw) < MIN_BYTES:
                raise ValueError('nur %d Bytes' % len(raw))
            with open(tmp, 'wb') as f:
                f.write(raw)
            im = Image.open(tmp).convert('RGB')
            im.thumbnail((max_side, max_side))
            im.save(dst, 'JPEG', quality=85, optimize=True)
            return True, ''
        except Exception as e:
            last = '%s: %s' % (type(e).__name__, e)
            if isinstance(e, urllib.error.HTTPError) and e.code in (403, 404, 410):
                break                       # kommt nicht wieder, nicht wiederholen
            if k < retries - 1:
                sleep(min(WAIT_CAP, wait_base * 2 ** k))
        finally:
            # in JEDEM Fall, auch im Erfolgsfall und bei break
            if os.path.exists(tmp):
                try:
                    os.remove(tmp)
                except OSError:
                    pass
    if os.path.exists(dst) and not usable(dst, Image):
        try:
            os.remove(dst)
        except OSError:
            pass
    return False, last


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--manifest', default='ml/manifest.jsonl')
    ap.add_argument('--out', default='ml/images')
    ap.add_argument('--max-side', type=int, default=640)
    ap.add_argument('--pause', type=float, default=0.25)
    ap.add_argument('--retries', type=int, default=3)
    ap.add_argument('--wait-base', type=float, default=2.0)
    ap.add_argument('--recheck', action='store_true',
                    help='vorhandene Bilder auf Lesbarkeit pruefen (langsamer)')
    ap.add_argument('--limit', type=int, default=0, help='nur die ersten N (Probe)')
    ap.add_argument('--selftest', action='store_true')
    a = ap.parse_args(argv)

    if a.selftest:
        return selftest()

    try:
        from PIL import Image
    except ImportError:
        print('Pillow fehlt:  pip install -r ml/requirements.txt')
        return 1

    rows = load(a.manifest)
    if a.limit:
        rows = rows[:a.limit]
    got = skipped = failed = redone = 0
    broken = []

    for i, r in enumerate(rows, 1):
        d = os.path.join(a.out, r['sci'].replace(' ', '_'))
        os.makedirs(d, exist_ok=True)
        dst = os.path.join(d, r['photo_id'] + '.jpg')

        if os.path.exists(dst):
            if not a.recheck or usable(dst, Image):
                skipped += 1
                continue
            os.remove(dst)              # kaputt abgelegt -> neu holen
            redone += 1

        ok, why = one(r, dst, Image, a.retries, a.wait_base, a.max_side, time.sleep)
        if ok:
            got += 1
        else:
            failed += 1
            broken.append((r['photo_id'], r['sci'], why))
            print('  FEHLT %s (%s): %s' % (r['photo_id'], r['sci'], why))
        if i % 200 == 0:
            print('  %d/%d  geladen %d, vorhanden %d, fehlgeschlagen %d'
                  % (i, len(rows), got, skipped, failed))
        time.sleep(a.pause)

    print('\n%d geladen, %d schon da, %d erneuert, %d fehlgeschlagen -> %s'
          % (got, skipped, redone, failed, a.out))
    if failed:
        quote = 100.0 * failed / max(1, len(rows))
        print('Fehlerquote %.1f %%. Erneut aufrufen holt nur die fehlenden nach.'
              % quote)
        # Ein paar Ausfaelle sind normal (geloeschte Fotos). Erst viel ist ein Problem.
        if quote > 20:
            print('ABBRUCH: ueber 20 %% fehlgeschlagen - das ist kein Zufall.')
            return 1
    return 0


def selftest():
    """Prueft das Aufraeumen und die Wiederholung ohne Netz."""
    import tempfile
    class FakeHTTPError(urllib.error.HTTPError):
        pass

    class Img:
        @staticmethod
        def open(p):
            raise ValueError('kein Bild')

    d = tempfile.mkdtemp()
    dst = os.path.join(d, 'x.jpg')
    tries = {'n': 0}
    waits = []

    real_urlopen = urllib.request.urlopen

    def boom(req, timeout=0):
        tries['n'] += 1
        raise urllib.error.URLError('kein Netz')
    urllib.request.urlopen = boom
    try:
        ok, why = one({'url': 'http://x'}, dst, Img, 3, 1.0, 640, waits.append)
    finally:
        urllib.request.urlopen = real_urlopen
    assert ok is False, ok
    assert tries['n'] == 3, tries            # genau --retries Versuche
    assert len(waits) == 2 and max(waits) <= WAIT_CAP, waits
    assert not os.path.exists(dst + '.part'), 'Teildatei liegengeblieben'
    print('  Netzausfall: %d Versuche, Wartezeiten %s, keine .part-Leiche.'
          % (tries['n'], waits))

    tries404 = {'n': 0}
    def gone(req, timeout=0):
        tries404['n'] += 1
        raise urllib.error.HTTPError('http://x', 404, 'Not Found', {}, None)
    urllib.request.urlopen = gone
    try:
        one({'url': 'http://x'}, dst, Img, 3, 1.0, 640, lambda s: None)
    finally:
        urllib.request.urlopen = real_urlopen
    assert tries404['n'] == 1, tries404      # geloeschtes Foto: ein Versuch
    print('  HTTP 404: genau ein Versuch, keine Wiederholung.')

    # usable() erkennt eine zu kleine Datei
    small = os.path.join(d, 'small.jpg')
    open(small, 'wb').write(b'x' * 10)
    class PilLike:
        @staticmethod
        def open(p):
            raise ValueError('kaputt')
    assert usable(small, PilLike) is False
    print('  Zu kleine oder unlesbare Altdatei: wird verworfen, nicht behalten.')
    print('Selbsttest bestanden.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
