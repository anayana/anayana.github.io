/* ============================================================================
   GEOPACKAGE - VON HAND GESCHRIEBEN

   Ein GeoPackage ist eine SQLite-Datei mit vorgeschriebenen Tabellen. Es gibt
   SQLite als WebAssembly, aber das sind anderthalb Megabyte in einer App, die
   im Wald ohne Netz aufgehen muss. docx.js schreibt das .docx hier auch von
   Hand. Also wird auch die SQLite-Datei von Hand geschrieben: Seiten, gpB-Baum,
   Datensaetze, Ueberlaufseiten.

   Warum ueberhaupt: CSV und GeoJSON kann die App schon. GeoPackage ist das
   Format, in dem ein Amt arbeitet - QGIS oeffnet es als Ebene, mit Typen,
   Koordinatenbezug und Sachdaten in einer Datei. Ohne das ist die Feld-App
   an keine Verwaltung anschlussfaehig.

   Geprueft wird nicht durch Hinsehen: gpkgSelftest() baut eine Datei und
   liest sie nach; das Pruefskript oeffnet sie zusaetzlich mit echtem SQLite
   und laesst PRAGMA integrity_check darueber laufen. Ein gpB-Baum, den man
   falsch verkettet hat, sieht von aussen aus wie eine Datei.
   ========================================================================= */

const GP_PAGE = 4096;        /* Seitengroesse. Potenz von zwei, 512..65536.  */
const GP_SRS  = 4326;        /* WGS 84 - die App rechnet in Grad.            */
const GP_USER_VERSION = 10200;             /* GeoPackage 1.2                 */
const GP_APP_ID = 0x47504B47;              /* "GPKG"                         */
const GP_SQLITE_VERSION = 3045000;

/* ---------------------------------------------------------------- Bytes -- */

const gpUtf8 = (s) => {
  /* TextEncoder gibt es ueberall, wo es WebXR gibt. Der Rueckfall ist fuer
     den Pruefstand, der die Datei ohne Browser baut. */
  if (typeof TextEncoder !== 'undefined') return new TextEncoder().encode(String(s));
  return Uint8Array.from(unescape(encodeURIComponent(String(s))), c => c.charCodeAt(0));
};

/* SQLite-Varint: bis zu neun Bytes, sieben Nutzbits je Byte, hoechstwertiges
   zuerst, Fortsetzungsbit gesetzt solange weitere folgen. */
function gpVarint(n) {
  if (!(n >= 0) || Math.floor(n) !== n) throw new Error('varint: ' + n);
  if (n <= 127) return [n];
  if (n > Number.MAX_SAFE_INTEGER) throw new Error('varint zu gross: ' + n);
  const out = [];
  let v = n;
  while (v > 0) { out.unshift(v % 128); v = Math.floor(v / 128); }
  for (let i = 0; i < out.length - 1; i++) out[i] |= 0x80;
  return out;
}

/* Zweierkomplement, hoechstwertiges Byte zuerst. */
function gpIntBytes(v, n) {
  const b = new Array(n);
  let x = BigInt(Math.trunc(v));
  if (x < 0n) x += (1n << BigInt(n * 8));
  for (let i = n - 1; i >= 0; i--) { b[i] = Number(x & 0xFFn); x >>= 8n; }
  return b;
}

function gpF64(v) {
  const b = new ArrayBuffer(8);
  new DataView(b).setFloat64(0, v, false);
  return Array.from(new Uint8Array(b));
}

/* ------------------------------------------------------------ Datensatz -- */
/* Kopf: Laenge des Kopfes als Varint, dann je Spalte ein Typ-Varint.
   Rumpf: die Werte in derselben Reihenfolge. NULL, 0 und 1 stehen ganz im
   Typ und belegen im Rumpf nichts. */

function gpRecord(vals) {
  const types = [], body = [];
  vals.forEach(c => {
    const v = c.v;
    if (v == null) { types.push(0); return; }
    if (c.t === 'int') {
      const x = Math.trunc(v);
      if (x === 0) { types.push(8); return; }
      if (x === 1) { types.push(9); return; }
      let w = 8;
      if (x >= -128 && x <= 127) w = 1;
      else if (x >= -32768 && x <= 32767) w = 2;
      else if (x >= -2147483648 && x <= 2147483647) w = 4;
      types.push(w === 1 ? 1 : w === 2 ? 2 : w === 4 ? 4 : 6);
      gpIntBytes(x, w).forEach(b => body.push(b));
      return;
    }
    if (c.t === 'real') { types.push(7); gpF64(v).forEach(b => body.push(b)); return; }
    if (c.t === 'blob') {
      const u = v; types.push(12 + 2 * u.length);
      for (let i = 0; i < u.length; i++) body.push(u[i]);
      return;
    }
    const u = gpUtf8(v);                                     /* text */
    types.push(13 + 2 * u.length);
    for (let i = 0; i < u.length; i++) body.push(u[i]);
  });
  const tb = [];
  types.forEach(t => gpVarint(t).forEach(b => tb.push(b)));
  /* Die Kopflaenge zaehlt sich selbst mit, also so lange wiederholen, bis
     die Laenge des Laengen-Varints stehen bleibt. */
  let n = 1;
  for (;;) {
    const len = gpVarint(tb.length + n).length;
    if (len === n) break;
    n = len;
  }
  return Uint8Array.from(gpVarint(tb.length + n).concat(tb).concat(body));
}

/* ------------------------------------------------------------- Zellen ---- */
/* Passt ein Datensatz nicht auf eine Seite, bleibt ein berechneter Anfang
   stehen und der Rest wandert in Ueberlaufseiten. Die Formel steht so im
   Dateiformat; frei erfunden waere sie eine stille Dateizerstoerung. */

function gpSplit(P, leafIndex) {
  const U = GP_PAGE;
  const X = leafIndex ? (Math.floor((U - 12) * 64 / 255) - 23)
                      : (U - 35);
  if (P <= X) return P;
  const M = Math.floor((U - 12) * 32 / 255) - 23;
  const K = M + ((P - M) % (U - 4));
  return K <= X ? K : M;
}

function gpChunks(payload, local) {
  const out = [];
  let at = local;
  while (at < payload.length) {
    out.push(payload.subarray(at, Math.min(at + (GP_PAGE - 4), payload.length)));
    at += GP_PAGE - 4;
  }
  return out;
}

/* Tabellenzelle: Nutzlaenge, rowid, Anfang der Nutzlast, ggf. Zeiger. */
function gpTableCell(rowid, payload) {
  const P = payload.length, local = gpSplit(P, false);
  const head = gpVarint(P).concat(gpVarintSigned(rowid));
  const n = head.length + local + (local < P ? 4 : 0);
  const b = new Uint8Array(n);
  b.set(head, 0);
  b.set(payload.subarray(0, local), head.length);
  return { rowid: rowid, bytes: b, ovAt: local < P ? head.length + local : -1,
           chunks: local < P ? gpChunks(payload, local) : [] };
}

/* Indexzelle: wie oben, aber ohne rowid davor - der steht als letzte Spalte
   im Datensatz selbst. */
function gpIndexCell(payload) {
  const P = payload.length, local = gpSplit(P, true);
  const head = gpVarint(P);
  const n = head.length + local + (local < P ? 4 : 0);
  const b = new Uint8Array(n);
  b.set(head, 0);
  b.set(payload.subarray(0, local), head.length);
  return { bytes: b, ovAt: local < P ? head.length + local : -1,
           chunks: local < P ? gpChunks(payload, local) : [] };
}

/* --------------------------------------------------------------- Baum ---- */
/* Zellen werden von links nach rechts auf Blaetter verteilt; reicht ein Blatt
   nicht, kommt eine Ebene darueber, und so weiter, bis eine Wurzel uebrig
   ist. Rekursiv, nicht geschaetzt - ein Bestand mit zehntausend Baeumen
   braucht mehr als eine Ebene. */

function gpLeaves(cells, kind, reserve) {
  const cap = GP_PAGE - 8 - reserve;
  const out = [];
  let cur = [], used = 0;
  cells.forEach(c => {
    const need = c.bytes.length + 2;
    if (cur.length && used + need > cap) { out.push({ kind: kind, leaf: true, cells: cur }); cur = []; used = 0; }
    if (need > cap) throw new Error('Zelle passt auf keine Seite: ' + need);
    cur.push(c); used += need;
  });
  out.push({ kind: kind, leaf: true, cells: cur });
  return out;
}

function gpMaxKey(node) {
  if (node.leaf) return node.cells.length ? node.cells[node.cells.length - 1].rowid : 0;
  return gpMaxKey(node.kids[node.kids.length - 1]);
}

function gpTree(nodes, kind, reserve) {
  if (nodes.length === 1) return nodes[0];
  const cap = GP_PAGE - 12 - reserve;
  const up = [];
  let kids = [], used = 0;
  nodes.forEach(nd => {
    /* Eine Innenzelle traegt vier Byte Kindzeiger und den Schluessel. */
    const need = 4 + 9 + 2;
    if (kids.length && used + need > cap) { up.push({ kind: kind, leaf: false, kids: kids }); kids = []; used = 0; }
    kids.push(nd); used += need;
  });
  up.push({ kind: kind, leaf: false, kids: kids });
  return gpTree(up, kind, reserve);
}

function gpNodes(root, acc) {
  acc = acc || [];
  acc.push(root);
  if (!root.leaf) root.kids.forEach(k => gpNodes(k, acc));
  return acc;
}

/* -------------------------------------------------------------- Seiten --- */

function gpWriteNode(buf, pageNo, node) {
  const off = (pageNo === 1) ? 100 : 0;
  const base = (pageNo - 1) * GP_PAGE;
  const dv = new DataView(buf.buffer);
  const leaf = node.leaf;
  const type = leaf ? (node.kind === 'index' ? 0x0A : 0x0D)
                    : (node.kind === 'index' ? 0x02 : 0x05);
  const cells = leaf ? node.cells
    : node.kids.slice(0, -1).map((k, i) => {
        const key = gpMaxKey(k);
        const kb = gpVarintSigned(key);
        const b = new Uint8Array(4 + kb.length);
        new DataView(b.buffer).setUint32(0, k.page, false);
        b.set(kb, 4);
        return { bytes: b };
      });
  const hdr = leaf ? 8 : 12;
  let total = 0;
  cells.forEach(c => total += c.bytes.length);
  let content = GP_PAGE - total;
  if (content < off + hdr + cells.length * 2) throw new Error('Seite laeuft ueber');

  buf[base + off] = type;
  dv.setUint16(base + off + 1, 0, false);                    /* kein Freiblock */
  dv.setUint16(base + off + 3, cells.length, false);
  dv.setUint16(base + off + 5, content === GP_PAGE ? 0 : content, false);
  buf[base + off + 7] = 0;
  if (!leaf) dv.setUint32(base + off + 8, node.kids[node.kids.length - 1].page, false);

  let at = content;
  cells.forEach((c, i) => {
    dv.setUint16(base + off + hdr + i * 2, at, false);
    buf.set(c.bytes, base + at);
    if (c.ovAt >= 0) dv.setUint32(base + at + c.ovAt, c.ovPage, false);
    at += c.bytes.length;
  });
}

function gpWriteOverflow(buf, pageNo, chunk, next) {
  const base = (pageNo - 1) * GP_PAGE;
  new DataView(buf.buffer).setUint32(base, next, false);
  buf.set(chunk, base + 4);
}

/* ------------------------------------------------------------ Geometrie -- */
/* GeoPackage-Binaerkopf "GP", dann WKB. Kein Umschlag, kleine Bytefolge. */

function gpPoint(lon, lat) {
  const b = new Uint8Array(8 + 21);
  const dv = new DataView(b.buffer);
  b[0] = 0x47; b[1] = 0x50;            /* GP   */
  b[2] = 0;                            /* Fassung 0 */
  b[3] = 0x01;                         /* kleine Bytefolge, kein Umschlag */
  dv.setInt32(4, GP_SRS, true);
  b[8] = 1;                            /* WKB: kleine Bytefolge */
  dv.setUint32(9, 1, true);            /* 1 = Point */
  dv.setFloat64(13, lon, true);
  dv.setFloat64(21, lat, true);
  return b;
}

const GP_WGS84 =
  'GEOGCS["WGS 84",DATUM["WGS_1984",SPHEROID["WGS 84",6378137,298.257223563,'
  + 'AUTHORITY["EPSG","7030"]],AUTHORITY["EPSG","6326"]],PRIMEM["Greenwich",0,'
  + 'AUTHORITY["EPSG","8901"]],UNIT["degree",0.0174532925199433,'
  + 'AUTHORITY["EPSG","9122"]],AUTHORITY["EPSG","4326"]]';

/* Negative rowid: gpkg_spatial_ref_sys hat srs_id -1, und srs_id ist dort der
   rowid. Neun Bytes, Zweierkomplement - acht mal sieben Bits, dann acht. */
function gpVarintSigned(n) {
  if (n >= 0) return gpVarint(n);
  let x = BigInt(Math.trunc(n)) & 0xFFFFFFFFFFFFFFFFn;
  const lastByte = Number(x & 0xFFn);
  let r = x >> 8n;
  const out = [];
  for (let i = 0; i < 8; i++) { out.unshift(Number(r & 0x7Fn) | 0x80); r >>= 7n; }
  out.push(lastByte);
  return out;
}

/* ------------------------------------------------------ Die Pflichttabellen */

const GP_SQL_SRS =
  'CREATE TABLE gpkg_spatial_ref_sys (srs_name TEXT NOT NULL, srs_id INTEGER NOT '
+ 'NULL PRIMARY KEY, organization TEXT NOT NULL, organization_coordsys_id INTEGER '
+ 'NOT NULL, definition TEXT NOT NULL, description TEXT)';

const GP_SQL_CONTENTS =
  "CREATE TABLE gpkg_contents (table_name TEXT NOT NULL PRIMARY KEY, data_type TEXT "
+ "NOT NULL, identifier TEXT UNIQUE, description TEXT DEFAULT '', last_change "
+ "DATETIME NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')), min_x DOUBLE, "
+ "min_y DOUBLE, max_x DOUBLE, max_y DOUBLE, srs_id INTEGER, CONSTRAINT "
+ "fk_gc_r_srs_id FOREIGN KEY (srs_id) REFERENCES gpkg_spatial_ref_sys(srs_id))";

const GP_SQL_GEOMCOLS =
  'CREATE TABLE gpkg_geometry_columns (table_name TEXT NOT NULL, column_name TEXT '
+ 'NOT NULL, geometry_type_name TEXT NOT NULL, srs_id INTEGER NOT NULL, z TINYINT '
+ 'NOT NULL, m TINYINT NOT NULL, CONSTRAINT pk_geom_cols PRIMARY KEY (table_name, '
+ 'column_name), CONSTRAINT uk_gc_table_name UNIQUE (table_name), CONSTRAINT '
+ 'fk_gc_tn FOREIGN KEY (table_name) REFERENCES gpkg_contents(table_name), '
+ 'CONSTRAINT fk_gc_srs FOREIGN KEY (srs_id) REFERENCES gpkg_spatial_ref_sys (srs_id))';

const gpT = (v) => ({ t: 'text', v: v });
const gpI = (v) => ({ t: 'int',  v: v });
const gpR = (v) => ({ t: 'real', v: v });
const gpB = (v) => ({ t: 'blob', v: v });
const gpN = { t: 'null', v: null };

/* --------------------------------------------------------------- Bauen ---- */

function gpkgBuild(opts) {
  const layer  = opts.table || 'baeume';
  const cols   = opts.columns || [];
  const rows   = opts.rows || [];
  const descr  = opts.description || '';
  const when   = opts.when || new Date().toISOString().replace(/Z$/, '0Z');

  if (!/^[A-Za-z_][A-Za-z0-9_]*$/.test(layer))
    throw new Error('Ebenenname taugt nicht als Tabellenname: ' + layer);

  /* Umschlag ueber alle Punkte - gpkg_contents traegt ihn. */
  let x0 = null, y0 = null, x1 = null, y1 = null;
  rows.forEach(r => {
    if (!isFinite(r.lon) || !isFinite(r.lat)) return;
    x0 = (x0 == null || r.lon < x0) ? r.lon : x0;
    x1 = (x1 == null || r.lon > x1) ? r.lon : x1;
    y0 = (y0 == null || r.lat < y0) ? r.lat : y0;
    y1 = (y1 == null || r.lat > y1) ? r.lat : y1;
  });

  const objs = [];
  const tbl = (name, sql, cells) =>
    objs.push({ type: 'table', name: name, tbl: name, sql: sql, kind: 'table', cells: cells });
  const idx = (name, on, recs) =>
    objs.push({ type: 'index', name: name, tbl: on, sql: null, kind: 'index',
                cells: recs.map(r => gpIndexCell(gpRecord(r))) });

  /* 1 - Koordinatenbezug. srs_id ist der rowid, daher -1, 0, 4326. */
  tbl('gpkg_spatial_ref_sys', GP_SQL_SRS, [
    gpTableCell(-1,   gpRecord([gpT('Undefined cartesian SRS'), gpN, gpT('NONE'), gpI(-1),
                                gpT('undefined'), gpT('undefined cartesian coordinate reference system')])),
    gpTableCell(0,    gpRecord([gpT('Undefined geographic SRS'), gpN, gpT('NONE'), gpI(0),
                                gpT('undefined'), gpT('undefined geographic coordinate reference system')])),
    gpTableCell(4326, gpRecord([gpT('WGS 84 geodetic'), gpN, gpT('EPSG'), gpI(4326), gpT(GP_WGS84),
                                gpT('longitude/latitude coordinates in decimal degrees on the WGS 84 spheroid')]))
  ]);

  /* 2 - was in der Datei steht */
  tbl('gpkg_contents', GP_SQL_CONTENTS, [
    gpTableCell(1, gpRecord([gpT(layer), gpT('features'), gpT(layer), gpT(descr), gpT(when),
      x0 == null ? gpN : gpR(x0), y0 == null ? gpN : gpR(y0),
      x1 == null ? gpN : gpR(x1), y1 == null ? gpN : gpR(y1), gpI(GP_SRS)]))
  ]);
  idx('sqlite_autoindex_gpkg_contents_1', 'gpkg_contents', [[gpT(layer), gpI(1)]]);
  idx('sqlite_autoindex_gpkg_contents_2', 'gpkg_contents', [[gpT(layer), gpI(1)]]);

  /* 3 - welche Spalte die Geometrie ist */
  tbl('gpkg_geometry_columns', GP_SQL_GEOMCOLS, [
    gpTableCell(1, gpRecord([gpT(layer), gpT('geom'), gpT('POINT'), gpI(GP_SRS), gpI(0), gpI(0)]))
  ]);
  idx('sqlite_autoindex_gpkg_geometry_columns_1', 'gpkg_geometry_columns',
      [[gpT(layer), gpT('geom'), gpI(1)]]);
  idx('sqlite_autoindex_gpkg_geometry_columns_2', 'gpkg_geometry_columns',
      [[gpT(layer), gpI(1)]]);

  /* 4 - AUTOINCREMENT verlangt diese Tabelle. Fehlt sie, bricht spaeter
         jedes Einfuegen in QGIS ab. */
  tbl('sqlite_sequence', 'CREATE TABLE sqlite_sequence(name,seq)', [
    gpTableCell(1, gpRecord([gpT(layer), gpI(rows.length)]))
  ]);

  /* 5 - die Baeume */
  const fsql = 'CREATE TABLE "' + layer + '" ("fid" INTEGER PRIMARY KEY AUTOINCREMENT, '
             + '"geom" POINT' + cols.map(c => ', "' + c.name + '" ' + c.type).join('') + ')';
  const fcells = rows.map((r, i) => {
    /* Ein Baum ohne Koordinate ist kein Grund, die Datei zu verweigern -
       NULL-Geometrie ist im Format vorgesehen. */
    const hasXY = isFinite(r.lon) && isFinite(r.lat);
    const vals = [gpN, hasXY ? gpB(gpPoint(r.lon, r.lat)) : gpN];
    cols.forEach((c, k) => {
      const v = r.vals[k];
      if (v == null || v === '') { vals.push(gpN); return; }
      if (c.type === 'INTEGER') { const n = parseInt(v, 10); vals.push(isFinite(n) ? gpI(n) : gpN); return; }
      if (c.type === 'REAL')    { const n = parseFloat(v);   vals.push(isFinite(n) ? gpR(n) : gpN); return; }
      vals.push(gpT(v));
    });
    return gpTableCell(i + 1, gpRecord(vals));
  });
  tbl(layer, fsql, fcells);

  /* ---- Seiten vergeben ---------------------------------------------------
     Erst alle Nutzobjekte, dann das Schema. Die Wurzel eines Objekts bekommt
     die erste Nummer ihres Blocks, damit das Schema sie nennen kann. */
  let next = 2;
  objs.forEach(o => {
    const leaves = gpLeaves(o.cells, o.kind, 0);
    o.root = gpTree(leaves, o.kind, 0);
    const nodes = gpNodes(o.root);
    nodes.forEach(nd => { nd.page = next++; });
    o.rootPage = o.root.page;
    o.nodes = nodes;
    o.cells.forEach(c => {
      if (!c.chunks.length) return;
      c.ovPage = next;
      c.ovPages = c.chunks.map(() => next++);
    });
  });

  /* ---- sqlite_master ----------------------------------------------------- */
  const mcells = objs.map((o, i) => gpTableCell(i + 1, gpRecord([
    gpT(o.type), gpT(o.name), gpT(o.tbl), gpI(o.rootPage), o.sql == null ? gpN : gpT(o.sql)
  ])));
  const mleaves = gpLeaves(mcells, 'table', 100);
  const mroot = gpTree(mleaves, 'table', 100);
  const mnodes = gpNodes(mroot);
  mroot.page = 1;
  mnodes.forEach(nd => { if (nd !== mroot) nd.page = next++; });
  mcells.forEach(c => {
    if (!c.chunks.length) return;
    c.ovPage = next;
    c.ovPages = c.chunks.map(() => next++);
  });

  /* ---- schreiben --------------------------------------------------------- */
  const total = next - 1;
  const buf = new Uint8Array(total * GP_PAGE);
  const dv = new DataView(buf.buffer);

  buf.set(gpUtf8('SQLite format 3'), 0); buf[15] = 0;
  dv.setUint16(16, GP_PAGE === 65536 ? 1 : GP_PAGE, false);
  buf[18] = 1; buf[19] = 1; buf[20] = 0;
  buf[21] = 64; buf[22] = 32; buf[23] = 32;
  dv.setUint32(24, 1, false);            /* Aenderungszaehler                */
  dv.setUint32(28, total, false);        /* Seiten in der Datei              */
  dv.setUint32(32, 0, false);            /* keine Freiliste                  */
  dv.setUint32(36, 0, false);
  dv.setUint32(40, 1, false);            /* Schema-Marke                     */
  dv.setUint32(44, 4, false);            /* Schemaformat 4                   */
  dv.setUint32(48, 0, false);
  dv.setUint32(52, 0, false);
  dv.setUint32(56, 1, false);            /* UTF-8                            */
  dv.setUint32(60, GP_USER_VERSION, false);
  dv.setUint32(64, 0, false);
  dv.setUint32(68, GP_APP_ID, false);    /* "GPKG"                           */
  dv.setUint32(92, 1, false);            /* gueltig fuer Aenderungszaehler 1 */
  dv.setUint32(96, GP_SQLITE_VERSION, false);

  const writeAll = (nodes, cells) => {
    nodes.forEach(nd => gpWriteNode(buf, nd.page, nd));
    cells.forEach(c => {
      if (!c.ovPages) return;
      c.ovPages.forEach((p, i) =>
        gpWriteOverflow(buf, p, c.chunks[i], c.ovPages[i + 1] || 0));
    });
  };
  objs.forEach(o => writeAll(o.nodes, o.cells));
  writeAll(mnodes, mcells);
  return buf;
}

/* -------------------------------------------------------------- Selbsttest */

function gpkgSelftest() {
  const bad = [];
  const ok = (c, m) => { if (!c) bad.push(m); };

  /* Varints gegen bekannte Werte */
  ok(String(gpVarint(0)) === '0', 'varint 0');
  ok(String(gpVarint(127)) === '127', 'varint 127');
  ok(String(gpVarint(128)) === '129,0', 'varint 128');
  ok(String(gpVarintSigned(-1)) === Array(9).fill(255).join(','), 'varint -1');

  /* Datensatz: eine Spalte mit dem Wert 1 ist Kopflaenge 2, Typ 9, kein Rumpf */
  ok(String(gpRecord([gpI(1)])) === '2,9', 'Datensatz 1');
  ok(String(gpRecord([gpN])) === '2,0', 'Datensatz NULL');
  ok(String(gpRecord([gpT('a')])) === '2,15,97', 'Datensatz "a"');

  /* Geometrie */
  const p = gpPoint(13.4, 52.5);
  ok(p.length === 29 && p[0] === 0x47 && p[1] === 0x50, 'Geometriekopf');
  const pv = new DataView(p.buffer);
  ok(pv.getInt32(4, true) === 4326, 'Geometrie srs_id');
  ok(Math.abs(pv.getFloat64(13, true) - 13.4) < 1e-12, 'Geometrie lon');

  /* Eine ganze Datei */
  const f = gpkgBuild({
    table: 'baeume',
    columns: [{ name: 'tree_id', type: 'TEXT' }, { name: 'dbh_cm', type: 'REAL' }],
    rows: [{ lon: 13.4, lat: 52.5, vals: ['A1', 42.5] },
           { lon: 13.5, lat: 52.6, vals: ['A2', null] }]
  });
  ok(f.length % GP_PAGE === 0, 'Dateilaenge ist ein Vielfaches der Seite');
  const fv = new DataView(f.buffer);
  ok(String.fromCharCode.apply(null, f.subarray(0, 15)) === 'SQLite format 3', 'Dateikopf');
  ok(fv.getUint32(68, false) === GP_APP_ID, 'application_id GPKG');
  ok(fv.getUint32(28, false) === f.length / GP_PAGE, 'Seitenzahl stimmt');
  ok(fv.getUint32(24, false) === fv.getUint32(92, false), 'Zaehler und Gueltigkeit gleich');

  /* Ein Bestand, der ueber eine Seite hinausgeht, und ein sehr langer Text,
     der in Ueberlaufseiten muss - beides hat die App im Feld wirklich. */
  const many = [];
  for (let i = 0; i < 900; i++)
    many.push({ lon: 13 + i / 1000, lat: 52 + i / 1000, vals: ['gpB' + i, i] });
  many.push({ lon: 13.9, lat: 52.9, vals: ['LANG', 1], });
  many[many.length - 1].vals[0] = 'x'.repeat(20000);
  const g = gpkgBuild({ table: 'baeume',
    columns: [{ name: 'tree_id', type: 'TEXT' }, { name: 'n', type: 'INTEGER' }], rows: many });
  ok(g.length / GP_PAGE > 10, 'grosser Bestand braucht mehrere Seiten');

  /* Ein Baum ohne Koordinate */
  const nog = gpkgBuild({ table: 'baeume', columns: [{ name: 'tree_id', type: 'TEXT' }],
    rows: [{ lon: 13.4, lat: 52.5, vals: ['A'] }, { lon: null, lat: null, vals: ['ohne'] }] });
  ok(nog.length > 0, 'Baum ohne Koordinate kippt die Datei nicht');

  /* Leer darf auch gehen - ein Bestand ohne Baeume ist keine kaputte Datei. */
  const e = gpkgBuild({ table: 'baeume', columns: [{ name: 'tree_id', type: 'TEXT' }], rows: [] });
  ok(e.length >= GP_PAGE, 'leere Ebene ergibt trotzdem eine Datei');

  return bad;
}

if (typeof module !== 'undefined' && module.exports)
  module.exports = { gpkgBuild: gpkgBuild, gpkgSelftest: gpkgSelftest, gpPoint: gpPoint };
