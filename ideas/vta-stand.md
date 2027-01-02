# VTA – Stand und weiteres Vorgehen

Stand: 2. Januar 2027 · vta 3.0.0 / baum 3.44.0 · Commit `8982147`

Alle Zahlen hier sind aus dem Code ausgezählt, nicht geschätzt. Was nicht
belegt ist, steht unter „noch zu prüfen" und ist als solches gekennzeichnet.

---

## Die drei Pakete auf einen Blick

| | Paket 1 · Übungs-App | Paket 2 · Feld-App | Paket 3 · Büro |
|---|---|---|---|
| Stand | läuft, Inhalt zu dünn | weit, das Herzstück | **so gut wie nichts** |
| Code | 41 KB + 52 KB + 19 KB | 543 KB Hauptdatei | kein eigener Teil |
| größter Mangel | Fragenmenge | GeoPackage, Übungsfall aus dem Feld | die ganze Oberfläche |
| Aufwand bis brauchbar | mittel | klein | groß |

---

## Paket 1 · Übungs-App

### Was da ist

| Sache | Menge |
|---|---|
| Lehrfälle | 20 |
| Schadensfamilien | 5 |
| Schemazeichnungen | 11 |
| Fotos (fremde, CC-lizenziert, mit Nachweis) | 9 |
| **Lehrfälle ohne Foto** | **11 von 20** |
| Artenprofile (neu) | 10 |
| Schaderreger (neu) | 10 |
| erzeugte Fragen (neu) | 37 |
| belegte Quellen, alle erreichbar geprüft | 11 |
| strittige Punkte, bewusst nicht gelehrt | 3 |

Dazu: Leitner-Wiederholung (0/1/3/7/21/60 Tage), Prüfungsmodus
(10 Fragen, Bestehensgrenze 7), ein eigener Modus „Messen & Rechnen",
Fortschritt und Tagesstreak, alles auf dem Gerät.

**Die Fragen werden erzeugt, nicht abgeschrieben.** Aus jeder belegten Zeile
entstehen drei Formen: Art → Erreger, Erreger → Art, Befund → Folge für die
Kontrolle. Ablenker sind immer echte Erreger, die an diesem Baum nur nicht zu
erwarten sind — nie erfundene Namen. Unter jeder Begründung steht die Quelle
als Link.

Die 11 Lehrfälle ohne Foto: `ribbing`, `cavity-base`, `soil-heave`,
`root-cut`, `crack-long`, `included-bark`, `deadwood`, `topping`,
`compaction`, `hazard-beam`, `sound-tree`.

### Was fehlt

1. **Fragenmenge.** 37 gegen über 500 im FLL-Pool. Jede weitere Art bringt
   etwa 3–4 Fragen, jeder weitere Erreger etwa 2–3.
2. **Fotos für die restlichen 11 Fälle.** Schemazeichnungen lehren die Form,
   nicht das Erkennen.
3. **Artenerkennung am Baum.** Die Idee — Handy auf den Baum halten, Art
   erkennen, Fragen dazu bekommen — hängt an Paket 2 und an der ML-Strecke.

### Warum es keinen fertigen Fragenkatalog gibt

Geprüft und als nicht verwendbar verworfen:

| Quelle | Warum nicht |
|---|---|
| FLL-Pool (500+ Fragen) | nicht veröffentlicht |
| easy-quizzz | kostenpflichtig, fremdes Werk |
| Quizlet-Decks | Urheberrecht liegt bei den Erstellern |
| Arbofux | frei lesbar, aber **ohne offene Lizenz** |

Darum: selbst bauen, aus belegten Fachquellen. Das ist der einzige Weg, der
lizenzsicher ist.

---

## Paket 2 · Feld-App

### Was da ist

- **AR-Messung** (WebXR, ARCore-Anker, three.js), Marker am Baum,
  Durchmesser vom Stamm weg, Schäden dort angeheftet, wo sie sind
- **Kameramodus mit Kompass** als Rückfall für Geräte ohne AR
- **9 Normprofile**: `fll`, `onorm`, `vssg`, `bvc`, `ee`, `fi`, `eac`,
  `quant`, `generic`
- **Kataster-Import fremder Register**: Berlin (`art_bot`/`kennzeich`),
  Wien (`baumnummer`), Tallinn (`aadress`)
- **Export**: CSV, GeoJSON, **.docx** (von Hand geschrieben, ohne Bibliothek)
- **Kartenblätter** zum Ausdrucken, OSM-Anbindung, OSM-Upload eigener Bäume
- **Nachfotografieren mit Zielhilfe** (`ghost.js`) — denselben Baum im
  Folgejahr aus derselben Richtung aufnehmen
- **Sprachbedienung** (46 KB), Schadensmarken am Baum, Nadeln im Foto
- **Nutzer, Rechte, Prüfspur** auf dem Gerät
- **Unterschrift**, Methodenteil, Forschungsexport
- Alles offline, alle Daten auf dem Gerät

### Was fehlt

1. **GeoPackage-Export.** Fehlt. Das ist das Format, mit dem QGIS und die
   Ämter arbeiten. CSV und GeoJSON reichen nicht als Zusage an eine Kommune.
2. **„Als Übungsfall speichern"** — aus dem Feld in Paket 1. Steht seit
   Langem auf der Liste, ist nicht angefangen. Das ist die Brücke zwischen
   den Paketen und gleichzeitig das, was den Fallbestand wachsen lässt, ohne
   dass jemand Fälle erfinden muss.
3. **Mehrere Nutzer über mehrere Geräte.** Rechte gibt es, aber nur lokal.
4. **Pl@ntNet-Ersatz.** Der freie Schlüssel ist **ausdrücklich nicht
   kommerziell** nutzbar. Solange das so bleibt, darf die Artenerkennung in
   keinem verkauften Paket über Pl@ntNet laufen.

---

## Paket 3 · Büro

### Was da ist

Ein **Office-Reiter innerhalb der Feld-App**. Er kann:

- Bäume holen und einlesen (Adressabfrage, Stückzahl, Import)
- Export: GeoJSON, CSV, Fotos einzeln, Forschungsbündel
- OSM-Upload mit Anmeldung
- Aufräumen: verschobene Positionen, gelöschte Bäume, Wegespur, Zurücksetzen

### Was fehlt

**Alles, was ein Büroarbeitsplatz ist.** Es gibt keine eigene Oberfläche, kein
Reiterwerk zwischen Kartenansicht und Zahlenwerk, keine Mehrbaum-Bearbeitung,
keine Auftragsverwaltung, keine Serienberichte, keine Auswertung über den
Bestand.

**Das ist der größte Bedarf der drei Pakete** — und zugleich das, was ein
Kunde am ehesten als „Rundum-sorglos" kauft. Die Feld-App allein verkauft
sich schwerer als Feld plus Büro, weil die Kommune im Büro sitzt.

---

## Die ML-Strecke (Artenerkennung)

Vollständig gebaut, **lizenzsicher**, aber **noch nie trainiert**.

| | |
|---|---|
| Manifest | 2.520 Fotos, 42 Arten, genau 60 je Art |
| Lizenzen | nur CC0, CC BY, CC BY-SA — NC und ND werden abgewiesen |
| Nachweisdatei | 2.661 Zeilen, aus dem Manifest erzeugt |
| Selbsttests | 5, laufen im Runner vor jedem Durchgang |
| Modell | EfficientNet-B0 → ONNX → im Browser, offline |
| Trainiert | **nein** — GPU kostet Geld, bewusst aufgeschoben |

Zwei Fehler hat ein echter Durchgang gefunden und sie sind behoben:
Fotos, die unter zwei Arten lagen (würden als falsche Art gelernt), und die
Schreibweise `×` gegen `x`, die ausgerechnet die Platane — den wichtigsten
Straßenbaum — komplett verworfen hätte.

Nicht bewiesen: `fetch.py` ist nie über 16.800 echte Downloads gelaufen, und
`train.py` ist nie gelaufen. Dieser Rechner hat weder Netz nach außen noch
torch. Bewiesen sind die Fehlerpfade und die Datenseite.

---

## Markt — was belegt ist und was nicht

### Belegt

| Anbieter | Preis |
|---|---|
| Arbora | 50 / 100 € im Monat |
| Green GIS | 249–899 € (die „1 €/Baum" ist ein Schlagzeilenpreis für winzige Bestände; die Deckelung ist der echte Preis) |
| Treesta | 499 € einmalig |
| TreeManager | 3.499 € |
| Arbokat | 226,10 € im Jahr |

| Zahl | Wert |
|---|---|
| Gemeinden in Deutschland | 10.775 |
| davon über 50.000 Einwohner | 193 (132 mit Baumschutzsatzung) |
| GaLaBau-Betriebe | 19.898 |
| FLL-Lehrgang | 795–1.550 € zuzüglich 320–395 € Prüfungsgebühr |

**BT-Drs. 21/6203 (Mai 2026):** es gibt kein konsolidiertes nationales
Baumdatenregister; die BASt soll ein einheitliches nationales Baumkataster
aufbauen. Das ist der stärkste Beleg dafür, dass der Markt in Bewegung ist.

**QField 4.1 „Barents Sea" (März 2026):** 3D-Gelände, COGO,
Hintergrund-Aufzeichnung auf iOS. 4.2 verspricht Zentimetergenauigkeit, 4.4
im Dezember 2026. Aber: WMS/WFS/XYZ werden beim Export zu statischen Rastern
eingefroren, Höhen kommen voreingestellt aus einem 30-m-Modell aus dem Netz.
**Ein allgemeiner Datensammler ohne jede Baumlogik.**

### Die Preisgrenze, die alles bestimmt

Was ein Baumkontrolleur je Baum bekommt:

- **1,00–2,50 €** angestellt oder als Subunternehmer
- **bis 5,00 €** vollständig selbstständig auf Rechnung

Daraus folgt zwingend: **Preis je Baum ist tot.** 1 €/Baum/Jahr fräße 40–100 %
des Umsatzes des Kontrolleurs. Der Einzelplatz muss bei **19–29 € im Monat**
liegen. Alles darüber verkauft sich an Einzelpersonen nicht.

### Noch zu prüfen — nicht geraten

- **„PTS"** konnte ich nicht als Produkt oder Verfahren bestimmen. Das kann
  der direkteste Wettbewerber sein. **Das ist die wichtigste offene Frage.**
- **Arbovia, arbus, BaumManager** veröffentlichen keine Preise.
- Die Lücke zwischen Messen und Dokumentieren ist ein **Schluss aus fehlenden
  Belegen**, kein Beleg. Sie ist nicht nachgewiesen.

### Was kein Unterscheidungsmerkmal ist

**Offline-Betrieb.** Arbora, Arbonet/Arbokat und Arbovia werben alle damit.
Meine frühere Annahme war falsch.

---

## Weiteres Vorgehen — in dieser Reihenfolge

### 1. Artenprofile ausbauen (Paket 1, läuft)

Von 10 auf 25–30 Arten, jede gegen Fachquellen belegt. Zielmarke: über 150
Fragen. Das ist die einzige Arbeit, die ohne Geld und ohne fremde Zusage
vorangeht.

### 2. GeoPackage-Export (Paket 2, klein)

Ohne dieses Format ist die Feld-App für ein Amt nicht anschlussfähig. Kleiner
Aufwand, große Wirkung im Verkaufsgespräch.

### 3. „Als Übungsfall speichern" (Brücke 2 → 1, klein)

Jeder Befund im Feld kann ein Lehrfall werden. Löst das Fotoproblem von
Paket 1 dauerhaft und kostet nichts.

### 4. Büro-Oberfläche anfangen (Paket 3, groß)

Eine Anwendung mit Reitern: Karte ↔ Zahlenwerk ↔ Berichte. Erst das macht
aus drei Teilen ein Produkt. Größter Aufwand, größter Bedarf.

### 5. Artenerkennung trainieren (ML)

**Kostet GPU-Zeit, also Geld.** Erst nach ausdrücklicher Freigabe mit
genanntem Preis. Die Strecke ist fertig und wartet.

### Offene Punkte, die nicht an mir liegen

- **Sichtbarkeit des Repos** musst du selbst setzen (Settings → Danger Zone).
  Der Proxy hier verweigert Schreibzugriff auf Repo-Einstellungen. Zu
  bedenken: bei einer rein clientseitigen App ist das ausgelieferte
  JavaScript ohnehin lesbar; privates Repo **mit** laufenden Pages braucht
  einen bezahlten Tarif. Die wirksamen Hebel sind Minifizierung und
  serverseitige Verlagerung des wertvollen Teils.
- **„PTS" klären** — siehe oben.
- Angeboten, noch nicht entschieden: Minifizierung im Quarto-Build und
  Urheberrechtskopf in den VTA-Dateien.

---

## Laufende Prüfungen

| Workflow | Was er prüft | Wann |
|---|---|---|
| `check-sources.yml` | ob jede Quellen-URL noch antwortet | monatlich + bei jeder Änderung |
| `ml-harvest.yml` | Ernte, Lizenzprüfung, Nachweis | auf Abruf |
| `publish.yml` | Quarto-Bau der Website | bei Push |

Die Artenkunde wurde nicht nur mit Unit-Tests geprüft, sondern im Browser
durchgeklickt: Schirm öffnet, antwortet, begründet, verlinkt die Quelle,
zählt mit. Dabei fiel auf, dass `app.js` bereits `SPECIES` deklariert — die
doppelte Deklaration hatte die ganze Datei beim Parsen getötet, lautlos: der
Knopf fehlte einfach. Seither werden alle Bezeichner gegeneinander geprüft.
