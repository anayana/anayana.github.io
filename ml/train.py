#!/usr/bin/env python3
# =============================================================================
# TRAINING: EfficientNet-B0, feinabgestimmt, Export nach ONNX
#
# Zwei Dinge, die hier bewusst anders sind als im ueblichen Beispielcode:
#
# 1. DIE TEILUNG GEHT UEBER DIE BEOBACHTUNG, NICHT UEBER DAS BILD.
#    Eine iNaturalist-Beobachtung enthaelt oft mehrere Fotos desselben Baums
#    aus derselben Minute. Landen die in Training UND Validierung, misst man
#    sich selbst und bekommt eine Genauigkeit, die im Feld nicht existiert.
#    Deshalb wird nach obs_id gruppiert geteilt.
#
# 2. DAS MODELL SAGT NICHT "DIE ART IST X".
#    Ausgegeben werden die drei wahrscheinlichsten Arten mit Wahrscheinlichkeit.
#    Die Literatur liegt bei reiner Rinde um 80 Prozent bei 25 Arten - das
#    reicht fuer einen Vorschlag, den der Kontrolleur bestaetigt, und fuer
#    nichts weiter.
# =============================================================================
import argparse, json, os, random, sys, collections

def need(mod):
    try:
        return __import__(mod)
    except ImportError:
        print('%s fehlt:  pip install -r ml/requirements.txt' % mod)
        sys.exit(1)

need('torch'); need('torchvision')
import torch, torch.nn as nn
from torch.utils.data import Dataset, DataLoader
from torchvision import transforms, models
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from split import split_by_observation   # eigene Datei, eigener Selbsttest


class Photos(Dataset):
    def __init__(self, rows, root, labels, tf):
        self.rows, self.root, self.labels, self.tf = rows, root, labels, tf

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, i):
        r = self.rows[i]
        p = os.path.join(self.root, r['sci'].replace(' ', '_'), r['photo_id'] + '.jpg')
        im = Image.open(p).convert('RGB')
        return self.tf(im), self.labels[r['sci']]


def main():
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
    a = ap.parse_args()

    rows = [json.loads(l) for l in open(a.manifest, encoding='utf-8') if l.strip()]
    rows = [r for r in rows if os.path.exists(
        os.path.join(a.images, r['sci'].replace(' ', '_'), r['photo_id'] + '.jpg'))]
    if not rows:
        print('keine Bilder gefunden - erst  python3 ml/fetch.py'); return 1

    names = sorted({r['sci'] for r in rows})
    labels = {s: i for i, s in enumerate(names)}
    train_rows, val_rows = split_by_observation(rows, a.val_frac, a.seed)
    print('%d Bilder, %d Arten -> %d Training / %d Validierung'
          % (len(rows), len(names), len(train_rows), len(val_rows)))

    norm = transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])
    tf_train = transforms.Compose([
        transforms.RandomResizedCrop(a.size, scale=(0.5, 1.0)),
        transforms.RandomHorizontalFlip(),
        transforms.ColorJitter(0.3, 0.3, 0.3, 0.05),   # Licht und Jahreszeit
        transforms.ToTensor(), norm])
    tf_val = transforms.Compose([
        transforms.Resize(int(a.size * 1.15)), transforms.CenterCrop(a.size),
        transforms.ToTensor(), norm])

    dev = 'cuda' if torch.cuda.is_available() else 'cpu'
    print('Rechnet auf %s' % dev)
    dl_t = DataLoader(Photos(train_rows, a.images, labels, tf_train),
                      batch_size=a.batch, shuffle=True, num_workers=4, drop_last=True)
    dl_v = DataLoader(Photos(val_rows, a.images, labels, tf_val),
                      batch_size=a.batch, num_workers=4)

    net = models.efficientnet_b0(weights=models.EfficientNet_B0_Weights.IMAGENET1K_V1)
    net.classifier[1] = nn.Linear(net.classifier[1].in_features, len(names))
    net = net.to(dev)
    opt = torch.optim.AdamW(net.parameters(), lr=a.lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, a.epochs)
    lossf = nn.CrossEntropyLoss(label_smoothing=0.1)

    os.makedirs(a.out, exist_ok=True)
    best = 0.0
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
        print('Epoche %2d/%d   Top-1 %.1f %%   Top-3 %.1f %%' % (ep, a.epochs, t1, t3))
        if t3 > best:
            best = t3
            torch.save(net.state_dict(), os.path.join(a.out, 'best.pt'))

    net.load_state_dict(torch.load(os.path.join(a.out, 'best.pt'), map_location=dev))
    net.eval()
    onnx_path = os.path.join(a.out, 'species.onnx')
    torch.onnx.export(
        net, torch.randn(1, 3, a.size, a.size, device=dev), onnx_path,
        input_names=['image'], output_names=['logits'],
        dynamic_axes={'image': {0: 'batch'}, 'logits': {0: 'batch'}},
        opset_version=17)
    json.dump({'species': names, 'size': a.size,
               'mean': [0.485, 0.456, 0.406], 'std': [0.229, 0.224, 0.225],
               'top3_val': round(best, 2)},
              open(os.path.join(a.out, 'labels.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    mb = os.path.getsize(onnx_path) / 1e6
    print('\n%s  (%.1f MB)  beste Top-3 %.1f %%' % (onnx_path, mb, best))
    print('Quantisieren fuer das Handy:  python3 -m onnxruntime.quantization.preprocess ...')
    return 0


if __name__ == '__main__':
    sys.exit(main())
