#!/usr/bin/env python3
# =============================================================================
# TRAINING: EfficientNet-B0, feinabgestimmt, Export nach ONNX
#
# Das Wesentliche, was hier anders ist als im ueblichen Beispielcode:
#
# 1. DIE TEILUNG GEHT UEBER DIE BEOBACHTUNG, NICHT UEBER DAS BILD (ml/split.py).
#    Eine iNaturalist-Beobachtung enthaelt oft mehrere Fotos desselben Baums aus
#    derselben Minute - im echten Lauf waren es 40 Fotos aus 14 Beobachtungen.
#    Liegen die in Training UND Validierung, misst das Modell sich selbst.
#
# 2. KAPUTTE BILDER TOETEN DEN LAUF NICHT.
#    Vor dem ersten Schritt wird jede Datei einmal geoeffnet und geprueft;
#    unlesbare fliegen raus, mit Namen. Zusaetzlich faengt der Lader zur
#    Laufzeit ab, damit ein spaeter beschaedigtes Bild nach Stunden nicht
#    alles wegwirft. Das ist der Fehler, der solche Laeufe sonst reihenweise
#    in der letzten Epoche abbricht.
#
# 3. DAS MODELL SAGT NICHT "DIE ART IST X".
#    Ausgegeben werden Top-1 UND Top-3. Die Literatur liegt bei reiner Rinde um
#    80 Prozent bei 25 Arten - das reicht fuer einen Vorschlag, den der
#    Kontrolleur bestaetigt, und fuer nichts weiter.
#
# Alles ist parametrisiert; --selftest prueft die Datenseite ohne torch und
# ohne GPU, --dry-run baut Modell und Export mit Zufallsdaten durch.
# =============================================================================
import argparse, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from split import split_by_observation      # eigene Datei, eigener Selbsttest

MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]


def path_of(images, row):
    return os.path.join(images, row['sci'].replace(' ', '_'), row['photo_id'] + '.jpg')


def rows_on_disk(manifest, images):
    """Manifestzeilen, zu denen auch eine Datei da ist. Ohne torch pruefbar."""
    if not os.path.exists(manifest):
        raise SystemExit('Manifest fehlt: %s  (erst ml/harvest.py)' % manifest)
    rows, missing = [], 0
    with open(manifest, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            if os.path.exists(path_of(images, r)):
                rows.append(r)
            else:
                missing += 1
    return rows, missing


def scan_readable(rows, images, Image):
    """Jede Datei einmal oeffnen. Unlesbare fliegen raus, mit Namen."""
    good, bad = [], []
    for r in rows:
        p = path_of(images, r)
        try:
            with Image.open(p) as im:
                im.verify()
            good.append(r)
        except Exception as e:
            bad.append((p, '%s: %s' % (type(e).__name__, e)))
    return good, bad


def report_classes(train_rows, val_rows, names):
    """Arten, die im Training oder in der Validierung fehlen, benennen."""
    t = {r['sci'] for r in train_rows}
    v = {r['sci'] for r in val_rows}
    no_train = sorted(set(names) - t)
    no_val = sorted(set(names) - v)
    return no_train, no_val


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--manifest', default='ml/manifest.jsonl')
    ap.add_argument('--images', default='ml/images')
    ap.add_argument('--out', default='ml/model')
    ap.add_argument('--epochs', type=int, default=12)
    ap.add_argument('--batch', type=int, default=48)
    ap.add_argument('--lr', type=float, default=3e-4)
    ap.add_argument('--val-frac', type=float, default=0.2)
    ap.add_argument('--seed', type=int, default=7)
    ap.add_argument('--size', type=int, default=256)
    ap.add_argument('--workers', type=int, default=4)
    ap.add_argument('--no-scan', action='store_true',
                    help='die Lesbarkeitspruefung ueberspringen (schneller, riskanter)')
    ap.add_argument('--dry-run', action='store_true',
                    help='Modell bauen und exportieren, mit Zufallsdaten statt Fotos')
    ap.add_argument('--selftest', action='store_true')
    a = ap.parse_args(argv)

    if a.selftest:
        return selftest()

    for mod in ('torch', 'torchvision'):
        try:
            __import__(mod)
        except ImportError:
            print('%s fehlt:  pip install -r ml/requirements.txt' % mod)
            return 1
    import torch, torch.nn as nn
    from torch.utils.data import Dataset, DataLoader
    from torchvision import transforms, models
    from PIL import Image

    os.makedirs(a.out, exist_ok=True)
    dev = 'cuda' if torch.cuda.is_available() else 'cpu'

    if a.dry_run:
        return dry_run(a, dev, torch, nn, models)

    rows, missing = rows_on_disk(a.manifest, a.images)
    if missing:
        print('%d Zeilen ohne Datei - fehlt etwas, dann erst ml/fetch.py' % missing)
    if not rows:
        print('ABBRUCH: keine Bilder gefunden. Erst:  python3 ml/fetch.py')
        return 1

    if not a.no_scan:
        print('Pruefe %d Dateien auf Lesbarkeit ...' % len(rows))
        rows, bad = scan_readable(rows, a.images, Image)
        if bad:
            print('%d unlesbare Dateien aussortiert:' % len(bad))
            for p, why in bad[:10]:
                print('  %s  (%s)' % (p, why))
            if len(bad) > 10:
                print('  ... und %d weitere' % (len(bad) - 10))
        if not rows:
            print('ABBRUCH: keine lesbare Datei uebrig')
            return 1

    names = sorted({r['sci'] for r in rows})
    if len(names) < 2:
        print('ABBRUCH: %d Art(en) - ein Klassifikator braucht mindestens 2.'
              % len(names))
        return 1
    labels = {s: i for i, s in enumerate(names)}
    train_rows, val_rows = split_by_observation(rows, a.val_frac, a.seed)
    if not train_rows or not val_rows:
        print('ABBRUCH: Teilung ergab %d Training / %d Validierung. Mehr '
              'Beobachtungen je Art noetig.' % (len(train_rows), len(val_rows)))
        return 1

    no_train, no_val = report_classes(train_rows, val_rows, names)
    print('%d Bilder, %d Arten -> %d Training / %d Validierung'
          % (len(rows), len(names), len(train_rows), len(val_rows)))
    if no_train:
        print('WARNUNG - keine Trainingsbilder (werden nie gelernt): %s'
              % ', '.join(no_train))
    if no_val:
        print('WARNUNG - keine Validierungsbilder (Genauigkeit unbekannt): %s'
              % ', '.join(no_val))

    norm = transforms.Normalize(MEAN, STD)
    tf_train = transforms.Compose([
        transforms.RandomResizedCrop(a.size, scale=(0.5, 1.0)),
        transforms.RandomHorizontalFlip(),
        transforms.ColorJitter(0.3, 0.3, 0.3, 0.05),   # Licht und Jahreszeit
        transforms.ToTensor(), norm])
    tf_val = transforms.Compose([
        transforms.Resize(int(a.size * 1.15)), transforms.CenterCrop(a.size),
        transforms.ToTensor(), norm])

    class Photos(Dataset):
        """Faengt ein beschaedigtes Bild zur Laufzeit ab, statt den Lauf zu
        beenden. Ersatz ist ein graues Bild mit derselben Klasse - das
        verfaelscht eine Handvoll Stichproben, wirft aber keine Stunden weg."""
        def __init__(self, rws, tf):
            self.rows, self.tf, self.bad = rws, tf, []

        def __len__(self):
            return len(self.rows)

        def __getitem__(self, i):
            r = self.rows[i]
            try:
                im = Image.open(path_of(a.images, r)).convert('RGB')
            except Exception as e:
                self.bad.append(r['photo_id'])
                im = Image.new('RGB', (a.size, a.size), (127, 127, 127))
            return self.tf(im), labels[r['sci']]

    print('Rechnet auf %s' % dev)
    dl_t = DataLoader(Photos(train_rows, tf_train), batch_size=a.batch,
                      shuffle=True, num_workers=a.workers, drop_last=len(train_rows) > a.batch)
    dl_v = DataLoader(Photos(val_rows, tf_val), batch_size=a.batch,
                      num_workers=a.workers)

    net = models.efficientnet_b0(weights=models.EfficientNet_B0_Weights.IMAGENET1K_V1)
    net.classifier[1] = nn.Linear(net.classifier[1].in_features, len(names))
    net = net.to(dev)
    opt = torch.optim.AdamW(net.parameters(), lr=a.lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, max(1, a.epochs))
    lossf = nn.CrossEntropyLoss(label_smoothing=0.1)
    best_path = os.path.join(a.out, 'best.pt')
    best = -1.0

    try:
        for ep in range(1, a.epochs + 1):
            net.train()
            for x, y in dl_t:
                x, y = x.to(dev), y.to(dev)
                opt.zero_grad()
                lossf(net(x), y).backward()
                opt.step()
            sched.step()

            net.eval()
            top1 = top3 = n = 0
            with torch.no_grad():
                for x, y in dl_v:
                    x, y = x.to(dev), y.to(dev)
                    p = net(x).topk(min(3, len(names)), dim=1).indices
                    top1 += (p[:, 0] == y).sum().item()
                    top3 += (p == y[:, None]).any(dim=1).sum().item()
                    n += y.numel()
            t1, t3 = 100.0 * top1 / max(1, n), 100.0 * top3 / max(1, n)
            print('Epoche %2d/%d   Top-1 %.1f %%   Top-3 %.1f %%'
                  % (ep, a.epochs, t1, t3))
            if t3 > best:                       # >= -1, also immer beim ersten Mal
                best = t3
                torch.save(net.state_dict(), best_path)
    except KeyboardInterrupt:
        print('\nAbgebrochen - exportiere den besten bisherigen Stand.')
    except RuntimeError as e:
        if 'out of memory' in str(e).lower():
            print('\nABBRUCH: GPU-Speicher voll. Kleiner rechnen:'
                  '  --batch %d   oder  --size 224' % max(4, a.batch // 2))
            return 1
        raise

    if not os.path.exists(best_path):
        print('ABBRUCH: keine einzige Epoche abgeschlossen, nichts zu exportieren.')
        return 1

    net.load_state_dict(torch.load(best_path, map_location='cpu'))
    net = net.to('cpu').eval()              # Export von der CPU, nicht von CUDA
    onnx_path = os.path.join(a.out, 'species.onnx')
    torch.onnx.export(
        net, torch.randn(1, 3, a.size, a.size), onnx_path,
        input_names=['image'], output_names=['logits'],
        dynamic_axes={'image': {0: 'batch'}, 'logits': {0: 'batch'}},
        opset_version=17)
    json.dump({'species': names, 'size': a.size, 'mean': MEAN, 'std': STD,
               'top3_val': round(best, 2), 'images': len(rows)},
              open(os.path.join(a.out, 'labels.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('\n%s  (%.1f MB)  beste Top-3 %.1f %%'
          % (onnx_path, os.path.getsize(onnx_path) / 1e6, best))
    return 0


def dry_run(a, dev, torch, nn, models):
    """Baut Netz und ONNX-Export mit Zufallsdaten - beweist die Werkzeugkette,
    ohne ein einziges Foto und ohne Training."""
    import torch.nn as _nn
    names = ['A', 'B', 'C']
    net = models.efficientnet_b0(weights=None)
    net.classifier[1] = nn.Linear(net.classifier[1].in_features, len(names))
    net.eval()
    x = torch.randn(2, 3, a.size, a.size)
    with torch.no_grad():
        out = net(x)
    assert tuple(out.shape) == (2, len(names)), out.shape
    os.makedirs(a.out, exist_ok=True)
    p = os.path.join(a.out, 'dryrun.onnx')
    torch.onnx.export(net, torch.randn(1, 3, a.size, a.size), p,
                      input_names=['image'], output_names=['logits'],
                      dynamic_axes={'image': {0: 'batch'}, 'logits': {0: 'batch'}},
                      opset_version=17)
    mb = os.path.getsize(p) / 1e6
    print('Trockenlauf auf %s: Ausgabe %s, ONNX %.1f MB -> %s'
          % (dev, tuple(out.shape), mb, p))
    return 0


def selftest():
    """Datenseite ohne torch: Dateiabgleich, Lesbarkeit, fehlende Klassen."""
    import tempfile, json as _json
    d = tempfile.mkdtemp()
    img = os.path.join(d, 'img')
    os.makedirs(os.path.join(img, 'Tilia_cordata'))
    open(os.path.join(img, 'Tilia_cordata', '1.jpg'), 'wb').write(b'x' * 50)
    mani = os.path.join(d, 'm.jsonl')
    with open(mani, 'w', encoding='utf-8') as f:
        f.write(_json.dumps({'sci': 'Tilia cordata', 'photo_id': '1', 'obs_id': '9'}) + '\n')
        f.write(_json.dumps({'sci': 'Tilia cordata', 'photo_id': '2', 'obs_id': '9'}) + '\n')
    rows, missing = rows_on_disk(mani, img)
    assert len(rows) == 1 and missing == 1, (rows, missing)
    print('  Manifestzeile ohne Datei: wird uebersprungen und gezaehlt.')

    class Broken:
        @staticmethod
        def open(p):
            raise OSError('cannot identify image file')
    good, bad = scan_readable(rows, img, Broken)
    assert good == [] and len(bad) == 1, (good, bad)
    print('  Unlesbare Datei: vor dem Training aussortiert, nicht im Lauf.')

    class Fine:
        class _Im:
            def verify(self): pass
            def __enter__(self): return self
            def __exit__(self, *e): return False
        @staticmethod
        def open(p):
            return Fine._Im()
    good2, bad2 = scan_readable(rows, img, Fine)
    assert len(good2) == 1 and bad2 == []
    print('  Lesbare Datei: bleibt.')

    tr = [{'sci': 'A'}]
    va = [{'sci': 'B'}]
    no_t, no_v = report_classes(tr, va, ['A', 'B'])
    assert no_t == ['B'] and no_v == ['A'], (no_t, no_v)
    print('  Art ohne Trainings- bzw. Validierungsbilder: wird benannt.')

    try:
        rows_on_disk(os.path.join(d, 'weg.jsonl'), img)
        raise AssertionError('haette abbrechen muessen')
    except SystemExit:
        pass
    print('  Fehlendes Manifest: klarer Abbruch statt Traceback.')
    print('Selbsttest bestanden. Fuer die Werkzeugkette:  '
          'python3 ml/train.py --dry-run')
    return 0


if __name__ == '__main__':
    sys.exit(main())
