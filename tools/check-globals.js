#!/usr/bin/env node
/* ============================================================================
   ZWEI DATEIEN, DERSELBE NAME

   Die App laedt ihre Teile als gewoehnliche Skripte in denselben Namensraum.
   Zwei `const` mit demselben Namen sind dort kein Schoenheitsfehler, sondern
   ein SyntaxError beim Parsen - und der toetet die ganze zweite Datei. Das
   faellt nicht auf: es fehlt dann ein Knopf, nicht eine Fehlermeldung.

   Zweimal passiert: `SPECIES` in species.js gegen app.js, und `T` in gpkg.js
   gegen app.js. Beide Male erst im Browser aufgefallen, nach der Arbeit.

   Diese Pruefung liest alle Dateien eines Ordners, sammelt die Bezeichner der
   obersten Ebene und meldet jeden, der in mehr als einer Datei deklariert
   wird. Bricht mit Fehlercode ab.
   ========================================================================= */
const fs = require('fs'), path = require('path');

const dirs = process.argv.slice(2);
if (!dirs.length) { console.error('Aufruf: check-globals.js <ordner> [<ordner> …]'); process.exit(2); }

/* Deklarationen auf Spalte 0 - alles Eingerueckte steht in einer Funktion
   oder einem Block und kann nicht kollidieren. */
const DECL = /^(?:const|let|var|function|class)\s+([A-Za-z_$][\w$]*)/;

let bad = 0;
dirs.forEach(dir => {
  const files = fs.readdirSync(dir).filter(f => f.endsWith('.js')).sort();
  const where = new Map();
  files.forEach(f => {
    const src = fs.readFileSync(path.join(dir, f), 'utf8');
    src.split('\n').forEach(line => {
      const m = DECL.exec(line);
      if (!m) return;
      if (!where.has(m[1])) where.set(m[1], new Set());
      where.get(m[1]).add(f);
    });
  });
  const clash = [...where.entries()].filter(([, fs2]) => fs2.size > 1);
  console.log(dir + ': ' + files.length + ' Dateien, ' + where.size + ' Bezeichner');
  if (!clash.length) { console.log('  keine Kollision'); return; }
  clash.sort().forEach(([n, fs2]) => {
    console.log('  KOLLISION  ' + n.padEnd(20) + [...fs2].join(', '));
    bad++;
  });
});

if (bad) {
  console.log('\nABBRUCH - ' + bad + ' Name(n) in mehr als einer Datei.');
  console.log('Die zweite Datei stirbt beim Parsen und nimmt alles mit, was in ihr steht.');
  process.exit(1);
}
console.log('\nkein Name doppelt vergeben');
