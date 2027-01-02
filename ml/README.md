# Artenmodell: eigene Baumarterkennung, lizenzsicher

Ersetzt die Abhängigkeit von Pl@ntNet. Deren freier Schlüssel gilt **nur für
nichtkommerzielle Nutzung** mit Tageskontingent — sobald die App verkauft wird,
trägt er nicht mehr. Ein eigenes Modell läuft offline im Browser, ohne API,
ohne Kontingent, ohne Lizenzgebühr.

## Die Lizenzregel, der alles hier folgt

**Es kommt kein fremdes Bild ins Repository.** Eingecheckt wird nur
`manifest.jsonl` — pro Foto Art, Lizenz, Urheber, Quellseite, URL. Damit wird
nichts weiterverbreitet, und jedes einzelne Bild bleibt nachweisbar.

Erlaubt sind **CC0, CC BY und CC BY-SA**. Kein NC (macht ein verkauftes Produkt
angreifbar), kein ND (verbietet die Bearbeitung). Jedes Foto wird auf **seine
eigene** Lizenz geprüft: der API-Parameter `photo_license=` filtert die
*Beobachtung*, und eine Beobachtung kann über ihr zweites Bild qualifizieren,
während das erste „all rights reserved" ist.

Ein Foto ohne nennbaren Urheber wird verworfen — CC BY und CC BY-SA verlangen
die Namensnennung.

`ml/verify.py` bricht mit Fehlercode ab, statt zu warnen, und läuft in der
GitHub-Action **vor** dem Commit. Ein Manifest, das durchfällt, wird nicht
eingecheckt.

## Die Dateien

| Datei | Zweck | Netz nötig |
|---|---|---|
| `species.tsv` | 42 Straßen- und Parkbaumarten, vierte Spalte für Synonyme. Einzige Stelle zum Ändern | nein |
| `harvest.py` | fragt iNaturalist, schreibt `manifest.jsonl` | ja |
| `verify.py` | harte Lizenzprüfung, Exitcode 1 bei jedem Verstoß | nein |
| `attribution.py` | schreibt `ATTRIBUTION.md` aus dem Manifest | nein |
| `fetch.py` | lädt die Bilder nach `ml/images/` (nicht im Repo) | ja |
| `split.py` | Teilung nach Beobachtung statt nach Bild | nein |
| `train.py` | EfficientNet-B0 feinabstimmen, ONNX exportieren | nein |

Selbsttests, die ohne Netz und ohne GPU laufen. Die Action fährt sie vor
jeder Abfrage an die API:

```bash
python3 ml/harvest.py --selftest   # Lizenz, Artabgleich, Backoff, Entdopplung
python3 ml/verify.py  --selftest   # neun Fälle, jeder mit erwartetem Exitcode
python3 ml/fetch.py   --selftest   # Retry, .part-Aufräumen, kaputte Altdatei
python3 ml/train.py   --selftest   # Dateiabgleich, Lesbarkeit, fehlende Klassen
python3 ml/split.py                # keine Beobachtung auf beiden Seiten
python3 ml/train.py   --dry-run    # Werkzeugkette bis ONNX, ohne ein Foto
```

## Was ein langer Lauf sonst kippt

Im ersten Lauf über alle Arten trat beides auf, was solche Pipelines still
verdirbt. Beides ist jetzt abgefangen und durch Selbsttests festgehalten:

**Dasselbe Foto unter zwei Arten.** Entdoppelt wurde je Art, nicht über Arten
hinweg. Ein Foto, das unter mehr als einer Art auftaucht, wird jetzt aus
**allen** entfernt und benannt — welches Etikett stimmt, ist von hier aus
nicht zu entscheiden.

**Die falsche Art unter dem richtigen Namen.** `taxon_name` zieht Nachbarn,
Hybriden und Unterarten mit herein: 33 × *Alnus incana* unter Schwarzerle,
34 × *Quercus muehlenbergii* unter Roteiche, 69 × *Salix* × *fragilis* unter
Silberweide, 106 × *Tilia* × *europaea* unter den beiden Linden. Angenommen
wird nur noch die Art selbst, ihre Unterarten und ausdrücklich genannte
Synonyme.

Diese Strenge hätte zwei Arten komplett verworfen, deshalb:

- iNaturalist schreibt Hybriden mit **×** (U+00D7), die Liste mit ASCII-`x`.
  Ohne Angleichung wären alle 200 Platanen durchgefallen. Die Namen werden
  jetzt mit normalisiertem Zeichen verglichen.
- Die Schwedische Mehlbeere läuft dort als *Scandosorbus intermedia*. Dafür
  ist die **vierte Spalte** in `species.tsv` da: Synonyme, durch Komma
  getrennt.

Ebenfalls behoben: Retry mit gedeckeltem Backoff auf 429 und 5xx (404 nicht),
atomares Schreiben des Manifests, Abbruch bei leerem Manifest, liegengebliebene
`.part`-Dateien, unlesbare Bilder vor dem Training statt mittendrin, Abbruch
bei unter zwei Arten, Meldung statt Absturz bei vollem GPU-Speicher, und ein
Push mit Rebase-Wiederholung, weil auf `main` im Minutentakt anderes committet
wird.

## Auf einem anderen Rechner

**1. Manifest holen.** Entweder die GitHub-Action „Harvest training manifest"
starten (Actions → Workflow wählen → Run workflow), die das Manifest selbst
einträgt. Oder lokal:

```bash
git clone https://github.com/anayana/anayana.github.io
cd anayana.github.io
python3 ml/harvest.py --per-species 400
python3 ml/verify.py
python3 ml/attribution.py
```

**2. Bilder laden.** Das dauert und braucht Platz — 42 Arten × 400 Fotos sind
rund 16.800 Bilder, etwa 1,6 GB bei 640 px.

```bash
pip install -r ml/requirements.txt
python3 ml/fetch.py                  # erneuter Aufruf lädt nur, was fehlt
```

**3. Trainieren.**

```bash
python3 ml/train.py --epochs 12 --batch 48
```

Ergebnis: `ml/model/species.onnx` und `ml/model/labels.json`. Auf einer
gemieteten GPU sind das ein bis drei Stunden, auf CPU eher ein Tag.

**4. In die App.** Das ONNX-Modell quantisiert in `vta/` legen und über
ONNX Runtime Web laden. Quantisiert liegt EfficientNet-B0 bei 5–15 MB, das
passt in eine Offline-PWA.

## Was zu erwarten ist

Aus der Literatur, nicht geschätzt:

- **Nur Rinde, 25 Arten** ([CentralBark](https://doi.org/10.3390/a17050179)):
  EfficientNet-B3 83,2 %, ResNet-50 81,4 %, MobileNet-V3-small 76,1 %
- **Mehrere Organe, 50 Arten**
  ([arXiv 2110.03994](https://arxiv.org/pdf/2110.03994)): Blätter 94,0 %
  Top-5, Rinde 83,0 % Top-5
- Rindentextur verändert sich jahreszeitlich **weniger** als andere Organe —
  genau der Fall der Regelkontrolle im unbelaubten Zustand

Realistisch für 42 Arten: **80–90 % Top-3.** Das reicht für einen Vorschlag,
den der Kontrolleur bestätigt. Es reicht nicht, um unbeaufsichtigt zu
entscheiden, und darf auch nicht so verkauft werden. `train.py` gibt deshalb
Top-1 **und** Top-3 aus.

## Warum die Teilung nach Beobachtung zählt

Eine iNaturalist-Beobachtung enthält oft mehrere Fotos desselben Baums aus
derselben Minute. Liegen die in Training *und* Validierung, misst das Modell
sich selbst und liefert eine Genauigkeit, die im Feld nicht existiert.
`split.py` gruppiert deshalb nach `obs_id` und hat dafür einen eigenen
Selbsttest.

## Offen

- **Organe.** iNaturalist kennzeichnet nicht, ob ein Foto Rinde, Blatt oder
  Habitus zeigt — im Manifest steht `organ: unknown`. Organbeschriftete Daten
  gäbe es in [Pl@ntNet-300K v2](https://zenodo.org/records/10419064)
  (306.087 Bilder, 1.000 Arten), dort aber **mit Lizenz pro Bild**
  (cc-by-sa, cc-by-nc, cc-by-nc-sa) — die `-nc`-Bilder müssen vor jeder
  kommerziellen Nutzung heraus. Datensatz-Ebene CC BY 4.0, Code BSD-2.
- **Winterknospen** sind in der gefundenen Literatur nicht behandelt.
- **Die Messung, die zählt**, ist nicht die Validierung auf iNaturalist-Fotos,
  sondern die Trefferquote an echten Straßenbäumen bei schlechtem Licht.
