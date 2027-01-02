#!/usr/bin/env python3
# =============================================================================
# TEILUNG NACH BEOBACHTUNG, NICHT NACH BILD
#
# Eigene Datei, damit sie ohne torch geprueft werden kann - und weil genau hier
# die Genauigkeitsangaben solcher Modelle still falsch werden: eine iNaturalist-
# Beobachtung enthaelt oft mehrere Fotos desselben Baums aus derselben Minute.
# Liegen die in Training UND Validierung, misst das Modell sich selbst.
# =============================================================================
import collections, random


def split_by_observation(rows, val_frac=0.2, seed=7):
    """Alle Fotos einer Beobachtung landen auf derselben Seite.
    Je Art wird getrennt geteilt, damit keine Art in der Validierung fehlt."""
    by_obs = collections.defaultdict(list)
    for r in rows:
        by_obs[(r['sci'], r['obs_id'])].append(r)
    keys = sorted(by_obs)
    random.Random(seed).shuffle(keys)
    per_sp = collections.defaultdict(list)
    for k in keys:
        per_sp[k[0]].append(k)
    train, val = [], []
    for sci in sorted(per_sp):
        ks = per_sp[sci]
        cut = max(1, int(len(ks) * val_frac))
        for k in ks[:cut]:
            val += by_obs[k]
        for k in ks[cut:]:
            train += by_obs[k]
    return train, val


def selftest():
    rows = []
    for sp in ('Tilia cordata', 'Acer platanoides'):
        for obs in range(10):                      # 10 Beobachtungen je Art
            for ph in range(3):                    # je 3 Fotos derselben Minute
                rows.append({'sci': sp, 'obs_id': str(obs),
                             'photo_id': '%s-%d-%d' % (sp[:3], obs, ph)})
    tr, va = split_by_observation(rows, 0.2, 7)

    assert len(tr) + len(va) == len(rows), (len(tr), len(va))
    # keine Beobachtung auf beiden Seiten - das ist der ganze Zweck
    o_tr = {(r['sci'], r['obs_id']) for r in tr}
    o_va = {(r['sci'], r['obs_id']) for r in va}
    assert not (o_tr & o_va), sorted(o_tr & o_va)
    # kein Foto doppelt
    assert len({r['photo_id'] for r in rows}) == len(rows)
    # beide Arten sind in der Validierung vertreten
    assert {r['sci'] for r in va} == {'Tilia cordata', 'Acer platanoides'}
    # eine Art mit nur einer Beobachtung verliert sie an die Validierung,
    # statt lautlos ganz aus ihr zu verschwinden
    one = [{'sci': 'Rara', 'obs_id': '1', 'photo_id': 'a'}]
    tr1, va1 = split_by_observation(one, 0.2, 7)
    assert tr1 == [] and len(va1) == 1, (tr1, va1)
    print('Selbsttest bestanden: %d Training / %d Validierung, keine Beobachtung '
          'auf beiden Seiten, keine Art fehlt.' % (len(tr), len(va)))


if __name__ == '__main__':
    selftest()
