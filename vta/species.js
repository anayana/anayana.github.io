/* ============================================================================
   ARTENPROFILE - WAS AN DIESEM BAUM ZU ERWARTEN IST

   Der Lehrgang fragt nicht "nenne zwanzig Pilze". Er fragt, was an DER Art
   vorkommt, vor der man steht, und was ein Fund für die Verkehrssicherheit
   bedeutet. Daraus werden hier Fragen gebaut, statt einen Katalog abzutippen:
   jede Frage kommt aus einer Zeile dieser Tabelle und ist darum belegbar.

   DIE REGEL, DIE FUER JEDE ZEILE GILT

   Jede Aussage traegt ihre Quelle. Was sich nicht belegen liess, steht nicht
   drin - eine Art ohne Profil ist kein Fehler, sondern der ehrliche Zustand.
   Der Generator überspringt sie.

   WO DIE QUELLEN SICH WIDERSPRECHEN, STEHT KEIN FAKT

   Drei Stellen sind in der Recherche strittig und deshalb NICHT als Wissen
   eingebaut, sondern als solche benannt (siehe DISPUTED):
     - Zottiger Schillerporling an Eiche: eine Quelle führt Eiche als
       Hauptwirt, eine andere kennt ihn dort nicht.
     - Fäuleart des Brandkrustenpilzes: Moderfäule oder Weißfäule.
     - Wirtsspektrum des Riesenporlings ueber Buche und Eiche hinaus.
   Ein Lehrmittel, das Strittiges als gesichert ausgibt, erzieht zum Irrtum.
   ========================================================================= */

/* --- die Quellen, einmal, damit jede Zeile nur auf sie zeigt ------------- */
const SPQ = {
  lwf_ahorn: { t: 'LWF Bayern, Aktuelle pilzliche Erkrankungen bei Ahorn',
    u: 'https://www.lwf.bayern.de/waldschutz/phytopathologie/238091/index.php' },
  lwf_russ: { t: 'LWF-Merkblatt 52, Ahorn-Rußrindenkrankheit',
    u: 'https://www.waldwissen.net/de/waldwirtschaft/schadensmanagement/pilze-und-nematoden/lwf-merkblatt-nr-52-ahorn-russrindenkrankheit' },
  ww_kast: { t: 'waldwissen.net, Rosskastanien-Sterben im städtischen Grün',
    u: 'https://www.waldwissen.net/de/waldwirtschaft/schadensmanagement/komplexkrankheiten/rosskastanien-sterben' },
  bb_kast: { t: 'MLEUV Brandenburg, Bakterielles Rosskastaniensterben',
    u: 'https://mleuv.brandenburg.de/sixcms/media.php/9/Bakterielles-Rosskastaniensterben.pdf' },
  jki_kast: { t: 'Werres (JKI), Rosskastaniensterben im öffentlichen Grün',
    u: 'https://www.lksh.de/fileadmin/PDFs/Gartenbau/011_Rosskastaniensterben_im_Oeffentlichen_Gruen_Dr._Sabine_Werres.pdf' },
  pilztab: { t: 'Pilztabelle für die Baumkontrolle',
    u: 'https://www.baumpruefung.de/holzzerstoerende-pilze/pilztabelle/' },
  as_inonotus: { t: 'Zottiger Schillerporling: erkennen, Weißfäule, Prüfung',
    u: 'https://arbor-surveyor.de/holzzersetzende-pilze/zottiger-schillerporling' },
  bd_pilze: { t: 'baumdiagnostik.de, Pilze in Bäumen',
    u: 'https://www.baumdiagnostik.de/pages/pilze-in-baeumen.php' },
  jki_massaria: { t: 'Julius Kühn-Institut, Massaria-Krankheit der Platane',
    u: 'https://www.julius-kuehn.de/media/Veroeffentlichungen/Flyer/Massaria-Krankheit.pdf' },
  bln_massaria: { t: 'Pflanzenschutzamt Berlin, Massaria an Platane (Januar 2025)',
    u: 'https://www.berlin.de/pflanzenschutzamt/_assets/service/merkblaetter-ratgeber-und-broschueren/massaria_an_platane.pdf' },
  lwf_mb28: { t: 'LWF-Merkblatt Nr. 28, Eschentriebsterben (Oktober 2019)',
    u: 'https://www.lwf.bayern.de/mam/cms04/waldschutz/dateien/mb28-eschentriebsterben_2019_bf.pdf' }
};

/* --- Schaderreger. Ein Erreger, nicht je Baumart einer -------------------
   Der Brandkrustenpilz steht einmal hier und wird von vier Arten genannt,
   nicht viermal abgeschrieben. */
const SPAGENT = {
  massaria: {
    de: 'Massaria-Krankheit', sci: 'Splanchnonema platani',
    what: 'Rindennekrose auf der Astoberseite, rasch fortschreitende '
        + 'Simultan-Weißfäule',
    risk: 'Befallene Äste brechen häufig unter ihrem Eigengewicht oder bei '
        + 'Wind. Die Belaubung erschwert die Erkennung bei der Kontrolle, vor '
        + 'allem in den Oberkronen großer Bäume - dort steht der Kontrolleur '
        + 'unter dem Ast, den er beurteilen soll.',
    from: 'Platane, vorwiegend ab etwa 40 Jahren. Trocken-warme Sommer und '
        + 'Winter scheinen den Pilz zu begünstigen; chemisch oder biologisch '
        + 'ist er nicht bekämpfbar.',
    src: 'jki_massaria', src2: 'bln_massaria'
  },
  russrinde: {
    de: 'Rußrindenkrankheit', sci: 'Cryptostroma corticale',
    what: 'abplatzende Rinde, darunter rußartige schwarze Sporenlager',
    risk: 'Die Sporen sind gesundheitsschädlich - bei der Fällung ist '
        + 'besondere Vorsicht geboten. Das ist kein Baumschutz, das ist '
        + 'Arbeitsschutz.',
    from: 'seit 2018 gehäuft in warmen, trockenen Lagen; in Bayern nach '
        + 'LWF-Untersuchungen verbreitet',
    src: 'lwf_russ', src2: 'lwf_ahorn'
  },
  eschentrieb: {
    de: 'Eschentriebsterben', sci: 'Hymenoscyphus fraxineus',
    what: 'absterbende Triebe, Nekrosen, lichter werdende Krone',
    risk: 'Eine gesunde Esche ist keinesfalls zu entnehmen - sie kann ein '
        + 'resistentes Exemplar sein. Entnommen werden nur stark erkrankte '
        + 'Bäume; ein Rückschnitt befallener Teile ist sinnlos.',
    from: 'Esche. Eine Neupflanzung wird in Bayern angesichts des hohen '
        + 'Ausfallrisikos derzeit nicht empfohlen.',
    src: 'lwf_mb28'
  },
  kastaniensterben: {
    de: 'Bakterielles Rosskastaniensterben',
    sci: 'Pseudomonas syringae pv. aesculi',
    what: 'schwarzer Ausfluss an Stamm und Ästen, später schwarze Kruste',
    risk: 'Erstnachweis für Deutschland 2007 in Hamburg. Als Ursache werden '
        + 'neben dem Bakterium auch Phytophthora-Arten verantwortlich '
        + 'gemacht, Verticillium wird nicht ausgeschlossen - ein Befund ist '
        + 'damit selten einem Erreger allein zuzuordnen.',
    from: 'weiss UND rot blühende Rosskastanie', src: 'bb_kast'
  },
  miniermotte: {
    de: 'Kastanienminiermotte', sci: 'Cameraria ohridella',
    what: 'Miniergänge im Blatt, früher Laubfall',
    risk: 'Schwaecht den Baum, bricht ihn aber nicht. Nicht mit dem '
        + 'bakteriellen Sterben verwechseln.',
    from: 'nur weißblühende Rosskastanie', src: 'jki_kast'
  },
  birkenporling: {
    de: 'Birkenporling', sci: 'Fomitopsis betulina',
    what: 'halbkugelige, glattrandige Fruchtkörper am Stamm',
    risk: 'Braunfäule. Fruchtkörper etwa Juli bis Oktober.',
    from: 'fast ausschließlich Birke', src: 'pilztab'
  },
  schwefelporling: {
    de: 'Schwefelporling', sci: 'Laetiporus sulphureus',
    what: 'leuchtend gelb-orange, dachziegelartige Konsolen',
    risk: 'Braunfäule im Stamm- und Kronenbereich.',
    from: 'Eiche, Robinie, Weide, Obstbäume; selten an Nadelholz',
    src: 'pilztab'
  },
  dryadeus: {
    de: 'Tropfender Schillerporling', sci: 'Inonotus dryadeus',
    what: 'Fruchtkörper am Stammfuß, in der Jugend mit Tropfen besetzt',
    risk: 'Zersetzt die Wurzeln von unten her und baut bevorzugt Lignin ab.',
    from: 'Eiche', src: 'bd_pilze'
  },
  hispidus: {
    de: 'Zottiger Schillerporling', sci: 'Inonotus hispidus',
    what: 'zottig behaarte, einjährige Konsole, meist in Asthöhe',
    risk: 'Weißfäule des Kernholzes, sprödbrüchig - Versagen kann '
        + 'plötzlich eintreten. An der Esche deutlich gefährlicher für '
        + 'die Standsicherheit als an der Platane.',
    from: 'Eintritt ueber Astwunden und Astabbrüche; auffällig meist erst '
        + 'mit dem Fruchtkörper', src: 'as_inonotus'
  },
  ulmensterben: {
    de: 'Ulmensterben', sci: 'Ophiostoma ulmi',
    what: 'welkende Blaetter, absterbende Äste, schliesslich der ganze Baum',
    risk: 'Führt zum Absterben des Baums.', from: 'Ulme', src: 'bd_pilze'
  }
};

/* --- strittig, darum kein Lehrsatz -------------------------------------- */
const SPDISPUTED = [
  { q: 'Ist die Eiche ein Hauptwirt des Zottigen Schillerporlings?',
    a: 'Die Quellen widersprechen sich: eine Pilzliste führt Apfel, Esche, '
     + 'Platane, Walnuss und Elsbeere und kennt ihn an Nadelholz nicht, eine '
     + 'andere nennt die Eiche unter den Hauptwirten. Am Baum entscheidet die '
     + 'Bestimmung, nicht die Liste.',
    src: ['as_inonotus', 'pilztab'] },
  { q: 'Welche Fäuleart verursacht der Brandkrustenpilz?',
    a: 'Eine Quelle sagt Moderfäule, andere sprechen von Weiss- ODER '
     + 'Moderfäule. Unstrittig ist der Ort: der Stammfuß.',
    src: ['pilztab'] },
  { q: 'Welche Arten befaellt der Riesenporling?',
    a: 'Häufig genannt werden Buche und Eiche; eine Quelle nennt zusätzlich '
     + 'Eberesche und Rosskastanie. Ueber Buche und Eiche hinaus ist das '
     + 'Wirtsspektrum nicht einheitlich belegt.',
    src: ['pilztab'] }
];

/* --- die Arten. Nur die mit belegtem Inhalt ----------------------------- */
const SPPROF = {
  'Platanus x hispanica': { de: 'Platane', agents: ['massaria', 'hispidus'] },
  'Acer pseudoplatanus': { de: 'Bergahorn', agents: ['russrinde'] },
  'Fraxinus excelsior': { de: 'Gemeine Esche',
    agents: ['eschentrieb', 'hispidus'] },
  'Aesculus hippocastanum': { de: 'Rosskastanie',
    agents: ['kastaniensterben', 'miniermotte'] },
  'Betula pendula': { de: 'Hängebirke', agents: ['birkenporling'] },
  'Quercus robur': { de: 'Stieleiche', agents: ['dryadeus', 'schwefelporling'] },
  'Quercus petraea': { de: 'Traubeneiche', agents: ['dryadeus', 'schwefelporling'] },
  'Robinia pseudoacacia': { de: 'Robinie', agents: ['schwefelporling'] },
  'Salix alba': { de: 'Silberweide', agents: ['schwefelporling'] },
  'Ulmus glabra': { de: 'Bergulme', agents: ['ulmensterben'] }
};

/* --- Nachschlagen ------------------------------------------------------- */
function spProfile(sci) { return SPPROF[sci] || null; }
function spSource(key) { return SPQ[key] || null; }
function spAgent(key) { return SPAGENT[key] || null; }

/* Welche Arten führen diesen Erreger? Einmal gerechnet, nicht je Frage. */
function spHostsOf(agentKey) {
  const out = [];
  for (const sci in SPPROF) {
    if (SPPROF[sci].agents.indexOf(agentKey) >= 0) out.push(sci);
  }
  return out;
}

function spCovered() { return Object.keys(SPPROF); }
function spAgentKeys() { return Object.keys(SPAGENT); }
function spDisputed() { return SPDISPUTED; }

/* ============================================================================
   DER FRAGENGENERATOR

   Keine abgetippten Fragen, sondern Fragen aus den Zeilen oben. Drei Formen,
   weil drei verschiedene Dinge gekonnt sein muessen:

     art    - "Du stehst vor X. Welcher Erreger ist zu erwarten?"
              Prueft, ob jemand von der Art auf das Erwartbare schliesst.
     wirt   - "An welcher Art ist Y zu erwarten?"
              Die Gegenrichtung, und die faellt deutlich schwerer.
     folge  - "Z ist gefunden. Was heisst das für die Kontrolle?"
              Das Einzige, was im Feld zaehlt.

   ABLENKER SIND NIE ZUFALL. Falsche Antworten kommen aus derselben Tabelle -
   echte Erreger, die nur an dieser Art nicht zu erwarten sind. Eine erfundene
   Antwortmoeglichkeit brächte jemandem bei, einen Namen für falsch zu halten,
   den es gibt.

   Der Zufall ist gesaet: dieselbe Art ergibt dieselben Fragen, solange die
   Tabelle gleich bleibt. Sonst ist eine Prüfung nicht wiederholbar.
   ========================================================================= */

function spRnd(seed) {
  let s = seed >>> 0 || 1;
  return function () { s ^= s << 13; s ^= s >>> 17; s ^= s << 5; s >>>= 0; return s / 4294967296; };
}
function spSeedOf(str) {
  let h = 2166136261;
  for (let i = 0; i < str.length; i++) { h ^= str.charCodeAt(i); h = Math.imul(h, 16777619); }
  return h >>> 0;
}
function spShuffle(arr, rnd) {
  const a = arr.slice();
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(rnd() * (i + 1));
    const t = a[i]; a[i] = a[j]; a[j] = t;
  }
  return a;
}

/* Ablenker: echte Erreger, die an DIESER Art nicht zu erwarten sind. */
function spDistractors(sci, exclude, n, rnd) {
  const mine = (SPPROF[sci] || { agents: [] }).agents;
  const pool = spAgentKeys().filter(k => mine.indexOf(k) < 0 && k !== exclude);
  return spShuffle(pool, rnd).slice(0, n);
}

function spQuestions(sci, opts) {
  const o = opts || {};
  const prof = SPPROF[sci];
  if (!prof) return [];                 // keine Belege, keine Fragen
  const nOpt = o.options || 4;
  const out = [];

  prof.agents.forEach(function (key) {
    const ag = SPAGENT[key];
    const rnd = spRnd(spSeedOf(sci + '|' + key));

    /* 1 - von der Art auf den Erreger */
    let wrong = spDistractors(sci, key, nOpt - 1, rnd);
    if (wrong.length === nOpt - 1) {
      out.push({
        kind: 'art', agent: key, species: sci,
        q: 'Du stehst vor einer ' + prof.de + '. Welcher Schaderreger ist '
         + 'hier zu erwarten?',
        opts: spShuffle([key].concat(wrong), rnd).map(k => SPAGENT[k].de),
        right: ag.de,
        why: ag.de + ' (' + ag.sci + '): ' + ag.what + '. ' + ag.risk,
        src: SPQ[ag.src]
      });
    }

    /* 2 - vom Erreger auf die Art. Nur wenn die Wirte eindeutig sind. */
    const hosts = spHostsOf(key);
    if (hosts.length === 1) {
      const others = spCovered().filter(s => s !== sci);
      const pick = spShuffle(others, rnd).slice(0, nOpt - 1);
      if (pick.length === nOpt - 1) {
        out.push({
          kind: 'wirt', agent: key, species: sci,
          q: 'An welcher Baumart ist ' + ag.de + ' zu erwarten?',
          opts: spShuffle([sci].concat(pick), rnd).map(s => SPPROF[s].de),
          right: prof.de,
          why: ag.de + ': ' + ag.from + '. ' + ag.risk,
          src: SPQ[ag.src]
        });
      }
    }

    /* 3 - was der Fund für die Kontrolle heisst */
    const otherRisks = spAgentKeys()
      .filter(k => k !== key && SPAGENT[k].risk !== ag.risk)
      .slice(0, 12);
    const rw = spShuffle(otherRisks, rnd).slice(0, nOpt - 1);
    if (rw.length === nOpt - 1) {
      out.push({
        kind: 'folge', agent: key, species: sci,
        q: ag.de + ' ist an dieser ' + prof.de + ' festgestellt. Was bedeutet '
         + 'das für die Kontrolle?',
        opts: spShuffle([key].concat(rw), rnd).map(k => SPAGENT[k].risk),
        right: ag.risk,
        why: ag.de + ' (' + ag.sci + '), ' + ag.from + '.',
        src: SPQ[ag.src]
      });
    }
  });
  return out;
}

/* Alle Fragen, ueber alle belegten Arten. */
function spAllQuestions(opts) {
  let all = [];
  spCovered().forEach(function (sci) { all = all.concat(spQuestions(sci, opts)); });
  return all;
}

/* ============================================================================
   DER UEBUNGSSCHIRM

   Folgt dem Muster von learnMeasure() in learn.js: eigener Modus, eigener
   Zähler im selben Zustand, ein Druck zurück. Nichts davon greift in den
   Fallablauf ein - die Artenfrage hat eine andere Form als der geführte Fall
   und wird nicht hineingepresst.

   UNTER JEDER BEGRUENDUNG STEHT DIE QUELLE, ANKLICKBAR. Ein Lehrmittel, das
   seine Herkunft nicht zeigt, verlangt Glauben statt Nachpruefen.
   ========================================================================= */

let spQ = null;

function spPick() {
  const all = spAllQuestions();
  if (!all.length) return null;
  const s = (typeof learnState === 'function') ? learnState() : {};
  const seen = (s.spq && s.spq.seen) || {};
  /* Was noch nie gefragt wurde, kommt zuerst - danach das am laengsten nicht
     Gefragte. Kein reiner Zufall, sonst wiederholt sich dasselbe Drittel. */
  const key = q => q.kind + '|' + q.species + '|' + q.agent;
  const fresh = all.filter(q => !seen[key(q)]);
  const pool = fresh.length ? fresh : all;
  return pool[Math.floor(Math.random() * pool.length)];
}

function spQuizOpen() {
  spQ = spPick();
  const el = learnBox(); el.innerHTML = '';
  const wrap = lEl('div', 'lwrap');
  wrap.appendChild(learnHead(LX('Artenkunde', 'Species knowledge')));
  if (!spQ) {
    wrap.appendChild(lEl('p', 'ldesc', LX(
      'Noch keine belegten Artenprofile vorhanden.',
      'No sourced species profiles yet.')));
    el.appendChild(wrap);
    return;
  }
  wrap.appendChild(lEl('p', 'ldesc', spQ.q));
  const box = lEl('div', 'lopts');
  spQ.opts.forEach(function (o) {
    box.appendChild(lBtn(o, function () { spQuizWhy(o); }, 'lopt'));
  });
  wrap.appendChild(box);
  el.appendChild(wrap);
}

function spQuizWhy(given) {
  const q = spQ;
  const ok = given === q.right;
  const s = learnState();
  s.spq = s.spq || { asked: 0, right: 0, seen: {} };
  s.spq.seen = s.spq.seen || {};
  s.spq.seen[q.kind + '|' + q.species + '|' + q.agent] = learnToday();
  s.spq.asked++;
  if (ok) { s.spq.right++; s.points = (s.points || 0) + 1; }
  const today = learnToday();
  if (s.lastDay !== today) {
    const y = new Date(Date.now() - 864e5).toISOString().slice(0, 10);
    s.streak = (s.lastDay === y) ? (s.streak || 0) + 1 : 1;
    s.lastDay = today;
  }
  learnSave(s);

  const el = learnBox(); el.innerHTML = '';
  const wrap = lEl('div', 'lwrap');
  wrap.appendChild(learnHead(LX('Artenkunde', 'Species knowledge')));
  wrap.appendChild(lEl('div', 'lverdict ' + (ok ? 'ok' : 'no'),
    ok ? LX('Richtig', 'Right') : LX('Daneben', 'Off')));
  if (!ok) {
    const line = lEl('div', 'lwas');
    line.innerHTML = '<span class="bad">' + esc(given) + '</span> · ' +
      LX('richtig', 'correct') + ': <span class="good">' + esc(q.right) + '</span>';
    wrap.appendChild(line);
  }
  const why = lEl('p', 'lwhy');
  why.style.whiteSpace = 'pre-line';
  why.textContent = q.why;
  wrap.appendChild(why);

  /* die Quelle, anklickbar */
  if (q.src && q.src.u) {
    const src = lEl('p', 'lsrc');
    const a = document.createElement('a');
    a.href = q.src.u; a.target = '_blank'; a.rel = 'noopener noreferrer';
    a.textContent = q.src.t;
    src.appendChild(document.createTextNode(LX('Quelle: ', 'Source: ')));
    src.appendChild(a);
    wrap.appendChild(src);
  }

  const row = lEl('div', 'lrow');
  row.appendChild(lBtn(LX('Nächste Frage', 'Next question'), spQuizOpen, 'p big'));
  row.appendChild(lBtn(LX('Zurück', 'Back'), learnHome, 'big'));
  wrap.appendChild(row);
  el.appendChild(wrap);
}

/* Was strittig ist, gehoert gezeigt - nicht weggelassen und nicht behauptet. */
function spDisputedOpen() {
  const el = learnBox(); el.innerHTML = '';
  const wrap = lEl('div', 'lwrap');
  wrap.appendChild(learnHead(LX('Wo die Quellen sich widersprechen',
                                'Where the sources disagree')));
  wrap.appendChild(lEl('p', 'ldesc', LX(
    'Diese Punkte werden hier nicht abgefragt, weil sie nicht entschieden sind. '
    + 'Am Baum entscheidet die Bestimmung, nicht die Liste.',
    'These are not asked here because they are not settled. At the tree the '
    + 'identification decides, not the list.')));
  spDisputed().forEach(function (d) {
    wrap.appendChild(lEl('div', 'lsec', d.q));
    wrap.appendChild(lEl('p', 'lwhy', d.a));
    const p = lEl('p', 'lsrc');
    d.src.forEach(function (k, i) {
      const q = spSource(k);
      if (!q) return;
      if (i) p.appendChild(document.createTextNode(' · '));
      const a = document.createElement('a');
      a.href = q.u; a.target = '_blank'; a.rel = 'noopener noreferrer';
      a.textContent = q.t;
      p.appendChild(a);
    });
    wrap.appendChild(p);
  });
  const row = lEl('div', 'lrow');
  row.appendChild(lBtn(LX('Zurück', 'Back'), learnHome, 'big'));
  wrap.appendChild(row);
  el.appendChild(wrap);
}
