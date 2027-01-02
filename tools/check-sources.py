#!/usr/bin/env python3
# =============================================================================
# SIND DIE QUELLEN NOCH DA?
#
# Ein Lehrmittel, dessen Belege ins Leere zeigen, ist schlimmer als eines ohne
# Belege: es sieht geprueft aus. Diese Pruefung holt jede Quellen-URL aus
# vta/species.js und sieht nach, ob sie antwortet. Im Sandkasten geht das
# nicht - ein Runner kommt ins Netz, also laeuft es dort.
#
# Bricht mit Fehlercode ab, wenn eine URL nicht erreichbar ist.
# =============================================================================
import re, sys, urllib.error, urllib.request

UA = ('vta-field-app/1.0 (https://anayana.github.io/vta/; '
      'tree inspection teaching app)')
SRC = sys.argv[1] if len(sys.argv) > 1 else 'vta/species.js'

s = open(SRC, encoding='utf-8').read()
# die Quellenbloecke: t: '...', u: 'https://...'
pairs = re.findall(r"t:\s*'((?:[^'\\]|\\.)*)',\s*\n?\s*u:\s*'(https://[^']+)'", s)
if not pairs:
    print('ABBRUCH: keine Quellen in %s gefunden' % SRC)
    sys.exit(1)

print('%d Quellen in %s' % (len(pairs), SRC))
bad = []
for title, url in pairs:
    code = None
    try:
        req = urllib.request.Request(url, headers={'User-Agent': UA})
        with urllib.request.urlopen(req, timeout=45) as r:
            code = r.status
    except urllib.error.HTTPError as e:
        code = e.code
        # Manche Server mögen kein HEAD/automatisierte Abfrage, antworten aber.
        if e.code in (403, 405, 406):
            code = str(e.code) + ' (liefert, mag aber keine Abfrage)'
    except Exception as e:
        code = '%s: %s' % (type(e).__name__, e)
    ok = str(code).startswith('200') or str(code).startswith('40') and 'mag aber' in str(code)
    print('  %-8s %s' % (code, title))
    print('           %s' % url)
    if not ok:
        bad.append((title, url, code))

if bad:
    print('\nABBRUCH - %d Quelle(n) antworten nicht:' % len(bad))
    for t, u, c in bad:
        print('  %s\n    %s\n    %s' % (t, u, c))
    sys.exit(1)
print('\nalle Quellen erreichbar')
