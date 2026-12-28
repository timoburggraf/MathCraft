/* =================================================================== Tablet
   Eigene Ansichten der Tablet-Fassung (Querformat, Stift). Wird von
   build/build.py vor dem ersten render() in app.html eingesetzt und ersetzt
   dort Ansichten des Handys; Aufgaben, Auswahl, Lernstand und Abgleich sind
   gemeinsam. Gestaltung: entwurf/tablet (von den Eltern am 28.12.2026
   freigegeben). Das Kind liest noch langsam: kurze Sätze, überall „Vorlesen". */
const T_IC = {
  heute:"M4 11 12 4l8 7v9h-5v-6H9v6H4z", map:"M4 6l5-2 6 2 5-2v14l-5 2-6-2-5 2zM9 4v14M15 6v14",
  ueben:"M4 20l4-1L20 7l-3-3L5 16zM14 7l3 3",
  badges:"M12 3l2.6 5.6 6 .7-4.5 4.1 1.2 6L12 16.5 6.7 19.4l1.2-6L3.4 9.3l6-.7z",
  settings:"M5 7h14M5 12h14M5 17h14"};
const T_NAV = [["home","heute","Heute"], ["map","map","Karte"], ["ueben","ueben","Üben"],
               ["badges","badges","Sammlung"], ["settings","settings","Mehr"]];
const tRahmen = (aktiv, klasse, inhalt) => `<nav class="tnav">${T_NAV.map(([ziel, ic, name]) =>
    `<button class="${ziel === aktiv ? "an" : ""}" onclick="go('${ziel}')"><svg viewBox="0 0 24 24"><path d="${T_IC[ic]}"/></svg><span>${name}</span></button>`).join("")}</nav>
  <main class="${klasse}">${inhalt}</main>`;
const tMotiv = n => img("mot" + (1 + (((n || 0) + today()) % 5)));
const tAttr = s => JSON.stringify(String(s)).replace(/&/g, "&amp;").replace(/"/g, "&quot;");
const tVorlesen = text => CAN_SPEAK && text ? `<button class="ton" data-audio onclick="speak(${tAttr(text)})">🔊 Vorlesen</button>` : "";

/* --------------------------------------------------------------- Würfelfuchs
   Auf dem Tablet hat er einen festen Platz auf der Seite, statt darüber zu
   laufen. Ein Tipp auf ihn liest seinen Satz vor. */
let tFuchsSatz = "";
const tFuchsPose = () => avatarImg(GEF.reaktion && Date.now() < GEF.reaktionBis ? GEF.reaktion : GEF.pose || "steht");
function tFuchsText(){
  const p = S.profile, weg = p.lastDay ? today() - p.lastDay : 0, m = mission();
  if(m.fertig) return "Mission geschafft! Ich bin stolz auf dich.";
  if(!p.lastDay) return "Schön, dass du da bist! Wir fangen ganz in Ruhe an.";
  if(weg > 2) return "Schön, dass du wieder da bist! Wir fangen ganz in Ruhe an.";
  if(m.bits) return "Das läuft! Ein Schritt nach dem anderen.";
  const wackelt = SKILLS.filter(s => stRead(s.id).h.slice(-1)[0] === 0);
  if(wackelt.length) return "Letztes Mal war etwas knifflig. Heute knacken wir es!";
  return p.streak > 1 ? `${p.streak} Tage am Stück! Auf dich ist Verlass.` : "Ich hab schon auf dich gewartet!";
}
const tFuchsKarte = (text, pose) => { tFuchsSatz = text;
  return `<button class="tfuchs tkarte" id="tfuchs" ${pose ? `data-pose="${pose}"` : ""} data-audio onclick="tFuchsTippen()">
    ${begleiterAktiv() ? `<img src="${pose ? avatarImg(pose) : tFuchsPose()}" alt="">` : ""}<p>${esc(text)}</p></button>`; };
/* Aus renderGef(): nur das Bild austauschen, nie die ganze Seite. */
function tFuchs(){
  const i = document.querySelector("#tfuchs:not([data-pose]) img"); if(!i) return;
  const b = tFuchsPose(); if(i.getAttribute("src") !== b) i.src = b;
}
function tFuchsTippen(){
  GEF.reaktion = "freut"; GEF.reaktionBis = Date.now() + 2500;
  gefWach(); tFuchs(); speak(tFuchsSatz);
}

/* --------------------------------------------------------------- Heute */
const T_GRUSS = ["Bereit zum Abflug?", "Los geht’s!", "Was knacken wir heute?", "Dein Kopf ist startklar!",
                 "Zeit für ein Abenteuer!", "Heute wird geknobelt!", "Auf zur nächsten Mission!"];
const T_KRAFT = {strukturen:"Muster", schlussketten:"Logik", algorithmik:"Roboter", darstellung:"Bilder", raum:"Formen",
                 umkehren:"Rückwärts", merken:"Merken", systematik:"Probieren", rechnen:"Rechnen"};

VIEWS.home = function(){
  const p = S.profile, m = mission(), k = konto(), s = saison(), anteil = k.voll ? 100 : k.imBlock/KONTO.block*100;
  const kraefte = DENKCHECK ? dcSuperkraefte(dcLetzterFertiger()) : [], check = !!dcKarte();
  const ab = Math.max(0, s.zahl - 5), stuecke = Array.from({length:6}, (_, i) => ab + i).filter(i => i < SAISON_STUECKE);
  const gruss = m.fertig ? "Mission geschafft!" : T_GRUSS[today() % T_GRUSS.length];
  return tRahmen("home", "theute", `
   <div class="tmission"><img src="${tMotiv()}" alt=""><div class="schleier"></div><div class="in">
     <div class="ober"><span>Mission heute · etwa 15 Minuten</span>
       <span>${updBereit() ? `<button class="tneu" onclick="go('settings')">✨ Neue Fassung holen</button>` : ""}
         🔥 ${p.streak} ${p.streak === 1 ? "Tag" : "Tage"} · Level ${levelOf(p.xp)} ${esc(levelTitle(p.xp))}</span></div>
     <h1>${p.name ? "Hallo " + esc(p.name) + "! " : ""}${gruss}</h1>
     <ol>${m.schritte.map((x, i) => `<li class="${x.fertig ? "fertig" : x === m.naechster ? "jetzt" : ""}"><i>${x.fertig ? "✓" : i+1}</i>
       <b>${x.titel}</b><span>${esc(x.fertig ? x.fertigText : x.text)}</span></li>`).join("")}</ol>
     ${m.naechster ? `<button class="los" onclick="${m.naechster.los}">${m.naechster.knopf}</button>`
       : `<button class="los" onclick="startNext()">▶ Noch ein Paket: ${esc(kurzTitel(nextUnit()))}</button>`}</div></div>
   <div class="tkonto tkarte"><div class="ober">Dein Zeitkonto</div>
     <div class="tuhr"><svg viewBox="0 0 120 120"><circle cx="60" cy="60" r="50"/>${anteil ? `<circle class="v" cx="60" cy="60" r="50" pathLength="100" stroke-dasharray="${anteil} 100"/>` : ""}</svg>
       <div><b>${k.min}</b><span>${k.min === 1 ? "Minute" : "Minuten"} gelernt</span></div></div>
     <p>${k.voll ? `<b>${k.verdient} Minuten Freizeit</b> hast du dir heute verdient. Super!`
       : `<b>Noch ${minuten(k.fehlt)}</b>, dann hast du ${k.verdient + KONTO.bonus} Minuten Freizeit verdient.`}</p>
     <small>${k.voll ? "Morgen geht es von vorn los" : k.verdient ? `Schon verdient: ${k.verdient} Minuten extra`
       : `Heute noch möglich: ${k.offen} Minuten extra`}</small></div>
   ${tFuchsKarte(tFuchsText())}
   <button class="tstand tkarte" onclick="${check ? "dcOeffnen()" : "go('stats')"}">
     <div class="ober">${check ? "Denk-Check" : "Deine Superkräfte"}</div>
     ${check ? `<div class="tkraft"><span class="ruf">🧭<b>Finde deine Superkräfte!</b></span></div>`
       : kraefte.length ? `<div class="tkraft">${kraefte.map(x => `<span>${(DC_KRAFT[x.dim] || ["⭐"])[0]}<b>${T_KRAFT[x.dim] || ""}</b></span>`).join("")}</div>`
       : `<div class="tkraft"><span>🧠<b>Du wirst immer besser</b></span></div>`}
     <div class="tleg"><span><b>${masteredCount(S)}</b> gemeistert</span><span class="w"><b>${totalStars(S)}</b> Sterne</span></div></button>
   <button class="tsaison tkarte" onclick="go('badges')"><div class="ober">${s.titel} · ${esc(s.name)}</div>
     <div class="tstuecke">${stuecke.map(i => i < s.zahl ? `<i>${s.stuecke[i].e}</i>` : `<i class="zu">?</i>`).join("")}</div>
     <div class="tleg"><span><b>${s.zahl}</b> von ${SAISON_STUECKE} Fundstücken</span></div></button>`);
};

/* --------------------------------------------------------------- Karte */
const T_NAME = {muster:"Muster", logik:"Logik", algorithmik:"Roboter", kombinatorik:"Strategie", raum:"Raum & Form"};
let tWelt = null, tFach = null;
/* Die Kacheln links. In der klassischen Ansicht (modus v1) sind es die Stoffwelten. */
function tWelten(){
  const v2 = S.settings.modus === "v2";
  if(!v2) return AREAS.map(a => ({id:a.id, art:"welt", name:a.title, sub:a.sub, bild:img(a.id), units:unitsOfArea(a.id)})).filter(w => w.units.length);
  const w = Object.entries(DISZIPLINEN).map(([k, d]) => ({id:k, art:"disziplin", name:T_NAME[k] || d.titel, sub:d.beschreibung,
    bild:img(DISZIPLIN_BILD[k] || k), units:unitsOfDisziplin(k)}));
  const faecher = AREAS.map(a => ({id:a.id, art:"welt", name:a.title, emoji:a.emoji, bild:img(a.id),
    units:unitsOfArea(a.id).filter(u => PRE_LESSON_SET.has(u.skill))})).filter(f => f.units.length);
  if(faecher.length) w.push({id:"rechnen", art:"", name:"Rechnen", sub:"Schulstoff", bild:img("plus"), faecher, units:faecher.flatMap(f => f.units)});
  return w.filter(x => x.units.length);
}
const tSterne = u => (S.units[u.id] || {}).stars || 0;
function tOffen(us){ const nu = nextUnit(); return us.find(u => u.id === nu.id) || us.find(u => !tSterne(u)) || us.find(u => tSterne(u) < 3); }
VIEWS.map = function(){
  const welten = tWelten(), nu = nextUnit();
  const w = welten.find(x => x.id === tWelt) || welten.find(x => x.units.some(u => u.id === nu.id)) || welten[0];
  const f = w.faecher ? w.faecher.find(x => x.id === tFach) || w.faecher.find(x => x.units.some(u => u.id === nu.id)) || w.faecher[0] : w;
  const us = f.units, offen = tOffen(us), nurHier = S.settings.fokusAn && istFokus(f.art, f.id);
  const spalten = us.length <= 9 ? 3 : us.length <= 16 ? 4 : 6;
  return tRahmen("map", "tlk", `<div class="tkap">${welten.map(x => { const n = x.units.filter(tSterne).length;
      return `<button class="${x === w ? "an" : ""}" onclick="tWelt='${x.id}';render()"><img src="${x.bild}" alt="">
        <div><b>${esc(x.name)}</b><div class="mini"><i style="width:${n/x.units.length*100}%"></i></div>
        <span>${n} von ${x.units.length}</span></div></button>`; }).join("")}</div>
    <div class="tweg${w.faecher ? " mitfach" : ""}"><header><img src="${f.bild}" alt=""><div class="schleier"></div>
      <div><div class="ober">${esc(w.sub || "")}</div><h2>${esc(f.name)}</h2></div>
      <div class="tkn"><button class="btn${nurHier ? " an" : ""}" onclick="${nurHier ? "fokusSchalten(false)" : `setzeFokus('${f.art}','${f.id}')`}">${nurHier ? "🔀 Alle Welten" : "🎯 Nur hier"}</button>
        ${offen ? `<button class="los klein" onclick="startUnit('${offen.id}')">▶ Weiter mit ${us.indexOf(offen) + 1}</button>` : ""}</div></header>
      ${w.faecher ? `<div class="tfach">${w.faecher.map(x => `<button class="${x === f ? "an" : ""}" onclick="tFach='${x.id}';render()">${x.emoji} ${esc(x.name)}</button>`).join("")}</div>` : ""}
      <div class="tpk" style="grid-template-columns:repeat(${spalten},minmax(0,1fr));grid-template-rows:repeat(${Math.max(3, Math.ceil(us.length/spalten))},minmax(0,1fr))">${us.map((u, i) => {
        const n = tSterne(u), hier = u === offen;
        return `<button class="${hier ? "jetzt" : n ? "ok" : ""}" onclick="startUnit('${u.id}')"><b>${i + 1}</b><span>${esc(kurzTitel(u))}</span>
          <em>${hier ? "hier weiter" : n ? "★".repeat(n) + "<u>" + "★".repeat(3-n) + "</u>" : ""}</em></button>`; }).join("")}</div></div>`);
};

/* ---------------------------------------------------------------- Üben */
/* Ein Paket aus einer Auswahl: Offenes auf passender Höhe zuerst, wie die
   normale Auswahl — nur eben in dem Bereich, auf den das Kind Lust hat. */
function tStartAus(us){
  const offen = fokusOffen(us);
  const u = waehleAus(false, offen.length ? offen : us).unit;
  startUnit(u.id);
}
const T_LUST = [
  ["algorithmik", "Roboter steuern", "Befehle geben und prüfen", null],
  ["raum", "Spiegeln und Drehen", "Formen im Kopf bewegen", ["geo_spiegel", "geo_drehen", "geo_symm"]],
  ["logik", "Rätsel knacken", "Wer steht wo?", null],
  ["kombinatorik", "Legen und Tüfteln", "Finde alle Möglichkeiten", null],
  ["muster", "Muster finden", "Wie geht es weiter?", null],
];
const tLustUnits = (k, skills) => { const alle = unitsOfDisziplin(k), t = skills ? alle.filter(u => skills.includes(u.skill)) : alle;
  return t.length ? t : alle; };
VIEWS.ueben = function(){
  const kachel = (bild, titel, text, los, aus) => `<button class="tkachel" onclick="${los}" ${aus ? "disabled" : ""}>
    <img src="${bild}" alt=""><div class="schleier"></div><b>${titel}</b><span>${text}</span></button>`;
  const schwer = hasHarder(), warm = warmPool().length;
  return tRahmen("ueben", "tueben", `<h1>Worauf hast du Lust?</h1>
    ${T_LUST.map(([k, titel, text], i) => kachel(img(DISZIPLIN_BILD[k]), titel, text, `tLust(${i})`)).join("")}
    ${kachel(img("plus"), "Rechnen", "Plus, Mal und mehr", "tWelt='rechnen';go('map')")}
    ${kachel(tMotiv(2), "Etwas Schweres", "Traust du dich?", "startNext(true)", !schwer)}
    ${kachel(tMotiv(3), "Bekanntes üben", "Bunt gemischt", "startWarm()", !warm)}`);
};
const tLust = i => tStartAus(tLustUnits(T_LUST[i][0], T_LUST[i][3]));

/* ----------------------------------------------------------- Sammlung */
VIEWS.badges = function(){
  const s = saison(), alt = saisonMonate().filter(m => m !== s.monat);
  return tRahmen("badges", "tsamm", `<div class="gross tkarte"><div class="ober">Saison ${s.titel} ${s.monat.slice(0, 4)}</div>
      <h2>${esc(s.name)}</h2><div class="tleg"><span><b>${s.zahl}</b> von ${SAISON_STUECKE}. Jede ganze Mission bringt ein Fundstück.</span></div>
      <div class="fund">${s.stuecke.map((x, i) => i < s.zahl ? `<span><i>${x.e}</i>${esc(x.n)}</span>` : `<span class="zu"><i>?</i>&nbsp;</span>`).join("")}</div></div>
    <div class="tabz tkarte"><div class="kopfz ober">Abzeichen · ${S.profile.badges.length} von ${BADGES.length}</div>${BADGES.map(b => {
      const da = S.profile.badges.includes(b.id);
      return `<div class="${da ? "" : "zu"}"><i>${da ? b.e : "🔒"}</i><b>${esc(b.t)}</b>${esc(b.d)}</div>`; }).join("")}</div>
    <div class="talbum tkarte"><span class="ober">Album</span>${alt.length ? alt.slice(0, 4).map(m => { const x = saison(m);
      return `<span><b>${x.titel}</b> ${x.stuecke[Math.max(0, x.zahl-1)].e} ${x.zahl}/${SAISON_STUECKE}</span>`; }).join("")
      : `<span>Hier landen deine alten Saisons.</span>`}</div>`);
};

/* ------------------------------------------------ Mehr, Stand, Denk-Check */
{
  const handy = {settings:VIEWS.settings, stats:VIEWS.stats, denkcheck:VIEWS.denkcheck};
  VIEWS.settings = () => tRahmen("settings", "tscroll", `<div class="tzwei"><div class="card" style="margin-bottom:12px">
      <h3>Zahlen schreiben</h3>
      <div class="row" style="margin-top:10px">${[["stift","✏️ Mit dem Stift"], ["tasten","🔢 Mit Tasten"]].map(([k, t]) =>
        `<button class="btn grow${tEingabe === k ? " primary" : ""}" onclick="tEingabeWaehlen('${k}')">${t}</button>`).join("")}</div>
      <div class="muted" style="font-size:14.5px;margin-top:9px">${STIFT.stand === "bereit" ? "✅ Die Schrifterkennung ist bereit, auch ohne Internet."
        : STIFT.stand === "laedt" ? "Die Schrifterkennung wird geladen (einmalig, rund 40 MB)."
        : "Die Schrifterkennung ist noch nicht geladen. Dafür braucht das Tablet einmal WLAN."}</div>
      <button class="btn wide" style="margin-top:12px" onclick="go('stats')">📊 Dein Stand</button></div>` + handy.settings() + "</div>");
  VIEWS.stats = () => tRahmen("settings", "tscroll", handy.stats());
  VIEWS.denkcheck = () => tRahmen("ueben", "tscroll tmitte", handy.denkcheck());
}

/* =============================================================== Aufgaben */
const T_SCHREIB = new Set(["zahl", "bildzahl", "mehrschritt"]);
const tIstCheck = () => !!SESS && SESS.kind === "denkcheck";
const tBildVon = t => { const sk = skillOf(t.skill); return img(sk ? sk.area : "hero"); };

VIEWS.session = function(){
  if(!SESS) return VIEWS.home();
  const t = curTask(), dc = tIstCheck();
  // Der Nachschlag am Ende zählt für sich, sonst wüchse die Runde mit jedem Fehler.
  let wo = t.redo ? `Nochmal · ${SESS.i - SESS.total + 1} von ${SESS.tasks.length - SESS.total}` : `${SESS.i + 1} von ${SESS.total}`;
  let pct = SESS.i/Math.max(1, SESS.tasks.length)*100, titel = esc(kurzTitel({title:SESS.title || ""}));
  if(dc){
    const z = dcZaehlung(dcOffenerLauf(), SESS.dcRunde);
    pct = z.beantwortet/Math.max(1, z.gesamt)*100; titel = "🧭 Denk-Check";
    wo = `Runde ${SESS.dcRunde} · ${Math.min(z.gesamt, z.beantwortet + (SESS.answered ? 0 : 1))} von ${z.gesamt}`;
  }else if(!SESS.i && SESS.vorlaufFuer) titel = `Hilft dir gleich bei: ${esc(SESS.vorlaufFuer)}`;
  const kopf = `<div class="tkopf"><button onclick="quitSession()" aria-label="Beenden">✕</button>
    <div class="tfort"><i style="width:${Math.min(100, pct)}%"></i></div><span>${titel} · ${wo}</span></div>`;
  // Im Denk-Check gibt es nach der Antwort kein Richtig oder Falsch.
  if(dc && SESS.answered) return kopf + `<main class="tdank"><div class="dc-daumen">👍</div><button class="los" id="cont" onclick="nextTask()">👍 Weiter!</button></main>`;
  if(T_SCHREIB.has(t.type)) return kopf + `<main class="stift">${tFrage(t)}${tFeld(t)}</main>`;
  if(!SESS.answered && SESS.denkFuer !== SESS.i){ SESS.denkFuer = SESS.i; SESS.denkOffen = true; }  // hier ist Platz dafür
  return kopf + `<div id="fitwrap"><div><div class="tueb">${RENDER[t.type](t)}</div></div></div>`;
};

/* Aus mountSession() nach jedem Aufbau. Alles, was nicht geschrieben wird,
   zeichnet dieselbe Ansicht wie das Handy; hier kommt sie auf zwei Hälften:
   links, was zur Frage gehört, rechts die Antwort. */
const T_LINKS = ".q,.lg-q,.story,.hlwrap,.bw-frage,.merk-balken,.lg-gef";
function tEinhaengen(){
  const t = curTask();
  if(T_SCHREIB.has(t.type)) return tStiftEinhaengen(t);
  const k = document.querySelector(".tueb"); if(!k) return;
  const links = document.createElement("div"), rechts = document.createElement("div");
  links.className = "tlinks"; rechts.className = "trechts";
  links.style.setProperty("--tbild", `url("${tBildVon(t)}")`);
  const raetsel = t.type === "positionen" || t.type === "logikgitter";
  [...k.children].forEach(e => {
    const gehoertLinks = raetsel && e.classList.contains("q") ? false : e.matches(T_LINKS)
      || (e.matches(".grid,.rob-grid,.rob-progwrap,.rob-prog") && !e.querySelector("button:not(.spk)"));
    (gehoertLinks ? links : rechts).appendChild(e);
  });
  k.append(links, rechts);
}

/* =============================================================== Stift
   Zahlen mit der Hand. Die Striche liest Google ML Kit auf dem Gerät
   (android/app/src/tablet/…/StiftPlugin.java) mit zwei Modellen, Deutsch und
   Englisch. Sicher ist eine Zahl nur, wenn beide dasselbe lesen; sonst wird
   freundlich um eine zweite, deutlichere gebeten — das zählt nie als Fehler.
   Ob die Zahl stimmt, weiß dieser Teil nicht: Er verriete sonst die Lösung.
   Das Karoblatt zum Ausprobieren wird nie gelesen und nie bewertet. */
const STIFT = {stand:"fehlt", p:((window.Capacitor || {}).Plugins || {}).Stift || null};
let tEingabe = "stift";
try{ tEingabe = localStorage.getItem("mc-eingabe") === "tasten" ? "tasten" : "stift"; }catch(e){}
const tMitStift = () => tEingabe === "stift" && STIFT.stand === "bereit";
const tStiftAn = t => T_SCHREIB.has(t.type) && tMitStift();

async function stiftLaden(){
  if(!STIFT.p || STIFT.stand !== "fehlt") return;
  STIFT.stand = "laedt";
  try{ await STIFT.p.bereit(); STIFT.stand = "bereit"; }catch(e){ STIFT.stand = "fehlt"; }
  if(view.name === "settings") return render();
  // Nur bei Erfolg neu aufbauen: Nach einem Fehlschlag hieße das sofort wieder
  // laden, und die Seite flackerte endlos.
  if(STIFT.stand === "bereit" && view.name === "session" && SESS && T_SCHREIB.has(curTask().type) && !SESS.answered && !SESS.typed) render();
}
setTimeout(stiftLaden, 50);

function tEingabeWaehlen(k){
  tEingabe = k;
  try{ localStorage.setItem("mc-eingabe", k); }catch(e){}
  if(k === "stift") stiftLaden();
  if(TS){ clearTimeout(TS.uhr); TS.folge++; TS.antwort.striche = []; TS.gelesen = null; TS.meldung = ""; TS.bestaetigen = false; }
  if(SESS && !SESS.answered) SESS.typed = "";
  render();
}

/* Zustand der laufenden Schreibaufgabe. Das Karoblatt gilt für die ganze
   Aufgabe, die Antwort je Schritt. */
let TS = null;
const tFlaeche = () => ({striche:[], mass:null});
function tStand(){
  if(!TS || TS.sess !== SESS || TS.i !== SESS.i) TS = {sess:SESS, i:SESS.i, karo:tFlaeche(), zuletzt:"antwort", step:-1};
  if(TS.step !== SESS.step) Object.assign(TS, {step:SESS.step, antwort:tFlaeche(), zuletzt:"antwort", gelesen:null, meldung:"", unklar:0,
                                               folge:(TS.folge || 0) + 1, bestaetigen:false});
  return TS;
}

function tFrage(t){
  const fertig = SESS.answered, schritt = t.type === "mehrschritt";
  const q = schritt ? t.steps[SESS.step].q : t.q || "", m = /^(.+?\?)\s+(\S.*)$/.exec(q);
  const [frage, dazu] = m ? [m[1], m[2]] : [q, ""];
  const bild = t.svg ? `<div class="bildfeld">${fertig ? tLoesungsbild(t) : t.svg}</div>` : `<div class="tkopfbild"><img src="${tBildVon(t)}" alt=""></div>`;
  const vor = schritt ? `<p class="tgesch">${esc(t.q)}</p>${SESS.step ? `<ol class="tschritte">${t.steps.slice(0, SESS.step).map(s =>
    `<li>${esc(s.q)} <b>${fmtNum(s.a)}</b></li>`).join("")}</ol>` : ""}` : "";
  return `<div class="tfrage">${bild}<div class="unten">${vor}
    <h2 class="${frage.length > 70 ? "lang" : ""}">${schritt ? `<small>Schritt ${SESS.step + 1} von ${t.steps.length}</small>` : ""}${esc(frage)}</h2>
    ${dazu ? `<p>${esc(dazu)}</p>` : ""}${tVorlesen(schritt && !SESS.step ? t.q + " " + q : q)}</div></div>`;
}

const tKaro = () => tIstCheck() ? "" : `<div class="blatt kariert"><em>Zum Ausprobieren</em>
    <button class="leeren" onclick="tLeeren('karo')" aria-label="Karoblatt leeren">🧽</button><canvas id="tkaro"></canvas></div>`;
function tFeld(t){
  const z = tStand(), pruef = t.type === "mehrschritt" ? "checkStep()" : "checkZahl()";
  if(SESS.answered) return tRueck(t);
  if(!tMitStift()) return `<div class="tfeld zweizeilig"><div class="tzwei-f">${tKaro()}<div class="ttasten">${display()}${numpad(pruef)}</div></div>
    <div class="tasten"><button onclick="tZurueck()">Strich zurück</button>
      ${STIFT.stand === "bereit" ? `<button onclick="tEingabeWaehlen('stift')">✏️ Mit dem Stift</button>` : `<small>${tEingabe === "stift" ? tStiftGrund() : ""}</small>`}</div></div>`;
  return `<div class="tfeld"><div class="tzwei-f">${tKaro()}<div class="blatt antwort"><em>Deine Antwort</em><canvas id="tcanvas"></canvas></div></div>
    <div id="tlies">${tLiesHtml()}</div>
    <div class="tasten"><button onclick="tZurueck()">Zurück</button><button onclick="tLeeren('antwort')">Wegwischen</button>
      <button onclick="tEingabeWaehlen('tasten')">Tasten</button><button class="los" id="tpruef" onclick="tPruefen()">Prüfen</button></div></div>`;
}
const tStiftGrund = () => STIFT.stand === "laedt" ? "Der Stift wird eingerichtet. Nimm so lange die Tasten."
  : STIFT.p ? "Der Stift braucht einmal WLAN. Nimm so lange die Tasten." : "";
function tLiesHtml(){
  const z = tStand(), frag = s => `<div class="lies frag"><small id="tmeldung">${s}</small></div>`;
  if(z.meldung) return frag(esc(z.meldung));
  if(!z.gelesen) return `<div class="lies"><span>&nbsp;</span></div>`;
  if(z.gelesen.zahl === null) return frag("Das kann ich noch nicht lesen. Schreib ruhig größer.");
  if(!z.gelesen.sicher) return frag("Ist das eine " + z.gelesen.zahl + "? Schreib sie bitte noch mal ganz deutlich.");
  return `<div class="lies"><span>Ich lese</span><b id="tgelesen">${z.gelesen.zahl}</b><small>${z.bestaetigen ? "Stimmt das? Dann tipp noch mal auf Prüfen."
    : "Stimmt das nicht? Wisch weg und schreib neu."}</small></div>`;
}
function tLiesNeu(){ const el = document.getElementById("tlies"); if(el) el.innerHTML = tLiesHtml(); }

/* ---- Tinte */
const T_FELDER = {karo:["tkaro", "#b3a9d2", 3], antwort:["tcanvas", "#f2eeff", 5]};
const tPassung = (r, b) => { const f = Math.min(r.width/b.w, r.height/b.h); return {f, x:(r.width - b.w*f)/2, y:(r.height - b.h*f)/2}; };
function tMalen(name){
  const [id, farbe, breite] = T_FELDER[name], c = document.getElementById(id); if(!c) return;
  const f = tStand()[name], r = c.getBoundingClientRect(), d = window.devicePixelRatio || 1;
  c.width = Math.round(r.width*d); c.height = Math.round(r.height*d);
  const x = c.getContext("2d"); x.scale(d, d);
  x.lineCap = x.lineJoin = "round"; x.lineWidth = breite;
  x.strokeStyle = SESS.answered ? SESS.lastOk ? "#25d0c0" : "#ffb238" : farbe;
  // Nach der Antwort hat das Blatt ein anderes Maß — die Schrift wird eingepasst.
  if(f.mass){ const p = tPassung(r, f.mass); x.translate(p.x, p.y); x.scale(p.f, p.f); }
  f.striche.forEach(s => tStrich(x, s, 0));
}
function tStrich(x, s, ab){
  x.beginPath();
  if(s.length === 1){ x.moveTo(s[0][0], s[0][1]); x.lineTo(s[0][0] + .1, s[0][1]); }
  else for(let i = Math.max(0, ab - 1); i < s.length; i++) i === Math.max(0, ab - 1) ? x.moveTo(s[i][0], s[i][1]) : x.lineTo(s[i][0], s[i][1]);
  x.stroke();
}
let tStiftZuletzt = -1e9;
function tStiftEinhaengen(t){
  if(STIFT.stand === "fehlt" && tEingabe === "stift") stiftLaden();
  const z = tStand(); z.schreibt = false;
  for(const name of ["karo", "antwort"]){
    const c = document.getElementById(T_FELDER[name][0]); if(!c) continue;
    const f = z[name];
    // Ein leeres Blatt bestimmt sein Maß selbst. Erst danach malen, sonst läge
    // die neue Tinte neben dem Stift.
    if(!SESS.answered && (!f.striche.length || !f.mass)){ const r = c.getBoundingClientRect(); f.mass = {w:r.width, h:r.height}; }
    tMalen(name);
    if(!SESS.answered) tSchreibbar(c, z, name);
  }
}
function tSchreibbar(c, z, name){
  const f = z[name], antwort = name === "antwort";
  let zeiger = null, strich = null, art = "";
  // Handballen oder vom System abgebrochene Berührung: Dieser Strich war keiner.
  const verwerfen = () => { const i = f.striche.indexOf(strich); if(i >= 0) f.striche.splice(i, 1);
    zeiger = null; strich = null; if(antwort) z.schreibt = false; tMalen(name); };
  const punkt = e => { const r = c.getBoundingClientRect(), p = tPassung(r, f.mass);
    return [(e.clientX - r.left - p.x)/p.f, (e.clientY - r.top - p.y)/p.f, Math.round(e.timeStamp)]; };
  c.addEventListener("pointerdown", e => {
    e.preventDefault();
    if(e.pointerType === "pen") tStiftZuletzt = e.timeStamp;
    // Wird mit dem Stift geschrieben, ist jede Berührung daneben die Hand.
    else if(e.timeStamp - tStiftZuletzt < 60000) return;
    // Lag die Hand schon auf, übernimmt der Stift.
    if(zeiger !== null){ if(e.pointerType === "pen" && art !== "pen") verwerfen(); else return; }
    zeiger = e.pointerId; art = e.pointerType; try{ c.setPointerCapture(zeiger); }catch(x){}
    z.zuletzt = name;
    if(antwort){
      clearTimeout(z.uhr); z.folge++; z.bestaetigen = false; z.schreibt = true;
      if(z.meldung || (z.gelesen && !z.gelesen.sicher)){ f.striche = []; tMalen(name); }   // nach einer Nachfrage neu anfangen
      if(z.meldung || z.gelesen){ z.meldung = ""; z.gelesen = null; tLiesNeu(); }
    }
    strich = [punkt(e)]; f.striche.push(strich); tStrich(c.getContext("2d"), strich, 0);
  });
  c.addEventListener("pointermove", e => {
    if(e.pointerType === "pen") tStiftZuletzt = e.timeStamp;
    if(e.pointerId !== zeiger) return;
    const ab = strich.length, mehr = e.getCoalescedEvents ? e.getCoalescedEvents() : [];
    (mehr.length ? mehr : [e]).forEach(x => strich.push(punkt(x)));
    tStrich(c.getContext("2d"), strich, ab);
  });
  const ende = e => { if(e.pointerId !== zeiger) return;
    if(e.type === "pointercancel") verwerfen(); else { zeiger = null; strich = null; }
    if(antwort){ z.schreibt = false; z.letzter = performance.now(); clearTimeout(z.uhr); z.uhr = setTimeout(tLesen, 450); } };
  c.addEventListener("pointerup", ende); c.addEventListener("pointercancel", ende);
}
addEventListener("resize", () => { if(view.name === "session" && SESS && T_SCHREIB.has(curTask().type)){ tMalen("karo"); tMalen("antwort"); } });

/* ---- Lesen */
/* Buchstaben, die beim Lesen von Ziffern herauskommen. Die Zuordnung ist fest
   und kennt die Lösung nicht. */
const T_ZIFFER = {O:0, o:0, D:0, Q:0, "°":0, l:1, I:1, i:1, "|":1, "/":1, "!":1, "]":1, "[":1, Z:2, z:2, A:4, S:5, s:5, G:6, b:6, B:8, g:9, q:9};
function tZahlAus(kandidaten){
  const rein = (kandidaten || []).map(k => String(k).replace(/[\s.,'’]/g, ""));
  const direkt = rein.find(k => /^\d{1,7}$/.test(k));
  if(direkt !== undefined) return direkt;
  const k = rein[0] || "", z = [...k].map(b => /\d/.test(b) ? b : b in T_ZIFFER ? T_ZIFFER[b] : "?").join("");
  return /^\d{1,7}$/.test(z) ? z : null;
}
/* Beide Lesarten zusammen: sicher nur, wenn sie übereinstimmen. */
function tGelesen(e){
  const a = tZahlAus(e.deutsch), b = tZahlAus(e.englisch);
  return {zahl:a !== null ? a : b, sicher:a !== null && a === b};
}
/* Kommt inzwischen ein neuer Strich dazu, gilt das Ergebnis nicht mehr.
   Nachgefragt wird erst nach T_PAUSE ohne neuen Strich: Kinder setzen mitten in
   der Zahl ab, und eine halbe 4 ist noch keine unleserliche. sofort: ohne Warten,
   wenn das Kind schon auf Prüfen getippt hat. */
const T_PAUSE = 1500, T_GESEHEN = 700;
async function tLesen(sofort){
  if(!SESS || SESS.answered) return;
  const z = tStand(); clearTimeout(z.uhr);
  const folge = ++z.folge;                 // macht jedes noch laufende Lesen ungültig
  z.bestaetigen = false;
  if(!z.antwort.striche.length){ z.gelesen = null; return tLiesNeu(); }
  try{
    const e = await STIFT.p.lesen({striche:z.antwort.striche, breite:z.antwort.mass.w, hoehe:z.antwort.mass.h});
    if(TS !== z || z.folge !== folge) return;
    const g = tGelesen(e || {}), rest = T_PAUSE - (performance.now() - (z.letzter || 0));
    if(!g.sicher && sofort !== true && rest > 0){ z.uhr = setTimeout(() => tLesen(true), rest); return; }
    z.gelesen = g; z.meldung = ""; z.seit = performance.now();
    if(z.gelesen.zahl !== null && !z.gelesen.sicher && ++z.unklar > 1){ z.gelesen = null; z.meldung = "Das kann ich nicht sicher lesen. Nimm für diese Zahl lieber die Tasten."; }
  }catch(e){
    if(TS !== z || z.folge !== folge) return;
    z.gelesen = null; z.meldung = "Der Stift macht gerade Pause. Nimm so lange die Tasten.";
  }
  tLiesNeu();
}
function tLeeren(name){
  const z = tStand(); z[name].striche = [];
  if(name === "antwort"){ clearTimeout(z.uhr); z.folge++; z.gelesen = null; z.meldung = ""; z.bestaetigen = false; tLiesNeu(); }
  tMalen(name);
}
/* Nimmt den letzten Strich weg, und zwar dort, wo zuletzt geschrieben wurde. */
function tZurueck(){
  const z = tStand(), name = tMitStift() ? z.zuletzt : "karo"; z[name].striche.pop(); tMalen(name);
  if(name === "antwort"){ z.gelesen = null; z.meldung = ""; z.letzter = performance.now(); tLesen(); }
}
/* Gewertet wird nur eine sicher gelesene Zahl, die lange genug als „Ich lese …"
   dastand, um sie zu sehen. Wer schneller tippt, sieht sie erst und bestätigt. */
async function tPruefen(){
  if(!SESS || SESS.answered) return;
  const z = tStand(), schonDa = !!z.gelesen && performance.now() - z.seit >= T_GESEHEN, step = SESS.step;
  if(z.schreibt) return;                    // der Stift liegt noch auf
  if(!z.gelesen){
    if(!z.antwort.striche.length){ z.meldung = "Schreib deine Zahl in das gelbe Feld."; return tLiesNeu(); }
    await tLesen(true);
  }
  if(TS !== z || SESS !== z.sess || SESS.i !== z.i || SESS.step !== step || SESS.answered) return;
  if(!z.gelesen || !z.gelesen.sicher) return;
  if(!schonDa){ if(!z.bestaetigen){ z.bestaetigen = true; z.seit = performance.now(); } return tLiesNeu(); }
  SESS.typed = z.gelesen.zahl.replace(/^0+(?=\d)/, "");
  curTask().type === "mehrschritt" ? checkStep() : checkZahl();
}

/* ---- Rückmeldung */
/* Was war los? Nur Aussagen, die sicher stimmen — sonst ein freundlicher Satz. */
function tBefund(gegeben, soll, t){
  const g = parseInt(gegeben, 10), s = Number(soll), k = t.kern || {};
  if(!isFinite(g)) return "Schau mal, so geht es:";
  if(k.art === "gitterfigur" && k.modus === "figur" && !(k.halbe || []).length){
    const rand = tRand(k.zellen).length, fl = k.zellen.length;
    if(k.frage === "umfang" && g === fl && fl !== s) return "Das ist die Fläche. Gesucht ist der Rand.";
    if(k.frage === "flaeche" && g === rand && rand !== s) return "Das ist der Rand. Gesucht ist die Fläche.";
    const was = k.frage === "umfang" ? "Seite" : "Kästchen", eine = k.frage === "umfang" ? "Eine" : "Ein";
    if(g === s - 1) return `Fast! ${eine} ${was} fehlt dir.`;
    if(g === s + 1) return `Fast! ${eine} ${was} zu viel.`;
  }
  const a = String(g), b = String(s);
  if(a !== b && a.length === b.length && a.length > 1 && [...a].sort().join("") === [...b].sort().join("")) return "Fast! Die Ziffern sind vertauscht.";
  if(g * 10 === s) return "Fast! Da fehlt eine Null.";
  if(g === s * 10) return "Fast! Da ist eine Null zu viel.";
  if(Math.abs(g - s) === 1) return "Fast! Nur eins daneben.";
  return "Noch nicht. Schau mal:";
}
function tRueck(t){
  const z = tStand(), ok = SESS.lastOk, schritt = t.type === "mehrschritt" ? t.steps[SESS.step] : t;
  const dort = z.antwort.striche.length ? `<canvas id="tcanvas"></canvas>` : `<b class="tgetippt" style="color:${ok ? "var(--teal)" : "var(--amber)"}">${esc(SESS.typed)}</b>`;
  const loesung = t.type === "mehrschritt" ? (ok ? t.steps : t.steps.slice(0, SESS.step + 1)).map(x => `${esc(x.q)} <b>${fmtNum(x.a)}</b>`).join("<br>")
    : `Richtig ist <b>${fmtNum(t.a)}</b>.${!ok && tHatWeg(t) ? " Schau links, da siehst du es." : ""}`;
  return `<div class="tfeld${ok ? " gut" : ""}"><div class="blatt antwort"><em>Deine Antwort</em>${dort}</div>
    <div class="rueck">${begleiterAktiv() ? `<img src="${avatarImg(ok ? "jubelt" : "gruebelt")}" alt="">` : ""}
      <div>${feedback(t, loesung, ok ? "" : tBefund(SESS.typed, schritt.a, t))}</div></div>
    <div class="tasten">${tVorlesen(ok ? "" : `Richtig ist ${fmtNum(schritt.a)}. ${t.hint || ""}`)}<button class="los" id="cont" onclick="nextTask()">Weiter</button></div></div>`;
}

/* ---- Der Lösungsweg im Bild. Gezeichnet wird nur, was sich aus den
   Kerndaten der Aufgabe ergibt und dieselbe Zahl liefert wie die Lösung;
   passt etwas nicht zusammen, bleibt das Bild, wie es war. */
/* Randkanten einer Kästchenfigur, im Uhrzeigersinn aneinandergehängt:
   [[r0,c0],[r1,c1],[dr,dc]] in Gitterpunkten. */
function tRand(zellen){
  const da = new Set(zellen.map(z => z.join())), offen = [];
  const eck = [[-1,0, 0,0, 0,1], [0,1, 0,1, 1,1], [1,0, 1,1, 1,0], [0,-1, 1,0, 0,0]];
  zellen.forEach(([r, c]) => eck.forEach(([dr, dc, a, b, e, f]) => {
    if(!da.has([r+dr, c+dc].join())) offen.push([[r+a, c+b], [r+e, c+f], [dr, dc]]); }));
  offen.sort((x, y) => x[0][0] - y[0][0] || x[0][1] - y[0][1]);
  const aus = [];
  while(offen.length){
    let k = offen.shift(); aus.push(k);
    for(;;){ const i = offen.findIndex(x => x[0].join() === k[1].join()); if(i < 0) break; k = offen.splice(i, 1)[0]; aus.push(k); }
  }
  return aus;
}
/* Kürzester Weg um die Felsen (nicht schräg), als Felderliste — oder null. */
function tWegSuchen(k){
  const zu = new Set((k.felsen || []).map(z => z.join())), von = {[k.anker.join()]:null}, reihe = [k.anker];
  while(reihe.length){
    const p = reihe.shift();
    if(p.join() === k.schatz.join()){ const w = []; for(let q = p; q; q = von[q.join()]) w.unshift(q); return w; }
    for(const [dr, dc] of [[0,1],[1,0],[0,-1],[-1,0]]){
      const q = [p[0]+dr, p[1]+dc], s = q.join();
      if(q[0] < 0 || q[1] < 0 || q[0] >= k.n || q[1] >= k.n || zu.has(s) || s in von) continue;
      von[s] = p; reihe.push(q);
    }
  }
  return null;
}
function tOverlay(t){
  const k = t.kern || {}, txt = (x, y, n) => `<text x="${x}" y="${y}">${n}</text>`;
  if(k.art === "gitterfigur" && k.modus === "figur" && !(k.halbe || []).length){
    const u = 34;
    if(k.frage === "umfang"){
      const rand = tRand(k.zellen); if(rand.length !== t.a) return "";
      return `<g class="tweg-bild" transform="translate(17,17)">${rand.map(([a, b, d], i) =>
        `<path d="M${(a[1]+1)*u} ${(a[0]+1)*u}L${(b[1]+1)*u} ${(b[0]+1)*u}"/>` +
        txt(((a[1]+b[1])/2+1)*u + d[1]*8.5, ((a[0]+b[0])/2+1)*u + d[0]*8 + 3, i + 1)).join("")}</g>`;
    }
    if(k.zellen.length !== t.a) return "";
    return `<g class="tweg-bild gross" transform="translate(17,17)">${[...k.zellen].sort((a, b) => a[0]-b[0] || a[1]-b[1]).map(([r, c], i) =>
      txt((c+1.5)*u, (r+1.5)*u + 5, i + 1)).join("")}</g>`;
  }
  if(k.art === "karte" && k.schatz && k.anker){
    const w = tWegSuchen(k); if(!w || (w.length - 1)*(k.modus === "massstab" ? k.meter : 1) !== t.a) return "";
    const m = ([r, c]) => [c*44 + 22, r*44 + 22];
    return `<g class="tweg-bild karte" transform="translate(22,22)"><path d="M${w.map(p => m(p).join(" ")).join("L")}"/>${w.slice(1).map((p, i) => {
      const [x, y] = m(p); return `<circle cx="${x}" cy="${y}" r="10"/>` + txt(x, y + 4.5, i + 1); }).join("")}</g>`;
  }
  return "";
}
function tZusatz(t){
  const k = t.kern || {}, sum = h => h.flat().reduce((a, b) => a + b, 0);
  const plan = h => `<div class="tplan" style="grid-template-columns:repeat(${h[0].length},34px)">${h.flat().map(n => `<i class="${n ? "" : "leer"}">${n || ""}</i>`).join("")}</div>`;
  if(k.art === "wuerfelgebaeude" && sum(k.hoehen) === t.a)
    return plan(k.hoehen) + `<p>So hoch sind die Türme, von oben gesehen. Zusammen <b>${t.a}</b>.</p>`;
  if(k.art === "quader"){ const v = k.laenge*k.breite*k.hoehe, da = sum(k.hoehen);
    if(v - da === t.a) return `<p>Voll: ${k.laenge} · ${k.breite} · ${k.hoehe} = <b>${v}</b><br>Schon da: <b>${da}</b><br>${v} − ${da} = <b>${t.a}</b></p>`; }
  if(k.art === "punktmuster" && Array.isArray(k.punkte) && Array.isArray(k.gezeigt))
    return `<p>${k.gezeigt.map((b, i) => `Bild ${b}: <b>${k.punkte[i].length}</b>`).join(" · ")}</p>`;
  return "";
}
const tHatWeg = t => !!(t.svg && (tOverlay(t) || tZusatz(t)));
function tLoesungsbild(t){
  const o = tOverlay(t), z = tZusatz(t);
  return (o ? t.svg.replace(/<\/svg>\s*$/, o + "</svg>") : t.svg) + (z ? `<div class="tzusatz">${z}</div>` : "");
}

/* ============================================================== Ergebnis */
VIEWS.result = function(){
  const r = view.opts.res || {stars:1, pct:0, right:0, asked:0, title:"", fehler:[]};
  const m = mission(), nu = nextUnit(), fehler = r.fehler || [], platz = r.fund || r.spassFragen ? 3 : 5;
  const [los, knopf] = m.naechster ? [m.naechster.los, m.naechster.knopf] : ["startNext()", "▶ " + esc(kurzTitel(nu))];
  const satz = r.aufstieg ? "Das saß! Ab jetzt wird es ein bisschen schwerer." : r.stars >= 3 ? "Das hast du dir richtig erarbeitet!"
    : r.stars === 2 ? "Gut gemacht! Die Wackler holen wir uns noch." : "Du bist drangeblieben. Das zählt!";
  return `<main class="terg"><div class="links"><img src="${r.stars >= 3 ? img("win") : tMotiv(r.right)}" alt=""><div class="schleier"></div><div class="in">
      <div class="stars">${"★".repeat(r.stars)}<span class="off">${"★".repeat(3 - r.stars)}</span></div>
      <h1>${esc(kurzTitel(r))}</h1><p>${ergebnisSatz(r)}</p></div></div>
    <div class="rechts"><div class="grid3">
        <div class="stat"><b>${r.right} von ${r.asked}</b><span class="muted">auf Anhieb</span></div>
        <div class="stat"><b>${totalStars(S)}</b><span class="muted">Sterne</span></div>
        <div class="stat"><b>${konto().min}</b><span class="muted">Minuten heute</span></div></div>
      ${r.fund ? `<div class="tfund tkarte"><i>${r.fund.e}</i><div><h3>Mission geschafft!</h3><span>Dein Fundstück: <b>${esc(r.fund.n)}</b></span></div></div>` : ""}
      ${fehler.length ? `<div class="twack tkarte"><div class="ober">Das hat noch gewackelt</div>
        <ul>${fehler.slice(0, platz).map(f => `<li><button data-audio onclick="speak(${tAttr(f.q + (f.l ? " Richtig ist " + f.l : ""))})"><span>${esc(f.q || f.art)}</span><b>${esc(f.l)}</b></button></li>`).join("")}</ul>
        ${fehler.length > platz ? `<div class="muted">und ${fehler.length - platz} weitere</div>` : ""}</div>` : ""}
      ${r.spassFragen ? `<div class="tspass tkarte"><span>${r.spassAntwort ? "Danke dir!" : "Wie fandst du das?"}</span>${r.spassAntwort ? ""
        : ["🙁", "😐", "😄"].map((e, i) => `<button onclick="gibSpassFeedback(${i + 1})">${e}</button>`).join("")}</div>` : ""}
      ${tFuchsKarte(satz, r.stars >= 2 ? "jubelt" : "freut")}
      <div class="tasten"><button onclick="go('home')">Heute</button>${r.unitId ? `<button onclick="startUnit('${r.unitId}')">Nochmal</button>` : ""}
        <button class="los" id="cont" onclick="${los}">${knopf}</button></div></div></main>`;
};
