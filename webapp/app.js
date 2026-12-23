/* VDS RPG : Между Мирами — клиент мини-аппа (совместим со старым WebView) */

try { history.replaceState(null, "", location.pathname + location.search); } catch (e0) {}

var tg = (window.Telegram && window.Telegram.WebApp) ? window.Telegram.WebApp : null;
if (tg) {
  tg.expand();
  if (tg.ready) tg.ready();
  var rootStyle = document.documentElement.style;
  var TG_TOP = 0;
  function setTgTop() {
    var t = 0;
    try {
      if (tg.contentSafeAreaInset && typeof tg.contentSafeAreaInset.top === "number") t = tg.contentSafeAreaInset.top;
      if (!t && tg.safeAreaInset && typeof tg.safeAreaInset.top === "number") t = tg.safeAreaInset.top;
    } catch (e) {}
    if (t < 40) t = 64;
    TG_TOP = t;
    rootStyle.setProperty("--tg-top", t + "px");
    var r = 0, l = 0;
    try {
      if (tg.contentSafeAreaInset) {
        if (typeof tg.contentSafeAreaInset.right === "number") r = tg.contentSafeAreaInset.right;
        if (typeof tg.contentSafeAreaInset.left === "number") l = tg.contentSafeAreaInset.left;
      }
    } catch (e) {}
    // Ландшафтный Telegram резервирует края под «Назад/Закрыть» и меню. Если WebApp не сообщает inset,
    // подбираем запас по ширине: на компактном экране не съедаем всю строку, на широком оставляем 118px.
    if (window.innerWidth > window.innerHeight) {
      var sideInset = Math.min(118, Math.max(76, window.innerWidth * 0.15));
      if (l < sideInset) l = sideInset;
      if (r < sideInset) r = sideInset;
    }
    rootStyle.setProperty("--tg-right", r + "px");
    rootStyle.setProperty("--tg-left", l + "px");
  }
  setTgTop();
  var topTries = 0;
  var topTimer = setInterval(function () {
    setTgTop(); topTries++;
    if (topTries > 20) clearInterval(topTimer);
  }, 500);
  if (window.addEventListener) window.addEventListener("resize", setTgTop);
  if (tg.onEvent) { try { tg.onEvent("contentSafeAreaChanged", setTgTop); tg.onEvent("safeAreaChanged", setTgTop); } catch (e) {} }
  try { if (tg.disableVerticalSwipes) tg.disableVerticalSwipes(); } catch (e) {}
}
var INIT_DATA = tg ? tg.initData : "tg_id=1&first_name=Dev";

var STATE = null;     // state игрока
var META = null;      // константы
var IS_ADMIN = false; // админ-флаг
var MAINT = false;
var MODE = "campaign";    // техперерыв
var TAB = "menu";     // текущий экран: menu|map|rifts|chars|shop|brew|profile|admin|battle
var MAP_CHAPTER = 1;  // выбранная глава на карте
var BATTLE = null;    // сессия боя
var BATTLE_TARGET = 0;
var STANCE = {};      // char_id -> "attack"|"defend"
var BATTLE_BUSY = false; // блокируем двойное отправление хода
var CHAR_SELECTED_ID = null;
var CHAR_DETAIL_TOKEN = 0;
var FIGHTER_FILTERS = { query: "", rarity: "all", type: "all", team: "all", affinity: "all" };
var ADMIN_CHAR_PICKER = null;
var ADMIN_PROMO_CHAR = "";
var WORKSHOP_SECTION = "alchemy";
var WORKSHOP_RENDER_TOKEN = 0;

function charFaceFor(c) {
  if (!c) return "[[hero]]";
  if (c.face) return c.face;
  var key = c.key || "";
  var cat = (META && META.characters) || [];
  for (var i = 0; i < cat.length; i++) { if (cat[i].key === key) return cat[i].face || "[[hero]]"; }
  return "[[hero]]";
}
function normalizeSearch(value) {
  return String(value || "").toLowerCase().replace(/\s+/g, " ").trim();
}
function characterAffinities(c) {
  if (!c) return [];
  var values = c.affinities || c.affs || (c.aff ? [c.aff] : []);
  if (!Array.isArray(values)) values = [values];
  return values.filter(Boolean).map(function (value) { return String(value); });
}

var IC_DARK = '<img class="ic" src="/app/img/darkness.png" alt="">';
var IC_EGEZ = '<img class="ic" src="/app/img/egez.png" alt="">';

function $(sel) { return document.querySelector(sel); }
var screen = $("#screen");

function esc(s) {
  return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; });
}
function fmt(n) { return Number(n || 0).toLocaleString("ru-RU"); }
function toast(msg) {
  var t = $("#toast");
  if (!t) return;
  t.textContent = msg;
  t.classList.remove("hidden");
  clearTimeout(t._h);
  t._h = setTimeout(function () { t.classList.add("hidden"); }, 2600);
}
function api(path, body) {
  body = body || {};
  var payload = { initData: INIT_DATA };
  for (var k in body) payload[k] = body[k];
  return fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  }).then(function (r) {
    return r.json().then(function (j) {
      if (j.maintenance) toast(j.error || "[[tools]] Тех перерыв");
      return j;
    });
  }).catch(function () { return { ok: false, error: "Нет связи с сервером" }; });
}

/* ── Чипы ── */
function renderChip() {
  if (!STATE) return;
  $("#tb-name").textContent = STATE.name || "";
  var lv = $("#tb-level");
  lv.textContent = "[[spark]] " + (STATE.level || 1);
  lv.className = "tb-chip star";
  var d = $("#tb-dark");
  d.innerHTML = IC_DARK + " " + fmt(STATE.darkness);
  d.className = "tb-chip dark";
  var e = $("#tb-egez");
  e.innerHTML = IC_EGEZ + " " + fmt(STATE.egez);
  e.className = "tb-chip egez";
}

/* ── Оверлей меню (3 точки / жест) ── */
function openMenu() { $("#menu_overlay").classList.remove("hidden"); }
function closeMenu(ev) {
  ev = ev || event;
  if (ev && ev.stopPropagation) ev.stopPropagation();
  var o = $("#menu_overlay");
  if (o) o.classList.add("hidden");
}
$("#menu_overlay").addEventListener("click", function (e) {
  if (e.target === this) this.classList.add("hidden");
});
function tryFullscreen() {
  try { if (tg && tg.requestFullscreen) tg.requestFullscreen(); } catch (e) {}
  try { if (tg && tg.lockOrientation) tg.lockOrientation("landscape"); } catch (e) {}
}
function goMenu()   { TAB = "menu";    render(); }
function goChars()  { TAB = "chars";   render(); }
function goShop()   { TAB = "shop";    render(); }
function goWorkshop() { WORKSHOP_SECTION = "alchemy"; TAB = "brew"; render(); }
function goProfile(){ TAB = "profile"; render(); }
function goAdmin()  { TAB = "admin";   render(); }
function goBattle() { TAB = "map";     render(); }

/* ── Главное меню ── */
function nav(tab, icon, label) {
    return '<button class="hub-nav" ' + (tab ? 'onclick="TAB=\'' + tab + '\';render()"' : 'disabled') + '>[[' + icon + ']]<span>' + label + '</span></button>';
}
async function renderMap() {
  var r = await api("/api/campaign", { chapter: MAP_CHAPTER });
  if (r.ok) {
    var next = r.next;
    var team = STATE.team || [];
    var hero = null;
    (STATE.characters || []).forEach(function (c) { if (c.id === team[0]) hero = c; });
    var modeName = { campaign: "Кампания", ranked: "Ранкед", rifts: "Разломы" }[MODE] || "Кампания";
    screen.innerHTML =
      '<div class="hub">' +
        '<nav class="hub-rail">' + nav("chars", "mask", "Персонажи") + nav("shop", "bag", "Магазин") + nav("brew", "tools", "Мастерская") + nav("profile", "user", "Профиль") + '</nav>' +
        '<section class="hub-stage">' +
          '<div class="hub-sigil"><div class="hero-face">' + esc(charFaceFor(hero)) + '</div></div>' +
          '<div class="hub-name">' + esc(hero ? hero.name : STATE.name) + '</div>' +
          '<div class="hub-meta">Отряд ' + team.length + ' из ' + (STATE.team_size || 1) + ', уровень ' + (STATE.level || 1) + '</div>' +
          '<div class="hub-tools team-actions"><button onclick="goChars()">[[users]] Выбрать отряд</button><button onclick="randomTeam()">[[dice]] Случайный</button>' +
            (IS_ADMIN ? '<button class="admin-home" onclick="goAdmin()">[[gear]] Админка</button>' : '') + '</div>' +
        '</section>' +
        '<aside class="hub-go">' +
          '<div class="hub-soon">' + nav("", "shield", "Клан") + nav("", "news", "Новости") + nav("", "users", "Друзья") + '</div>' +
          '<button class="hub-mode" onclick="modeSelect()"><small>Режим</small>' + modeName + '</button>' +
          '<button class="hub-play" onclick="startPlay()">[[play]] Играть</button>' +
        '</aside>' +
      '</div>';
  } else {
    screen.innerHTML = '<div class="panel"><h3>[[alert]] ' + esc(r.error || "ошибка") + '</h3></div>';
  }
}
function randomTeam() {
  var owned = (STATE.characters || []).map(function (c) { return c.id; });
  if (!owned.length) { toast("Нет персонажей"); return; }
  owned = owned.slice().sort(function () { return Math.random() - 0.5; }).slice(0, STATE.team_size || 1);
  api("/api/character/team", { char_ids: owned }).then(function (r) {
    if (r.ok) { toast("Отряд обновлён"); refresh(); } else toast(r.error);
  });
}

/* ── Карта глав ── */
async function renderMapGrid() {
  var r = await api("/api/campaign");
  if (!r.ok) { toast(r.error); return; }
  var chapters = r.chapters || [];
  if (!chapters.length) { screen.innerHTML = '<div class="panel"><p class="muted">Нет данных по главам</p></div>'; return; }
  var cur = chapters.filter(function (c) { return c.chapter === MAP_CHAPTER; })[0] || chapters[0];
  var chBtns = "";
  chapters.forEach(function (c) {
    chBtns += '<button class="btn small' + (c.chapter === cur.chapter ? "" : "") + '" onclick="MAP_CHAPTER=' + c.chapter + ';renderMapGrid()"' + (c.unlocked ? "" : " disabled") + '>Глава ' + c.chapter + '</button>';
  });
  var locs = "";
  (cur.locations || []).forEach(function (l) {
    var cls = l.clears > 0 ? "done" : (l.locked ? "lock" : "next");
    locs += '<div class="loc ' + cls + '" onclick="' + (l.locked ? "toast('Локация закрыта')" : "startBattle(" + cur.chapter + "," + l.n + ")") + '"><div class="num">' + l.n + '</div>' + esc(l.theme || "") + (l.is_boss ? " [[skull]]" : "") + '</div>';
  });
  screen.innerHTML = '<div class="panel"><h3>[[map]] Глава ' + cur.chapter + ' — ' + esc(cur.name || "") + '</h3>' +
    '<div class="chapters">' + chBtns + '</div><div class="locgrid">' + locs + '</div></div>';
}

function modeSelect() {
  openModal('<h3>[[play]] Выбор режима</h3>' +
    '<button class="btn btn-play" style="margin:4px 0" onclick="MODE=\'campaign\';closeModal();render();toast(\'Режим: Кампания\')">[[map]] Кампания</button>' +
    '<button class="btn btn-play" style="margin:4px 0" onclick="MODE=\'ranked\';closeModal();TAB=\'ranked\';render()">[[trophy]] Ранкед</button>' +
    '<button class="btn btn-play" style="margin:4px 0" onclick="MODE=\'rifts\';TAB=\'rifts\';closeModal();render()">[[rift]] Разломы</button>');
}
async function startPlay() {
  if (MODE === "ranked") { TAB = "ranked"; render(); return; }
  if (MODE === "rifts") { TAB = "rifts"; render(); return; }
  TAB = "map"; render();
}

/* ── Ранкед ── */
var DRAFT_VALID = [
  [1,3,5],[1,2,4],[1,4,5],[1,2,5],[2,3,5],[2,4,5],[2,4,6],[3,4,5],[3,4,6],[3,5,6],[4,5,6]
]; // исключены [1,2,3] и [1,5,6]
function draftValid(picks) {
  var sorted = picks.slice().sort(function(a,b){return a-b;});
  for (var i = 0; i < DRAFT_VALID.length; i++) {
    var c = DRAFT_VALID[i];
    if (c[0]===sorted[0] && c[1]===sorted[1] && c[2]===sorted[2]) return true;
  }
  return false;
}
var RANK_RULES_UI = {
  "Деревянный": { wins: 1, ban: 0,  win: "30-50",  lose: "5-10",  req: "" },
  "Каменный":   { wins: 1, ban: 0,  win: "30-50",  lose: "10-15", req: "" },
  "Железный":   { wins: 2, ban: 0,  win: "20-50",  lose: "15-30", req: "" },
  "Золотой":    { wins: 2, ban: 3,  win: "20-40",  lose: "15-30", req: "20 персонажей 15+ ур.", req_chars: 20, req_lvl: 15 },
  "Алмазный":   { wins: 2, ban: 5,  win: "20-40",  lose: "20-30", req: "20 персонажей 15+ ур.", req_chars: 20, req_lvl: 15 },
  "Изумрудный": { wins: 3, ban: 10, win: "10-40",  lose: "20-40", req: "20 персонажей 15+ ур.", req_chars: 20, req_lvl: 15 },
  "Профессиональный": { wins: 3, ban: 15, win: "10-20", lose: "15-20", req: "25 персонажей 18+ ур.", req_chars: 25, req_lvl: 18 },
};
function rankReqOk(rule) {
  // проверка требования лиги по своим персонажам
  if (!rule || !rule.req_chars) return { ok: true, have: 0 };
  var have = 0;
  ((STATE && STATE.characters) || []).forEach(function (c) { if ((c.level || 1) >= rule.req_lvl) have++; });
  return { ok: have >= rule.req_chars, have: have };
}
var RANKS_UI = [
  { min: 0,    name: "Деревянный",       img: "img/ranks/wood.png",     group: "Начальная",
    marks: [[0,20],[20,50],[50,100],[100,150],[150,250]] },
  { min: 250,  name: "Каменный",         img: "img/ranks/stone.png",   group: "Начальная",
    marks: [[250,300],[300,350],[350,500],[500,600],[600,700]] },
  { min: 700,  name: "Железный",         img: "img/ranks/iron.png",     group: "Начальная",
    marks: [[700,800],[800,900],[900,1100],[1100,1300],[1300,1500]] },
  { min: 1500, name: "Золотой",          img: "img/ranks/gold.png",     group: "Продвинутая",
    marks: [[1500,1600],[1600,1800],[1800,2000],[2000,2200],[2200,2500]] },
  { min: 2500, name: "Алмазный",         img: "img/ranks/diamond.png",  group: "Продвинутая",
    marks: [[2500,2600],[2600,2800],[2800,3500],[3500,3800],[3800,4000]] },
  { min: 4000, name: "Изумрудный",       img: "img/ranks/emerald.png",  group: "Продвинутая",
    marks: [[4000,4200],[4200,4400],[4400,4600],[4600,4800],[4800,5000]] },
  { min: 5000, name: "Профессиональный", img: "img/ranks/pro.png",      group: "Профессиональный",
    marks: [] },
];
var ROMAN = ["I","II","III","IV","V"];
function rankFor(mmr) {
  var r = RANKS_UI[0];
  for (var i = 0; i < RANKS_UI.length; i++) if (mmr >= RANKS_UI[i].min) r = RANKS_UI[i];
  return r;
}
function rankMark(rank, mmr) {
  // номер отметки 1-5 внутри ранга (0 — если без отметок)
  if (!rank.marks || !rank.marks.length) return 0;
  var m = 1;
  for (var i = 0; i < rank.marks.length; i++) if (mmr >= rank.marks[i][0]) m = i + 1;
  return m;
}
function rankMarksHtml(rank, mmr) {
  if (!rank.marks || !rank.marks.length) return "";
  var m = rankMark(rank, mmr), h = '<div class="rank-marks">';
  for (var i = 0; i < rank.marks.length; i++) h += '<span class="rank-mark' + (i < m ? " full" : "") + '"></span>';
  return h + '</div>';
}
function rankRange(rank, nextMin) {
  if (!nextMin) return "от " + rank.min + " MMR";
  return rank.min + "–" + nextMin + " MMR";
}
function renderRanked() {
  var rk = (STATE && STATE.ranked) || { mmr: 0, wins: 0, losses: 0 };
  var cur = rankFor(rk.mmr);
  var next = null;
  for (var i = 0; i < RANKS_UI.length; i++) if (RANKS_UI[i].min > rk.mmr) { next = RANKS_UI[i]; break; }
  var mark = rankMark(cur, rk.mmr);
  var markName = mark ? " " + ROMAN[mark - 1] : "";
  var toNext = "";
  if (cur.marks && cur.marks.length && mark < 5) {
    toNext = '<div class="muted">До отметки ' + ROMAN[mark] + ': ' + (cur.marks[mark][0] - rk.mmr) + ' MMR</div>';
  } else if (next) {
    toNext = '<div class="muted">До ' + next.name + ': ' + (next.min - rk.mmr) + ' MMR</div>';
  } else {
    toNext = '<div class="muted">Максимальный ранг</div>';
  }
  var list = "", lastGroup = "";
  RANKS_UI.forEach(function (r, idx) {
    if (r.group !== lastGroup) { list += '<div class="rank-group">' + r.group + '</div>'; lastGroup = r.group; }
    var isCur = (r.name === cur.name);
    var cls = isCur ? " on" : "";
    var nextMin = (idx + 1 < RANKS_UI.length) ? RANKS_UI[idx + 1].min : 0;
    list += '<div class="rank-row' + cls + '"><img src="' + r.img + '" alt="' + r.name + '"><div style="flex:1"><b>' + r.name + (isCur ? markName : "") + '</b><span class="muted"> · ' + rankRange(r, nextMin) + '</span>' +
      (isCur ? rankMarksHtml(cur, rk.mmr) : "") + '</div>' + (isCur ? '<span class="tag inteam">вы здесь</span>' : "") + '</div>';
  });
  screen.innerHTML = '<div class="panel"><h3>[[trophy]] Ранговый бой · лига «' + cur.group + '»</h3>' +
    '<div class="rank-wrap"><div class="rank-left">' +
    '<div class="rank-hero"><img src="' + cur.img + '" alt=""><div><b>' + cur.name + markName + '</b>' + rankMarksHtml(cur, rk.mmr) +
    '<div class="muted">MMR ' + rk.mmr + ' · побед ' + rk.wins + ' · поражений ' + rk.losses + '</div>' +
    '<div class="muted">Соперников онлайн: <span id="opp-count">…</span></div>' +
    toNext + '</div></div>' +
    (RANK_RULES_UI[cur.name] && RANK_RULES_UI[cur.name].ban > 0 ? '<div class="muted" style="margin:4px 0">Перед боем: бан ' + RANK_RULES_UI[cur.name].ban + ' персонажей соперника</div>' : "") +
    (function () {
      var rule = RANK_RULES_UI[cur.name] || {};
      if (!rule.req_chars) return "";
      var chk = rankReqOk(rule);
      return '<div class="muted" style="margin:4px 0">Требование: ' + rule.req + ' — <b style="color:' + (chk.ok ? "var(--good)" : "var(--bad)") + '">у вас ' + chk.have + '</b></div>';
    })() +
    (function () {
      var rule = RANK_RULES_UI[cur.name] || {};
      var chk = rankReqOk(rule);
      if (!chk.ok) return '<button class="btn btn-play" id="ranked-btn" disabled style="opacity:.45;filter:grayscale(.6)">[[lock]] Нужно ' + rule.req_chars + ' персонажей ' + rule.req_lvl + '+ ур.</button>';
      return '<button class="btn btn-play" id="ranked-btn" onclick="rankedStart()">[[sword]] Найти бой</button>';
    })() +
    '</div><div class="rank-list">' + list + '</div></div></div>';
  api("/api/ranked/online", {}).then(function (r) {
    var el = document.getElementById("opp-count");
    if (el) el.textContent = r.ok ? r.count : "0";
  });
}
async function rankedStart() {
  try {
  var cur = rankFor((STATE && STATE.ranked ? STATE.ranked.mmr : 0));
  var rule = RANK_RULES_UI[cur.name] || {};
  var banCount = rule.ban || 0;
  if (banCount >= 5) { return draftStart(banCount); }
  if (banCount > 0) {
    // выбор банов из персонажей соперника (мы не знаем их заранее) — поэтому баним по своим, сервер фильтрует по имени
    var chars = (STATE && STATE.characters) || [];
    var picks = [];
    var html = '<h3>[[no]] Бан персонажей (' + banCount + ')</h3><div class="ch-grid" style="max-height:50vh;overflow-y:auto">';
    chars.forEach(function (c) {
      html += '<div class="card ch-card" style="cursor:pointer" onclick="banPick(this,' + banCount + ')"><div class="face">' + (c.face || "[[hero]]") + '</div><h4>' + esc(c.name) + '</h4><p class="muted">ур. ' + c.level + '</p></div>';
    });
    html += '</div><button class="btn btn-play" onclick="rankedStartGo(' + banCount + ')">Готово</button>';
    openModal(html);
    return;
  }
  rankedStartGo(0, []);
  } catch (e) { toast("Ошибка: " + (e && e.message || e)); }
}
function banPick(el, max) {
  if (el.classList.contains("ban-pick")) { el.classList.remove("ban-pick"); return; }
  if (document.querySelectorAll(".ban-pick").length >= max) { toast("Можно забанить не больше " + max); return; }
  el.classList.add("ban-pick");
}
async function rankedStartGo(banCount, picksFromModal) {
  try {
  var bans = [];
  if (banCount > 0) {
    var sel = document.querySelectorAll(".ban-pick");
    var names = [];
    sel.forEach(function (el) { names.push(el.querySelector("h4").textContent); });
    if (names.length !== banCount) { toast("Выберите ровно " + banCount + " для бана"); return; }
    // передаём имена — сервер фильтрует enemies по имени
    bans = names.slice(0, banCount);
    closeModal();
  }
  var btn = document.getElementById("ranked-btn");
  if (btn) { btn.disabled = true; btn.textContent = "[[search]] Ищем соперника…"; }
  var started = Date.now();
  var r = await api("/api/ranked/start", { bans: bans });
  var wait = 0;
  if (r.ok && r.battle && !r.battle.opponent_is_bot) wait = Math.max(0, 1500 - (Date.now() - started));
  setTimeout(function () {
  if (btn) { btn.disabled = false; btn.textContent = "[[sword]] Найти бой"; }
  if (!r.ok) {
    if (r.error && r.error.indexOf("Бой уже идёт") >= 0) {
      openModal('<h3>[[sword]] Бой уже идёт</h3><p class="muted">Продолжить текущий бой или сдаться (поражение + бан 30 мин)?</p>' +
        '<button class="btn btn-play" onclick="closeModal();TAB=\'battle\';render()">[[play]] Продолжить</button>' +
        '<button class="btn" style="margin-top:6px" onclick="abandonBattle()">[[flag]] Сдаться</button>');
      return;
    }
    toast(r.error); return;
  }
  BATTLE = r.battle || r;
  BATTLE_BUSY = false;
  BATTLE_TARGET = 0;
  STANCE = {};
  (BATTLE.fighters || []).forEach(function (f) { STANCE[f.char_id] = "attack"; });
  if (r.state) { STATE = r.state; renderChip(); }
  if (r.battle) toast(r.battle.opponent_is_bot ? "[[bot]] Соперник: бот" : "[[user]] Соперник: " + esc(r.battle.opponent));
  TAB = "battle";
  render();
  }, wait);
  } catch (e) { toast("Ошибка: " + (e && e.message || e)); }
}


/* ── Драфт (Алмазная+ лига) ── */
var DRAFT = null;
function draftStart(banCount) {
  DRAFT = { ban: banCount, picks: [], turn: 1 };
  renderDraft();
}
function renderDraft() {
  var chars = (STATE && STATE.characters) || [];
  var pool = chars.slice(0, 6);
  var html = '<h3>[[target]] Драфт — пик ' + DRAFT.turn + '/6</h3><p class="muted">Ваши пики: ' + DRAFT.picks.join(", ") + '</p><div class="ch-grid" style="max-height:50vh;overflow-y:auto">';
  pool.forEach(function (c, i) {
    var taken = DRAFT.picks.indexOf(i + 1) >= 0;
    html += '<div class="card ch-card' + (taken ? " ban-pick" : "") + '" ' + (taken ? "" : 'onclick="draftPick(' + (i + 1) + ')"') + '><div class="face">' + (c.face || "[[hero]]") + '</div><h4>' + esc(c.name) + '</h4><p class="muted">ур. ' + c.level + '</p></div>';
  });
  html += '</div>';
  if (DRAFT.picks.length === 3) {
    html += '<button class="btn btn-play" onclick="draftGo()">Готово — ' + DRAFT.picks.join(",") + '</button>';
  }
  openModal(html);
}
function draftPick(n) {
  if (DRAFT.picks.indexOf(n) >= 0) return;
  DRAFT.picks.push(n);
  DRAFT.turn++;
  renderDraft();
}
function draftGo() {
  if (!draftValid(DRAFT.picks)) { toast("[[no]] Недопустимая комбинация пиков"); return; }
  var names = [];
  var chars = (STATE && STATE.characters) || [];
  DRAFT.picks.forEach(function (i) { if (chars[i - 1]) names.push(chars[i - 1].name); });
  DRAFT = null;
  closeModal();
  rankedStartGo(0, names);
}

async function renderRifts() {
  TAB = "rifts";
  setTgBack();
  var r = await api("/api/rifts/status", {});
  if (!r.ok) { toast(r.error); return; }
  var rf = r.rifts || { closed: 0 };
  var closed = Number(rf.closed || 0);
  var unlocked = r.unlocked_chapters || [1];
  var html = '<div class="panel rift-panel"><h3>[[rift]] Разломы дня</h3>' +
    '<p class="muted">Победы: ' + closed + ' / ' + Number(r.per_day || 8) + ' · за победу +250 Тьмы</p>' +
    '<p class="rift-open-chapters">Доступные источники врагов: главы ' + esc(unlocked.join(", ")) + '</p>';
  if (r.other_battle) html += '<p class="rift-warning">Сначала завершите текущий бой.</p>';
  for (var i = 1; i <= r.per_day; i++) {
    var done = i <= closed;
    var current = i === closed + 1 && closed < r.per_day;
    if (done) {
      html += '<div class="rift-step done">[[ok]] Разлом ' + i + ' закрыт</div>';
    } else if (current) {
      var label = r.active_battle ? "[[play]] Продолжить бой" : (r.pending ? "[[refresh]] Повторить разлом" : "[[sword]] Начать бой");
      html += '<button class="btn btn-play rift-step current" onclick="riftStart()"' + (r.other_battle ? " disabled" : "") + '>[[rift]] Разлом ' + i + ' · ' + label + '</button>';
    } else {
      html += '<div class="rift-step locked">[[lock]] Разлом ' + i + '</div>';
    }
  }
  if (closed >= r.per_day) html += '<p class="rift-complete">Все разломы закрыты! +2 свитка прокачки</p>';
  html += '</div>';
  screen.innerHTML = html;
}
async function riftStart() {
  var r = await api("/api/rifts/start", {});
  if (!r.ok) { toast(r.error); return; }
  BATTLE = r.battle || null;
  BATTLE_BUSY = false;
  BATTLE_TARGET = 0;
  STANCE = {};
  (BATTLE && BATTLE.fighters || []).forEach(function (f) { STANCE[f.char_id] = "attack"; });
  if (r.state) { STATE = r.state; renderChip(); }
  TAB = "battle";
  render();
}

/* ── Бой: регистрируемые сценарии катсцен ── */
var BATTLE_CUTSCENES = {};
var BATTLE_CUTSCENE_COLORS = {
  violet: "#c084fc", gold: "#fde047", orange: "#fb923c", cyan: "#67e8f9", teal: "#5eead4", blue: "#93c5fd"
};
var BATTLE_CUTSCENE_AFFINITY_PALETTE = {
  "Огонь": "orange", "Лёд": "cyan", "Вода": "blue", "Пар": "cyan", "Воздух": "teal", "Песок": "orange",
  "Кристалл": "violet", "Кислота": "teal", "Металл": "blue", "Земля": "orange", "Порядок": "gold", "Хаос": "violet",
  "Время": "violet", "Скорость": "cyan", "Пространство": "blue", "Гравитация": "violet", "Магнит": "blue", "Молния": "violet",
  "Энергия": "cyan", "Пустота": "violet", "Жизнь": "teal", "Смерть": "violet", "Кровь": "orange", "Яд": "teal",
  "Природа": "teal", "Дыхание": "cyan", "Сон": "violet", "Страх": "violet", "Плазма": "orange", "Кость": "blue",
  "Свет": "gold", "Иллюзия": "violet", "Пси": "violet", "Связь": "cyan", "Память": "blue", "Катапси": "violet",
  "Тень": "violet", "Звук": "cyan", "Руны": "gold", "Механика": "blue"
};
var BATTLE_CUTSCENE_EFFECTS = { lunge: 1, trail: 1, projectile: 1, impact: 1, camera: 1, damage: 1, evade: 1, guard: 1, label: 1 };
function registerBattleCutscene(name, definition) {
  if (!name || !definition || !Array.isArray(definition.timeline)) return false;
  var palette = BATTLE_CUTSCENE_COLORS[definition.palette] ? definition.palette : "violet";
  var timeline = definition.timeline.filter(function (cue) {
    return cue && BATTLE_CUTSCENE_EFFECTS[cue.effect];
  }).map(function (cue) {
    return { at: Math.max(0, Math.min(5000, Number(cue.at) || 0)), effect: cue.effect };
  });
  timeline.sort(function (a, b) { return a.at - b.at; });
  var lastCue = timeline.length ? timeline[timeline.length - 1].at : 0;
  BATTLE_CUTSCENES[name] = {
    duration: Math.max(lastCue + 100, Math.max(120, Math.min(6000, Number(definition.duration) || 360))),
    travel: Math.max(0.08, Math.min(0.62, Number(definition.travel) || 0.34)),
    palette: palette,
    timeline: timeline
  };
  return true;
}
function battleCutscenePalette(event, profile) {
  var flags = event.flags || [];
  if (flags.indexOf("critical") >= 0 || flags.indexOf("heavy") >= 0 || flags.indexOf("combo") >= 0) return profile.palette;
  return BATTLE_CUTSCENE_AFFINITY_PALETTE[event.affinity] || profile.palette;
}
registerBattleCutscene("slash", { duration: 440, travel: 0.34, palette: "violet", timeline: [
  { at: 0, effect: "lunge" }, { at: 90, effect: "trail" }, { at: 140, effect: "impact" },
  { at: 142, effect: "camera" }, { at: 150, effect: "damage" }
] });
registerBattleCutscene("critical-slash", { duration: 480, travel: 0.48, palette: "gold", timeline: [
  { at: 0, effect: "lunge" }, { at: 88, effect: "trail" }, { at: 138, effect: "impact" },
  { at: 140, effect: "camera" }, { at: 148, effect: "damage" }
] });
registerBattleCutscene("heavy-slash", { duration: 470, travel: 0.42, palette: "orange", timeline: [
  { at: 0, effect: "lunge" }, { at: 105, effect: "trail" }, { at: 158, effect: "impact" },
  { at: 160, effect: "camera" }, { at: 166, effect: "damage" }
] });
registerBattleCutscene("combo-slash", { duration: 410, travel: 0.28, palette: "cyan", timeline: [
  { at: 0, effect: "lunge" }, { at: 70, effect: "trail" }, { at: 115, effect: "impact" },
  { at: 116, effect: "camera" }, { at: 120, effect: "damage" }
] });
registerBattleCutscene("arcane-bolt", { duration: 650, travel: 0.12, palette: "cyan", timeline: [
  { at: 0, effect: "projectile" }, { at: 355, effect: "impact" },
  { at: 358, effect: "camera" }, { at: 365, effect: "damage" }
] });
registerBattleCutscene("dodge", { duration: 280, travel: 0.22, palette: "teal", timeline: [
  { at: 0, effect: "evade" }, { at: 24, effect: "label" }
] });
registerBattleCutscene("guard", { duration: 270, travel: 0.12, palette: "blue", timeline: [
  { at: 0, effect: "guard" }, { at: 20, effect: "label" }
] });

/*
 * Cutscene format: { duration, travel, palette, timeline:[{at,effect}] }.
 * Cues: lunge, trail, projectile, impact, camera, damage, evade, guard, label.
 * Add a profile with registerBattleCutscene(), then select its key from a combat event's `animation`.
 */
function battleCutsceneDelay(ms) {
  return new Promise(function (resolve) { setTimeout(resolve, Math.max(0, ms)); });
}
function battleCutsceneUnit(ref) {
  if (!ref || !ref.side) return null;
  var nodes = document.querySelectorAll(".battle-unit[data-side][data-unit-id]");
  for (var i = 0; i < nodes.length; i++) {
    if (nodes[i].getAttribute("data-side") === String(ref.side) && nodes[i].getAttribute("data-unit-id") === String(ref.id)) return nodes[i];
  }
  return null;
}
function battleCutscenePoint(figure, stage) {
  var stageRect = stage.getBoundingClientRect();
  var rect = figure ? figure.getBoundingClientRect() : null;
  return rect ? { x: rect.left + rect.width / 2 - stageRect.left, y: rect.top + rect.height * 0.55 - stageRect.top } :
    { x: stageRect.width / 2, y: stageRect.height / 2 };
}
function battleCutsceneAnimate(element, className, duration, color, vector) {
  if (!element) return;
  var timers = element._battleCutsceneTimers || (element._battleCutsceneTimers = {});
  if (timers[className]) clearTimeout(timers[className]);
  if (color) element.style.setProperty("--battle-fx-color", color);
  if (vector) {
    element.style.setProperty("--battle-cutscene-x", vector.x + "px");
    element.style.setProperty("--battle-cutscene-y", vector.y + "px");
  }
  element.style.setProperty("--battle-cutscene-duration", duration + "ms");
  element.classList.remove(className);
  void element.offsetWidth;
  element.classList.add(className);
  timers[className] = setTimeout(function () {
    element.classList.remove(className);
    if (timers[className]) delete timers[className];
  }, duration + 40);
}
function battleCutsceneSpawn(ctx, className, point, text, duration) {
  var node = document.createElement("span");
  node.className = "battle-fx " + className + " palette-" + ctx.palette;
  node.style.left = point.x + "px";
  node.style.top = point.y + "px";
  if (text) node.textContent = text;
  ctx.layer.appendChild(node);
  setTimeout(function () { if (node.parentNode) node.parentNode.removeChild(node); }, duration || 700);
  return node;
}
function battleCutsceneDamage(ctx) {
  var node = document.createElement("span");
  node.className = "battle-fx battle-fx-damage palette-" + ctx.palette;
  node.style.left = ctx.targetPoint.x + "px";
  node.style.top = (ctx.targetPoint.y - 13) + "px";
  var amount = document.createElement("b");
  amount.textContent = "−" + fmt(Math.max(0, Math.round(Number(ctx.event.damage) || 0)));
  node.appendChild(amount);
  var flags = ctx.event.flags || [];
  var label = flags.indexOf("critical") >= 0 ? "КРИТ" : flags.indexOf("heavy") >= 0 ? "ТЯЖЁЛЫЙ УДАР" : flags.indexOf("combo") >= 0 ? "КОМБО" : "";
  if (label) {
    var note = document.createElement("small");
    note.textContent = label;
    node.appendChild(note);
  }
  ctx.layer.appendChild(node);
  setTimeout(function () { if (node.parentNode) node.parentNode.removeChild(node); }, 460);
}
function battleCutsceneCue(effect, ctx) {
  var color = BATTLE_CUTSCENE_COLORS[ctx.palette] || BATTLE_CUTSCENE_COLORS.violet;
  var x = Math.max(-112, Math.min(112, ctx.dx * ctx.profile.travel));
  var y = Math.max(-32, Math.min(32, ctx.dy * ctx.profile.travel * 0.35));
  if (effect === "lunge") {
    battleCutsceneAnimate(ctx.actorFigure, "cutscene-lunge", 320, color, { x: x, y: y });
  } else if (effect === "trail") {
    var distance = Math.sqrt(ctx.dx * ctx.dx + ctx.dy * ctx.dy);
    var trail = battleCutsceneSpawn(ctx, "battle-fx-trail", {
      x: (ctx.actorPoint.x + ctx.targetPoint.x) / 2,
      y: (ctx.actorPoint.y + ctx.targetPoint.y) / 2 - 4
    }, "", 270);
    trail.style.setProperty("--trail-length", Math.max(48, Math.min(205, distance * 0.66)) + "px");
    trail.style.setProperty("--trail-angle", Math.atan2(ctx.dy, ctx.dx) + "rad");
  } else if (effect === "projectile") {
    var projectile = battleCutsceneSpawn(ctx, "battle-fx-projectile", ctx.actorPoint, "", 360);
    projectile.style.setProperty("--projectile-x", ctx.dx + "px");
    projectile.style.setProperty("--projectile-y", ctx.dy + "px");
  } else if (effect === "impact") {
    battleCutsceneSpawn(ctx, "battle-fx-impact", ctx.targetPoint, "", 300);
  } else if (effect === "camera") {
    battleCutsceneAnimate(ctx.stage, "cutscene-camera", ctx.palette === "gold" ? 220 : 170, color);
  } else if (effect === "damage") {
    battleCutsceneAnimate(ctx.targetFigure, "cutscene-hit", 260, color);
    if (ctx.event.kind === "hit") battleCutsceneDamage(ctx);
  } else if (effect === "evade") {
    var retreatX = ctx.targetPoint.x >= ctx.actorPoint.x ? 22 : -22;
    battleCutsceneAnimate(ctx.targetFigure, "cutscene-evade", 250, color, { x: retreatX, y: -7 });
  } else if (effect === "guard") {
    battleCutsceneAnimate(ctx.targetFigure, "cutscene-guard", 280, color);
  } else if (effect === "label") {
    var label = ctx.event.kind === "dodge" ? "УКЛОНЕНИЕ" : "ЗАЩИТА";
    battleCutsceneSpawn(ctx, "battle-fx-label", { x: ctx.targetPoint.x, y: ctx.targetPoint.y - 27 }, label, 390);
  }
}
async function playBattleCutscene(event, stage, layer) {
  if (!event) return;
  var profile = BATTLE_CUTSCENES[event.animation] || BATTLE_CUTSCENES[event.kind] || BATTLE_CUTSCENES.slash;
  var actorNode = battleCutsceneUnit(event.attacker);
  var targetNode = battleCutsceneUnit(event.target);
  var actorFigure = actorNode && actorNode.querySelector(".battle-figure");
  var targetFigure = targetNode && targetNode.querySelector(".battle-figure");
  if (!targetFigure && event.kind === "guard") targetFigure = actorFigure;
  if (!actorFigure && !targetFigure) return;
  var actorPoint = battleCutscenePoint(actorFigure, stage);
  var targetPoint = battleCutscenePoint(targetFigure || actorFigure, stage);
  var start = Date.now();
  var ctx = { event: event, profile: profile, palette: battleCutscenePalette(event, profile), stage: stage, layer: layer,
    actorFigure: actorFigure || targetFigure, targetFigure: targetFigure || actorFigure,
    actorPoint: actorPoint, targetPoint: targetPoint, dx: targetPoint.x - actorPoint.x, dy: targetPoint.y - actorPoint.y };
  for (var i = 0; i < profile.timeline.length; i++) {
    if (TAB !== "battle" || !document.documentElement.contains(stage)) return;
    await battleCutsceneDelay(profile.timeline[i].at - (Date.now() - start));
    battleCutsceneCue(profile.timeline[i].effect, ctx);
  }
  await battleCutsceneDelay(profile.duration - (Date.now() - start));
}
async function playBattleCutscenes(events) {
  if (!Array.isArray(events) || !events.length || !screen) return;
  try {
    if (document.hidden || (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches)) return;
  } catch (e) {}
  var stage = screen.querySelector(".battle-stage");
  var layer = stage && stage.querySelector(".battle-cutscene-layer");
  if (!stage || !layer) return;
  for (var i = 0; i < events.length; i++) {
    if (TAB !== "battle") return;
    await playBattleCutscene(events[i], stage, layer);
  }
}

async function startBattle(chapter, loc) {
  var r = await api("/api/battle/start", { chapter: chapter, loc: loc });
  if (!r.ok) { toast(r.error); return; }
  BATTLE = r.battle || r;
  BATTLE_BUSY = false;
  BATTLE_TARGET = 0;
  STANCE = {};
  (BATTLE.fighters || []).forEach(function (f) { STANCE[f.char_id] = "attack"; });
  if (r.state) { STATE = r.state; renderChip(); }
  TAB = "battle";
  render();
}
function battlePct(value, max) {
  if (!(max > 0)) return 0;
  return Math.max(0, Math.min(100, Math.round(100 * Number(value || 0) / Number(max))));
}
function battleMeter(type, label, value, max) {
  var val = Math.max(0, Math.round(Number(value || 0)));
  var top = Math.max(0, Math.round(Number(max || 0)));
  return '<div class="battle-stat ' + type + '"><div class="battle-stat-label"><span>' + label + '</span><b>' + val + ' / ' + top + '</b></div>' +
    '<div class="battle-meter ' + type + '"><i style="width:' + battlePct(value, max) + '%"></i></div></div>';
}
function battleUnitArt(u, playerSide) {
  var src = '/app/img/battle/fighter.png?v=20261207a';
  if (playerSide) {
    var character = null;
    ((STATE && STATE.characters) || []).forEach(function (c) {
      if (c.id === u.char_id) character = c;
    });
    if (character) {
      if (character.key === "death_whisper") {
        return '<img class="battle-sprite-img ally" src="' + src + '" alt="' + esc(character.name || "Боец") + '">';
      }
      return '<span class="battle-monster battle-hero-face" role="img" aria-label="' + esc(character.name || "Боец") + '">' +
        esc(charFaceFor(character)) + '</span>';
    }
    return '<img class="battle-sprite-img ally" src="' + src + '" alt="">';
  }
  if (u.mtype === "rank") {
    return '<img class="battle-sprite-img rival" src="' + src + '" alt="">';
  }
  var faces = { weak: "[[eagle]]", medium: "[[bot]]", strong: "[[skull]]", boss: "[[dragon]]" };
  return '<span class="battle-monster">' + (faces[u.mtype] || "[[bot]]") + '</span>';
}
function battleUnitMarkup(u, playerSide) {
  var dead = Number(u.hp) <= 0;
  var selected = !playerSide && !dead && Number(u.idx) === Number(BATTLE_TARGET);
  var cls = 'battle-unit ' + (playerSide ? 'ally' : 'enemy') + (dead ? ' dead' : '') + (selected ? ' selected' : '');
  var unitSide = playerSide ? "ally" : "enemy";
  var unitId = playerSide ? u.char_id : u.idx;
  var unitData = ' data-side="' + unitSide + '" data-unit-id="' + esc(String(unitId)) + '"';
  var open = playerSide
    ? '<div class="' + cls + '"' + unitData + '>'
    : '<button type="button" class="' + cls + '"' + unitData + ' onclick="setBattleTarget(' + Number(u.idx) + ')" aria-pressed="' + (selected ? 'true' : 'false') + '"' + (dead || BATTLE_BUSY ? ' disabled' : '') + '>';
  var close = playerSide ? '</div>' : '</button>';
  var hp = Number(u.hp || 0), maxHp = Number(u.max_hp || 0);
  var armor = Number(u.armor || 0), maxArmor = Number(u.max_armor || 0);
  var actions = '';
  var sourceLine = '';
  if (!playerSide && BATTLE.mode === "rift") {
    sourceLine = '<small class="battle-unit-source">Глава ' + Number(u.source_chapter || 0) + ' · лок. ' + Number(u.source_loc || 0) +
      (u.source_theme ? ' · ' + esc(u.source_theme) : '') + '</small>';
  }
  if (playerSide) {
    var cid = String(u.char_id || "");
    var stance = STANCE[cid] || "attack";
    actions = '<div class="battle-actions">' +
      '<button type="button" class="battle-action' + (stance !== "defend" ? ' active' : '') + '" onclick="setStance(&quot;' + esc(cid) + '&quot;,&quot;attack&quot;)"' + (dead || BATTLE_BUSY ? ' disabled' : '') + ' aria-label="Атаковать">[[sword]] Атака</button>' +
      '<button type="button" class="battle-action' + (stance === "defend" ? ' active' : '') + '" onclick="setStance(&quot;' + esc(cid) + '&quot;,&quot;defend&quot;)"' + (dead || BATTLE_BUSY ? ' disabled' : '') + ' aria-label="Защищаться">[[shield]] Защита</button>' +
      '</div>';
  }
  return open +
    '<div class="battle-figure">' + battleUnitArt(u, playerSide) + (dead ? '<span class="battle-fallen">ПАЛ</span>' : '') + '</div>' +
    '<div class="battle-unit-info"><div class="battle-unit-name">' + esc(u.name) + (playerSide && u.level ? '<small>ур. ' + Number(u.level) + '</small>' : '') + '</div>' + sourceLine +
      battleMeter('hp', '[[heart]] HP', hp, maxHp) + battleMeter('armor', '[[shield]] БРОНЯ', armor, maxArmor) + actions +
    '</div>' + close;
}
function battleSideMarkup(units, playerSide) {
  var n = units.length;
  var sizeClass = n <= 3 ? 'n' + n : 'n-more';
  var title = playerSide ? 'ВАШ ОТРЯД' : (BATTLE.opponent ? 'СОПЕРНИК' : 'ПРОТИВНИКИ');
  var html = '<div class="battle-side ' + (playerSide ? 'player-side' : 'enemy-side') + '"><div class="battle-side-label">' + title + ' <b>' + n + '</b></div>' +
    '<div class="battle-units ' + sizeClass + '">';
  units.forEach(function (u) { html += battleUnitMarkup(u, playerSide); });
  return html + '</div></div>';
}
function renderBattle() {
  if (!BATTLE || BATTLE.over) { TAB = "map"; render(); return; }
  var s = BATTLE;
  var fighters = s.fighters || [], enemies = s.enemies || [];
  var aliveTarget = null;
  enemies.forEach(function (e) {
    if (aliveTarget === null && Number(e.hp) > 0) aliveTarget = Number(e.idx);
  });
  if (aliveTarget !== null && !enemies.some(function (e) { return Number(e.idx) === Number(BATTLE_TARGET) && Number(e.hp) > 0; })) {
    BATTLE_TARGET = aliveTarget;
  }
  var formation = fighters.length + 'v' + enemies.length;
  var formationClass = fighters.length <= 3 && enemies.length <= 3 ? 'form-' + formation : 'form-many';
  var title = s.mode === "rift"
    ? '[[rift]] Разлом ' + Number(s.rift_number || 1)
    : (s.opponent
      ? '[[trophy]] Ранкед · ' + esc(s.opponent) + (s.opponent_is_bot ? ' [[bot]]' : ' [[user]]')
      : '[[map]] Глава ' + Number(s.chapter) + ' · локация ' + Number(s.loc));
  var log = '';
  (s.log || []).slice(-8).forEach(function (line) { log += '<div>' + esc(line) + '</div>'; });
  screen.innerHTML = '<div class="battle-screen' + (BATTLE_BUSY ? ' resolving' : '') + '">' +
    '<div class="battle-heading"><div class="battle-title">' + title + '</div><div class="battle-round">РАУНД ' + Number(s.round || 1) + ' <i>·</i> ' + fighters.length + ' × ' + enemies.length + '</div></div>' +
    '<div class="battle-stage ' + formationClass + '" data-formation="' + formation + '">' +
      battleSideMarkup(fighters, true) + '<div class="battle-vs">[[sword]]</div>' + battleSideMarkup(enemies, false) +
      '<div class="battle-cutscene-layer" aria-hidden="true"></div>' +
    '</div>' +
    '<div class="battle-footer"><div class="battle-controls">' +
      '<button class="btn btn-play" id="battle-turn-btn" onclick="battleTurn()"' + (BATTLE_BUSY ? ' disabled' : '') + '>' + (BATTLE_BUSY ? '[[wait]] Ход…' : '[[sword]] Выполнить ход') + '</button>' +
      '<button class="btn small" onclick="abandonBattle()"' + (BATTLE_BUSY ? ' disabled' : '') + '>[[flag]] Сдаться</button></div>' +
      '<div class="battle-hint">Выбери цель справа и задай каждому бойцу атаку или защиту.</div>' +
      '<div class="battle-log">' + log + '</div></div></div>';
}
function setBattleTarget(idx) {
  if (BATTLE_BUSY) return;
  BATTLE_TARGET = Number(idx);
  renderBattle();
}
function setStance(cid, st) {
  if (BATTLE_BUSY) return;
  STANCE[cid] = st;
  renderBattle();
}
function battleEnd(r) {
  var win = BATTLE.win;
  var wasRanked = !!BATTLE.opponent;
  var wasRift = BATTLE.mode === "rift";
  var returnTab = wasRanked ? "ranked" : (wasRift ? "rifts" : "map");
  var returnLabel = wasRanked ? "[[trophy]] В ранкед" : (wasRift ? "[[rift]] К разломам" : "[[map]] К карте");
  if (r.state) { STATE = r.state; renderChip(); }
  var w = r.rewards || {};
  var parts = [];
  if (w.exp) parts.push("+" + fmt(w.exp) + " опыта");
  if (w.egez) parts.push("+" + fmt(w.egez) + " Э Gez");
  if (w.darkness) parts.push("+" + fmt(w.darkness) + " Тьмы");
  if (w.scroll) parts.push("[[scroll]] Свиток босса");
  if (w.scrolls) parts.push("[[scroll]] +" + fmt(w.scrolls) + " свитка прокачки");
  var log = "";
  (BATTLE.log || []).forEach(function (l) { log += "<div>" + esc(l) + "</div>"; });
  BATTLE = null;
  screen.innerHTML =
    '<div class="panel" style="text-align:center">' +
    '<h3>' + (win ? "[[trophy]] Победа!" : "[[skull]] Поражение") + '</h3>' +
    '<p class="muted">' + (parts.length ? parts.join(" · ") : (win ? "" : (wasRift ? "Разлом не засчитан. Можно изменить отряд и попробовать снова." : "Отряд пал. Усильте героев и попробуйте снова."))) + '</p>' +
    (r.levelups && r.levelups.length
      ? '<p style="color:var(--good);font-weight:700">[[spark]] Новый уровень: ' + esc(r.levelups.join(", ")) + '</p>' : "") +
    '<div class="log" style="text-align:left">' + log + '</div>' +
    '<button class="btn btn-play" style="margin-top:12px" onclick="TAB=\'' + returnTab + '\';render()">' + returnLabel + '</button>' +
    '<button class="btn" style="margin-top:8px" onclick="TAB=\'menu\';render()">[[moon]] В меню</button></div>';
}

async function abandonBattle() {
  if (!BATTLE || BATTLE_BUSY) return;
  if (BATTLE.opponent) {
    if (!confirm("Сдаться? Это поражение + бан 30 мин")) return;
    var r = await api("/api/battle/abandon", {});
    if (r.ok) { BATTLE = null; toast("[[skull]] Поражение. Бан 30 мин"); STATE = r.state || STATE; renderChip(); TAB = "ranked"; render(); return; }
    toast(r.error); return;
  }
  var wasRift = BATTLE.mode === "rift";
  var abandon = await api("/api/battle/abandon", {});
  if (!abandon.ok) { toast(abandon.error); return; }
  BATTLE = null;
  STATE = abandon.state || STATE;
  renderChip();
  TAB = wasRift ? "rifts" : "map";
  render();
}
async function battleTurn() {
  if (!BATTLE || BATTLE_BUSY) return;
  BATTLE_BUSY = true;
  var button = $("#battle-turn-btn");
  var shell = $(".battle-screen");
  if (button) { button.disabled = true; button.textContent = "[[wait]] Ход…"; }
  if (shell) shell.classList.add("resolving");
  var actions = [];
  (BATTLE.fighters || []).forEach(function (u) {
    if (u.hp > 0) actions.push({ char_id: u.char_id, type: STANCE[u.char_id] || "attack", target: BATTLE_TARGET });
  });
  var rerender = false;
  try {
    var r = await api("/api/battle/turn", { actions: actions });
    if (!r.ok) { toast(r.error); rerender = true; return; }
    var nextBattle = r.battle || r;
    try { await playBattleCutscenes(nextBattle.events || []); } catch (sceneError) { /* Анимация не должна отменять уже обработанный сервером ход. */ }
    BATTLE = nextBattle;
    if (TAB !== "battle") {
      if (BATTLE.over) { if (r.state) { STATE = r.state; renderChip(); } BATTLE = null; }
      return;
    }
    if (BATTLE.over) { BATTLE_BUSY = false; battleEnd(r); return; }
    rerender = true;
  } catch (e) {
    toast("Не удалось выполнить ход");
    rerender = true;
  } finally {
    BATTLE_BUSY = false;
    if (rerender && BATTLE && !BATTLE.over) renderBattle();
  }
}

/* ── Персонажи ── */
function fighterRarity(c) {
  return Math.max(1, Math.min(7, Number(c && c.rarity) || 1));
}
function fighterPortraitMarkup(c) {
  if (c && c.key === "death_whisper") {
    return '<img class="fighter-sprite" src="/app/img/battle/fighter.png?v=20261207a" alt="' + esc(c.name || "Боец") + '">';
  }
  return '<span class="fighter-emoji">' + esc(charFaceFor(c)) + '</span>';
}
function fighterCollectionProgress(chars) {
  var catalog = (META && Array.isArray(META.characters)) ? META.characters : [];
  var rosterKeys = {}, ownedKeys = {};
  catalog.forEach(function (c) { if (c && c.key) rosterKeys[c.key] = true; });
  chars.forEach(function (c) { if (c && c.key) ownedKeys[c.key] = true; });
  var starterKey = (META && META.start_character) || "";
  var keys = Object.keys(rosterKeys);
  var total = keys.length;
  var collected = 0;
  keys.forEach(function (key) { if (ownedKeys[key]) collected++; });
  // Стартовый боец — отдельная гарантированная позиция коллекции,
  // даже если его тип также есть в общем каталоге.
  if (starterKey) {
    total++;
    if (ownedKeys[starterKey]) collected++;
  }
  if (!total) {
    collected = Object.keys(ownedKeys).length || chars.length;
    total = collected;
  }
  return { collected: collected, total: total };
}
function fighterFilterOption(value, label, current) {
  return '<option value="' + esc(value) + '"' + (String(value) === String(current) ? ' selected' : '') + '>' + esc(label) + '</option>';
}
function renderChars() {
  var chars = (STATE && STATE.characters) || [];
  var team = (STATE && STATE.team) || [];
  var collectionProgress = fighterCollectionProgress(chars);
  if (!chars.length) {
    screen.innerHTML = '<div class="panel"><span class="fighter-eyebrow">СОБРАНО ' + collectionProgress.collected + ' / ' + collectionProgress.total + ' БОЙЦОВ</span><h3>[[mask]] Бойцы</h3><p class="muted">У тебя пока нет бойцов.</p></div>';
    return;
  }
  var selected = null;
  chars.forEach(function (c) { if (String(c.id) === String(CHAR_SELECTED_ID)) selected = c; });
  if (!selected) {
    chars.forEach(function (c) { if (!selected && team.indexOf(c.id) >= 0) selected = c; });
    if (!selected) selected = chars[0];
    CHAR_SELECTED_ID = selected.id;
  }

  var affinities = {};
  chars.forEach(function (c) { characterAffinities(c).forEach(function (aff) { affinities[aff] = true; }); });
  var affinityOptions = fighterFilterOption("all", "Все стихии", FIGHTER_FILTERS.affinity);
  Object.keys(affinities).sort().forEach(function (aff) { affinityOptions += fighterFilterOption(aff, aff, FIGHTER_FILTERS.affinity); });
  var rarityOptions = fighterFilterOption("all", "Любая редкость", FIGHTER_FILTERS.rarity);
  for (var rarityOption = 1; rarityOption <= 7; rarityOption++) {
    rarityOptions += fighterFilterOption(String(rarityOption), "Редкость " + rarityOption, FIGHTER_FILTERS.rarity);
  }
  var typeOptions = fighterFilterOption("all", "Любой тип", FIGHTER_FILTERS.type) +
    fighterFilterOption("phys", "Физический", FIGHTER_FILTERS.type) +
    fighterFilterOption("mag", "Магический", FIGHTER_FILTERS.type);
  var teamOptions = fighterFilterOption("all", "Все бойцы", FIGHTER_FILTERS.team) +
    fighterFilterOption("team", "В отряде", FIGHTER_FILTERS.team) +
    fighterFilterOption("bench", "Не в отряде", FIGHTER_FILTERS.team);

  var cards = "";
  chars.forEach(function (c) {
    var inTeam = team.indexOf(c.id) >= 0;
    var isSelected = String(c.id) === String(CHAR_SELECTED_ID);
    var rarity = fighterRarity(c);
    var lvl = Math.max(1, Math.min(20, Number(c.level) || 1));
    var affs = characterAffinities(c);
    var filterText = normalizeSearch([c.name, c.key, affs.join(" "), c.dmg_type === "mag" ? "магический" : "физический"].join(" "));
    cards += '<article class="fighter-card rarity-' + rarity + (isSelected ? ' selected' : '') + '" data-char-id="' + esc(c.id) + '" data-search="' + esc(filterText) + '" data-rarity="' + rarity + '" data-type="' + (c.dmg_type === "mag" ? "mag" : "phys") + '" data-team="' + (inTeam ? "team" : "bench") + '" data-affinities="' + esc(affs.join("|")) + '" tabindex="0" role="group" aria-label="' + esc(c.name) + '" onkeydown="fighterCardKey(event,&quot;' + esc(c.id) + '&quot;)" onclick="charDetail(&quot;' + esc(c.id) + '&quot;)">' +
      '<div class="fighter-card-ribbon"><span>РЕДКОСТЬ ' + rarity + '</span>' + (inTeam ? '<b>[[ok]] ОТРЯД</b>' : '') + '</div>' +
      '<div class="fighter-card-art">' + fighterPortraitMarkup(c) + '</div>' +
      '<div class="fighter-card-name">' + esc(c.name) + '</div>' +
      '<div class="fighter-card-power"><span>СИЛА</span><b>' + lvl + '</b></div>' +
      '<div class="fighter-mini-progress"><i style="width:' + Math.round(lvl * 5) + '%"></i></div>' +
      '<button type="button" class="fighter-card-team' + (inTeam ? ' in-team' : '') + '" onclick="toggleTeamCard(event,&quot;' + esc(c.id) + '&quot;)">' +
        (inTeam ? '[[ok]] В ОТРЯДЕ' : '+ В ОТРЯД') + '</button></article>';
  });
  screen.innerHTML = '<div class="fighter-hub">' +
    '<section class="panel fighter-collection"><div class="fighter-collection-head"><div><span class="fighter-eyebrow">СОБРАНО ' + collectionProgress.collected + ' / ' + collectionProgress.total + ' БОЙЦОВ</span><h3>[[mask]] Бойцы <small>' + chars.length + '</small></h3></div>' +
      '<div class="fighter-team-count"><span>ОТРЯД</span><b>' + team.length + ' / ' + (STATE.team_size || 1) + '</b></div></div>' +
      '<div class="fighter-filterbar">' +
        '<input id="fighter-search" type="search" value="' + esc(FIGHTER_FILTERS.query) + '" placeholder="⌕ Найти бойца…" aria-label="Поиск бойцов по имени, ключу или стихии" oninput="filterFighters()">' +
        '<div class="fighter-filter-selects">' +
          '<select id="fighter-filter-rarity" aria-label="Фильтр по редкости" onchange="filterFighters()">' + rarityOptions + '</select>' +
          '<select id="fighter-filter-type" aria-label="Фильтр по типу урона" onchange="filterFighters()">' + typeOptions + '</select>' +
          '<select id="fighter-filter-team" aria-label="Фильтр по отряду" onchange="filterFighters()">' + teamOptions + '</select>' +
          '<select id="fighter-filter-affinity" aria-label="Фильтр по стихии" onchange="filterFighters()">' + affinityOptions + '</select>' +
        '</div>' +
        '<div class="fighter-filter-meta"><span id="fighter-filter-count"></span><button type="button" class="fighter-filter-reset" onclick="resetFighterFilters()">Сбросить</button></div>' +
        '<div class="fighter-keyboard-hint">Стрелки — выбор · Enter — открыть</div>' +
      '</div>' +
      '<div class="fighter-grid" role="group" aria-label="Коллекция бойцов">' + cards + '</div>' +
      '<div id="fighter-no-results" class="fighter-no-results hidden">Никого не нашли. Измени поиск или фильтры.</div>' +
    '</section>' +
    '<section class="panel fighter-detail-panel" id="fighter-detail-panel"><div class="fighter-detail-loading">Выбери бойца</div></section>' +
    '</div>';
  var visibleCount = filterFighters(false);
  if (visibleCount) renderCharacterDetail(CHAR_SELECTED_ID);
}
function filterFighters(updateDetail) {
  var searchInput = $("#fighter-search");
  if (!searchInput) return 0;
  FIGHTER_FILTERS.query = searchInput.value || "";
  FIGHTER_FILTERS.rarity = $("#fighter-filter-rarity").value;
  FIGHTER_FILTERS.type = $("#fighter-filter-type").value;
  FIGHTER_FILTERS.team = $("#fighter-filter-team").value;
  FIGHTER_FILTERS.affinity = $("#fighter-filter-affinity").value;
  var query = normalizeSearch(FIGHTER_FILTERS.query);
  var cards = document.querySelectorAll(".fighter-card[data-char-id]");
  var visibleIds = [];
  var selectedVisible = false;
  cards.forEach(function (card) {
    var cardAffinities = (card.getAttribute("data-affinities") || "").split("|");
    var visible = (!query || normalizeSearch(card.getAttribute("data-search")).indexOf(query) >= 0) &&
      (FIGHTER_FILTERS.rarity === "all" || card.getAttribute("data-rarity") === FIGHTER_FILTERS.rarity) &&
      (FIGHTER_FILTERS.type === "all" || card.getAttribute("data-type") === FIGHTER_FILTERS.type) &&
      (FIGHTER_FILTERS.team === "all" || card.getAttribute("data-team") === FIGHTER_FILTERS.team) &&
      (FIGHTER_FILTERS.affinity === "all" || cardAffinities.indexOf(FIGHTER_FILTERS.affinity) >= 0);
    card.classList.toggle("hidden", !visible);
    card.setAttribute("aria-hidden", visible ? "false" : "true");
    if (visible) {
      visibleIds.push(card.getAttribute("data-char-id"));
      if (String(card.getAttribute("data-char-id")) === String(CHAR_SELECTED_ID)) selectedVisible = true;
    }
  });
  var count = $("#fighter-filter-count");
  if (count) count.textContent = visibleIds.length + " / " + cards.length + " бойцов";
  var empty = $("#fighter-no-results");
  var wasEmpty = !!(empty && !empty.classList.contains("hidden"));
  if (empty) empty.classList.toggle("hidden", visibleIds.length > 0);
  if (!visibleIds.length) {
    var detail = $("#fighter-detail-panel");
    if (detail) detail.innerHTML = '<div class="fighter-detail-loading fighter-filter-empty-state">Нет бойцов по выбранным фильтрам</div>';
    return 0;
  }
  if (!selectedVisible) {
    CHAR_SELECTED_ID = visibleIds[0];
    cards.forEach(function (card) { card.classList.toggle("selected", String(card.getAttribute("data-char-id")) === String(CHAR_SELECTED_ID)); });
    if (updateDetail !== false) renderCharacterDetail(CHAR_SELECTED_ID);
  } else if (updateDetail !== false && wasEmpty) {
    renderCharacterDetail(CHAR_SELECTED_ID);
  }
  return visibleIds.length;
}
function resetFighterFilters() {
  FIGHTER_FILTERS = { query: "", rarity: "all", type: "all", team: "all", affinity: "all" };
  if ($("#fighter-search")) $("#fighter-search").value = "";
  if ($("#fighter-filter-rarity")) $("#fighter-filter-rarity").value = "all";
  if ($("#fighter-filter-type")) $("#fighter-filter-type").value = "all";
  if ($("#fighter-filter-team")) $("#fighter-filter-team").value = "all";
  if ($("#fighter-filter-affinity")) $("#fighter-filter-affinity").value = "all";
  filterFighters();
}
function charDetail(cid) {
  CHAR_SELECTED_ID = String(cid || "");
  TAB = "chars";
  var cards = document.querySelectorAll(".fighter-card[data-char-id]");
  var found = false;
  cards.forEach(function (card) {
    var selected = String(card.getAttribute("data-char-id")) === CHAR_SELECTED_ID;
    card.classList.toggle("selected", selected);
    if (selected) found = true;
  });
  if (!found) { render(); return; }
  renderCharacterDetail(CHAR_SELECTED_ID);
}
function fighterCardKey(ev, cid) {
  if (!ev || ev.target !== ev.currentTarget) return;
  var cards = Array.prototype.slice.call(document.querySelectorAll(".fighter-card[data-char-id]:not(.hidden)"));
  if (!cards.length) return;
  if (ev.key === "Enter" || ev.key === " ") {
    ev.preventDefault();
    charDetail(cid);
    return;
  }
  var direction = (ev.key === "ArrowRight" || ev.key === "ArrowDown") ? 1 :
    ((ev.key === "ArrowLeft" || ev.key === "ArrowUp") ? -1 : 0);
  if (!direction && ev.key !== "Home" && ev.key !== "End") return;
  ev.preventDefault();
  var index = -1;
  cards.forEach(function (card, i) { if (String(card.getAttribute("data-char-id")) === String(cid)) index = i; });
  if (ev.key === "Home") index = 0;
  else if (ev.key === "End") index = cards.length - 1;
  else index = (index + direction + cards.length) % cards.length;
  var next = cards[index];
  if (!next) return;
  charDetail(next.getAttribute("data-char-id"));
  next.focus();
  if (next.scrollIntoView) {
    try { next.scrollIntoView({ block: "nearest" }); } catch (e) { try { next.scrollIntoView(); } catch (e2) {} }
  }
}
function toggleTeamCard(ev, cid) {
  if (ev && ev.stopPropagation) ev.stopPropagation();
  toggleTeam(cid);
}
async function renderCharacterDetail(cid) {
  var c = null;
  (STATE.characters || []).forEach(function (x) { if (String(x.id) === String(cid)) c = x; });
  var view = $("#fighter-detail-panel");
  if (!c || !view) return;
  var token = ++CHAR_DETAIL_TOKEN;
  view.innerHTML = '<div class="fighter-detail-loading">[[wait]] Загружаем бойца…</div>';
  var costResult = await api("/api/character/upgrade_cost", { char_id: cid });
  if (token !== CHAR_DETAIL_TOKEN || CHAR_SELECTED_ID !== cid) return;
  view = $("#fighter-detail-panel");
  if (!view) return;
  var cost = costResult.ok ? Number(costResult.cost || 0) : 0;
  var costText = costResult.ok ? fmt(cost) : "—";
  var atMaxLevel = Number(c.level || 1) >= 20;
  var atMaxEvo = Number(c.evo || 0) >= 5;
  var canEvolve = atMaxLevel && !atMaxEvo;
  var team = (STATE.team || []);
  var inTeam = team.indexOf(c.id) >= 0;
  var gear = c.gear || {}, wornG = 0;
  ["weapon","armor","gloves","amulet","off_weapon","off_armor"].forEach(function (slot) { if (gear[slot]) wornG++; });
  var artifacts = c.artifacts || [], artifactCount = 0;
  artifacts.forEach(function (item) { if (item) artifactCount++; });
  var bonus = c.bonus || [], bonusCount = 0;
  bonus.forEach(function (item) { if (item) bonusCount++; });
  var segs = "";
  for (var i = 1; i <= 10; i++) {
    var level = Number(c.level || 1);
    var cls = level >= i * 2 ? " full" : (level === i * 2 - 1 ? " half" : "");
    segs += '<span class="bs-seg' + cls + '"></span>';
  }
  var st = c.stats || {};
  var statData = [
    { cls: "hp", icon: "[[heart]]", label: "ЗДОРОВЬЕ", value: st.hp },
    { cls: "atk", icon: "[[sword]]", label: "СИЛА", value: st.str },
    { cls: "def", icon: "[[shield]]", label: "ЗАЩИТА", value: st.def },
    { cls: "agi", icon: "[[wind]]", label: "ЛОВКОСТЬ", value: st.agi },
    { cls: "wil", icon: "[[orb]]", label: "ВОЛЯ", value: st.will }
  ];
  var statsHtml = "";
  statData.forEach(function (stat) {
    statsHtml += '<div class="bs-stat ' + stat.cls + '"><i>' + stat.icon + '</i><div class="bs-stat-b"><b>' + stat.label + '</b><span>' + fmt(stat.value || 0) + '</span></div></div>';
  });
  var affinityHtml = "";
  (c.affinities || []).forEach(function (aff) { affinityHtml += '<span class="fighter-affinity">' + esc(aff) + '</span>'; });
  var description = c.desc || "Описание бойца появится здесь.";
  var rarity = fighterRarity(c);
  var primaryAction = "";
  if (atMaxEvo) {
    primaryAction = '<div class="fighter-max-evo">[[spark]] МАКСИМАЛЬНАЯ ЭВОЛЮЦИЯ</div>';
  } else if (canEvolve) {
    primaryAction = '<button class="btn btn-play fighter-upgrade" onclick="evolveChar(&quot;' + esc(c.id) + '&quot;)">[[spark]] ЭВОЛЮЦИЯ <small>' + costText + ' ТЬМЫ</small></button>';
  } else {
    primaryAction = '<button class="btn btn-play fighter-upgrade" onclick="upgradeChar(&quot;' + esc(c.id) + '&quot;)">[[up]] УЛУЧШИТЬ <small>' + costText + ' ТЬМЫ</small></button>';
  }
  view.innerHTML = '<div class="fighter-detail rarity-' + rarity + '">' +
    '<div class="fighter-detail-top"><div class="fighter-portrait">' + fighterPortraitMarkup(c) + '</div>' +
      '<div class="fighter-summary"><div class="fighter-detail-ribbon"><span>РЕДКОСТЬ ' + rarity + '</span>' + (inTeam ? '<b>[[ok]] В ОТРЯДЕ</b>' : '') + '</div>' +
        '<h2>' + esc(c.name) + '</h2><div class="fighter-affinities">' + affinityHtml + '</div>' +
        '<div class="bs-power"><span class="bs-lvl">' + Number(c.level || 1) + '</span><div class="bs-pbody"><div class="bs-prow"><b>СИЛА</b><span>' + (atMaxLevel ? 'МАКС. УРОВЕНЬ' : 'ур. ' + Number(c.level || 1) + ' / 20') + '</span></div><div class="bs-bar">' + segs + '</div></div></div>' +
        '<div class="fighter-type">' + (c.dmg_type === 'mag' ? '[[orb]] МАГИЧЕСКИЙ БОЕЦ' : '[[sword]] ФИЗИЧЕСКИЙ БОЕЦ') + ' · ЭВОЛЮЦИЯ ' + Number(c.evo || 0) + '/5</div>' +
      '</div></div>' +
    '<div class="fighter-stats">' + statsHtml + '</div>' +
    '<section class="fighter-description"><div class="fighter-description-title"><b>ОПИСАНИЕ БОЙЦА</b><span>' + esc((c.affinities || []).join(' · ')) + '</span></div><p>' + esc(description) + '</p></section>' +
    '<div class="bs-gears fighter-gear-row">' +
      '<div class="bs-chip g1"><i>[[bag]]</i><b>' + wornG + '/6</b></div>' +
      '<div class="bs-chip g2"><i>[[orb]]</i><b>' + artifactCount + '/' + Math.max(artifacts.length, 1) + '</b></div>' +
      '<div class="bs-chip g3"><i>[[spark]]</i><b>' + bonusCount + '/' + Math.max(bonus.length, 1) + '</b></div>' +
      '<div class="bs-chip g4"><i>[[spark]]</i><b>' + Number(c.evo || 0) + '/5</b></div>' +
    '</div>' +
    '<div class="fighter-detail-actions">' + primaryAction +
      '<button class="btn fighter-team-action' + (inTeam ? ' in-team' : '') + '" onclick="toggleTeam(&quot;' + esc(c.id) + '&quot;)">' + (inTeam ? '[[ok]] УБРАТЬ ИЗ ОТРЯДА' : '+ В ОТРЯД') + '</button>' +
      '<button class="btn fighter-gear-action" onclick="charGear(&quot;' + esc(c.id) + '&quot;)">[[bag]] СНАРЯЖЕНИЕ</button>' +
    '</div></div>';
}
async function upgradeChar(cid) {
  var r = await api("/api/character/upgrade", { char_id: cid });
  if (!r.ok) { toast(r.error); return; }
  await refresh();
  toast("[[up]] Уровень повышен!");
  charDetail(cid);
}
async function evolveChar(cid) {
  var r = await api("/api/character/evolve", { char_id: cid });
  if (!r.ok) { toast(r.error); return; }
  await refresh();
  toast("[[spark]] Эволюция!");
  charDetail(cid);
}
function charGear(cid) {
  var c = null;
  (STATE.characters || []).forEach(function (x) { if (x.id === cid) c = x; });
  if (!c) return;
  var slotNames = (META && META.slot_names) || {};
  var gear = c.gear || {};
  var worn = "";
  ["weapon","armor","gloves","amulet","off_weapon","off_armor"].forEach(function (slot) {
    var it = gear[slot];
    worn += '<div class="row"><span>' + esc(slotNames[slot] || slot) + '</span><span>' +
      (it ? esc(it.name) + ' <button class="btn small" onclick="unequipItem(\'' + cid + '\',\'' + slot + '\')">[[no]]</button>' : '<span class="muted">пусто</span>') + '</span></div>';
  });
  (c.artifacts || []).forEach(function (it, idx) {
    worn += '<div class="row"><span>Артефакт ' + (idx + 1) + '</span><span>' +
      (it ? esc(it.name) + ' <button class="btn small" onclick="unequipItem(\'' + cid + '\',\'artifact\',' + idx + ')">[[no]]</button>' : '<span class="muted">пусто</span>') + '</span></div>';
  });
  (c.bonus || []).forEach(function (it, idx) {
    worn += '<div class="row"><span>Бонус ' + (idx + 1) + '</span><span>' +
      (it ? esc(it.name) + ' <button class="btn small" onclick="unequipItem(\'' + cid + '\',\'bonus\',' + idx + ')">[[no]]</button>' : '<span class="muted">пусто</span>') + '</span></div>';
  });
  var inv = ((STATE.items) || []).map(function (it) {
    return '<div class="row"><span>' + esc(it.name) + ' <span class="tag">' + esc(slotNames[it.slot] || it.slot) + '</span></span>' +
      '<button class="btn small" onclick="equipItem(\'' + cid + '\',\'' + it.id + '\')">[[plus]] Надеть</button></div>';
  }).join("");
  openModal('<h3 style="margin-bottom:6px">[[bag]] ' + esc(c.name) + '</h3>' +
    '<p class="muted" style="margin-bottom:8px">Надето:</p>' + worn +
    '<p class="muted" style="margin:10px 0 4px">Склад:</p>' +
    (inv || '<p class="muted">Пусто — предметы выпадают в бою и из колод</p>') +
    '<button class="btn" style="margin-top:12px" onclick="closeModal()">Готово</button>');
}
async function equipItem(cid, iid) {
  var r = await api("/api/equip", { char_id: cid, item_id: iid });
  if (!r.ok) { toast(r.error); return; }
  toast("Надето");
  await refresh();
  charGear(cid);
}
async function unequipItem(cid, slot, idx) {
  var r = await api("/api/unequip", { char_id: cid, slot: slot, index: idx });
  if (!r.ok) { toast(r.error); return; }
  toast("Снято");
  await refresh();
  charGear(cid);
}

async function toggleTeam(id) {
  var team = (STATE.team || []).slice();
  var i = team.indexOf(id);
  if (i >= 0) {
    if (team.length <= 1) { toast("В отряде должен оставаться хотя бы один герой"); return; }
    team.splice(i, 1);
    toast("Герой убран из отряда");
  } else {
    if (team.length >= (STATE.team_size || 1)) {
      team.shift();
      toast("Отряд полон — заменён первый герой");
    } else {
      toast("Герой добавлен в отряд");
    }
    team.push(id);
  }
  var r = await api("/api/character/team", { char_ids: team });
  if (r.ok) { STATE.team = r.team || team; renderChars(); refresh(); }
  else toast(r.error);
}

/* ── Магазин ── */
async function renderShop() {
  var cost = (META && META.pack_cost) || 100;
  var free = STATE && !STATE.gacha_free_used;
  screen.innerHTML = '<div class="panel"><h3>[[bag]] Магазин</h3>' +
    '<div class="row"><span class="k">Колода героя</span><b>' + IC_EGEZ + " " + fmt(cost) + ' Э Gez</b></div>' +
    '<button class="btn btn-play" onclick="buyPack()" style="margin-top:10px">[[card]] ×1 — ' + fmt(cost) + '</button>' +
    '<div class="row" style="margin-top:14px"><span class="k">×10 колод</span><b>' + IC_EGEZ + " " + fmt(cost * 10) + ' Э Gez</b></div>' +
    '<button class="btn btn-play" onclick="buyPacksTimes(10)">[[gift]] ×10 — ' + fmt(cost * 10) + '</button>' +
    (free
      ? '<div class="row" style="margin-top:14px"><span class="k">[[gift]] Бесплатная колода</span><b>одна навсегда</b></div>' +
        '<button class="btn" style="margin-top:10px;background:linear-gradient(180deg,#15803d,#166534);border-color:#4ade80" onclick="buyPacksTimes(1,{free:true})">[[gift]] Открыть бесплатно</button>'
      : "") +
    '</div>';
}
function showPackRes(chars, dupInfo) {
  chars = (chars || []).filter(function (c) { return !!c; });
  if (dupInfo) toast("[[refresh]] Дубликаты: " + dupInfo);
  if (!chars.length) return;
  if (chars.length === 1) {
    var c = chars[0];
    openModal('<div class="card" style="margin:0">' +
      '<div class="face">' + (c.face || "[[card]]") + '</div>' +
      '<h3>' + esc(c.name) + '</h3>' +
      '<p class="muted">' + esc(c.aff || "") + " · " + esc(c.rarity || "") + ' редкость</p>' +
      '<div class="row"><span>[[spark]] ур. ' + (c.level || 1) + '</span><span>' + esc(c.rarity_name || "") + '</span></div>' +
      '<button class="btn btn-play" onclick="closeModal()">Забрать</button></div>');
  } else {
    var cards = chars.map(function (c) {
      return '<div class="card" style="margin:0;padding:10px"><div class="face">' + (c.face || "[[card]]") + '</div><h4>' + esc(c.name) + '</h4><p class="muted" style="font-size:11px">' + esc(c.rarity || "") + '</p></div>';
    }).join("");
    openModal('<h3 style="margin-bottom:10px">[[gift]] Выпали:</h3><div class="grid">' + cards + '</div><button class="btn btn-play" style="margin-top:10px" onclick="closeModal()">Забрать</button>');
  }
}
async function buyPack() {
  var r = await api("/api/gacha/open", { times: 1 });
  if (!r.ok) { toast(r.error); return; }
  STATE = r.state || STATE;
  renderChip(); renderShop();
  if (r.duplicate) { toast("[[refresh]] Дубликат: " + esc(r.name) + " → +" + fmt(r.egez_gain || 0) + " Э Gez"); return; }
  showPackRes([r.character]);
}
async function buyPacksTimes(times, opts) {
  opts = opts || {};
  var body = { times: times };
  if (opts.free) body.free = true;
  var r = await api("/api/gacha/open", body);
  if (!r.ok) { toast(r.error); return; }
  var chars = r.characters || [];
  if (!chars.length && r.character) chars = [r.character];
  var dupInfo = "";
  if (r.duplicates && r.duplicates.length) dupInfo = r.duplicates.length + " шт → +" + fmt(r.dup_egez || 0) + " Э Gez";
  STATE = r.state || STATE;
  renderChip(); renderShop();
  if (r.duplicate && !chars.length) { toast("[[refresh]] Дубликат: " + esc(r.name || "") + " → +" + fmt(r.egez_gain || 0) + " Э Gez"); renderShop(); return; }
  showPackRes(chars, dupInfo || null);
}

/* ── Мастерская: алхимия и склад ── */
async function renderBrewing() {
  var token = ++WORKSHOP_RENDER_TOKEN;
  var section = WORKSHOP_SECTION === "warehouse" ? "warehouse" : "alchemy";
  var r = section === "alchemy" ? await api("/api/brewing") : null;
  if (token !== WORKSHOP_RENDER_TOKEN || TAB !== "brew") return;
  var html = '<div class="panel workshop-panel"><div class="workshop-heading"><h3>[[tools]] Мастерская</h3><p class="muted">Алхимия и снаряжение в одном месте</p></div>' +
    '<div class="workshop-tabs" role="tablist" aria-label="Разделы мастерской">' +
      '<button type="button" role="tab" aria-selected="' + (section === "alchemy" ? "true" : "false") + '" class="btn workshop-tab' + (section === "alchemy" ? " on" : "") + '" onclick="setWorkshopSection(&quot;alchemy&quot;)">[[flask]] Алхимия</button>' +
      '<button type="button" role="tab" aria-selected="' + (section === "warehouse" ? "true" : "false") + '" class="btn workshop-tab' + (section === "warehouse" ? " on" : "") + '" onclick="setWorkshopSection(&quot;warehouse&quot;)">[[box]] Склад</button>' +
    '</div>' +
    (section === "alchemy" ? renderWorkshopAlchemy(r) : renderWorkshopWarehouse()) +
    '</div>';
  screen.innerHTML = html;
}
function setWorkshopSection(section) {
  WORKSHOP_SECTION = section === "warehouse" ? "warehouse" : "alchemy";
  renderBrewing();
}
function renderWorkshopAlchemy(r) {
  if (!r || !r.ok) return '<div class="workshop-section"><p class="muted">' + esc((r && r.error) || "Не удалось загрузить алхимию") + '</p></div>';
  var materials = r.materials || (STATE && STATE.materials) || {};
  var readyPotions = r.potions_ready || (STATE && STATE.potions) || {};
  var names = (META && Array.isArray(META.materials)) ? META.materials : Object.keys(materials);
  var materialCards = names.map(function (name) {
    return '<div class="workshop-material"><span class="workshop-material-icon">[[potion]]</span><span class="workshop-material-name">' + esc(name) + '</span><b>×' + fmt(materials[name] || 0) + '</b></div>';
  }).join("");
  var potionCards = "";
  (r.potions || []).forEach(function (p) {
    var count = Number(readyPotions[p.id] || 0);
    var canBrew = true;
    var recipe = "";
    Object.keys(p.materials || {}).forEach(function (name) {
      var need = Number(p.materials[name] || 0);
      var have = Number(materials[name] || 0);
      if (have < need) canBrew = false;
      recipe += '<span class="workshop-recipe-item' + (have >= need ? " ready" : " missing") + '">' + esc(name) + ' ' + have + '/' + need + '</span>';
    });
    potionCards += '<article class="workshop-potion"><div class="workshop-potion-head"><div><h4>' + esc(p.name) + '</h4><span class="workshop-potion-rarity">' + esc(p.rarity || "") + ' · ' + Number(p.minutes || 0) + ' мин</span></div><b class="workshop-potion-count">×' + count + '</b></div>' +
      '<p class="muted workshop-potion-desc">' + esc(p.desc || "") + '</p>' +
      '<div class="workshop-recipe">' + (recipe || '<span class="muted">Без ингредиентов</span>') + '</div>' +
      '<div class="workshop-potion-actions"><button class="btn small" onclick="brew(&quot;' + esc(p.id) + '&quot;)"' + (canBrew ? "" : " disabled") + '>[[flask]] Варить</button>' +
        (count > 0 ? '<button class="btn small" onclick="usePotion(&quot;' + esc(p.id) + '&quot;)">[[potion]] Использовать</button>' : "") + '</div></article>';
  });
  var now = Number(r.now || Math.floor(Date.now() / 1000));
  var potionNames = {};
  (r.potions || []).forEach(function (p) { potionNames[p.id] = p.name; });
  var brewCards = "";
  (r.brews || []).forEach(function (b) {
    var secondsLeft = Math.max(0, Number(b.ready_at || 0) - now);
    var ready = secondsLeft <= 0;
    var potion = (r.potions || []).filter(function (p) { return p.id === b.potion_id; })[0] || {};
    var duration = Math.max(1, Number(potion.minutes || 1) * 60);
    var progress = Math.max(0, Math.min(100, Math.round((duration - secondsLeft) / duration * 100)));
    brewCards += '<div class="workshop-brew"><div class="workshop-brew-line"><b>' + esc(potionNames[b.potion_id] || b.potion_id) + '</b><span>' +
      (ready ? '<button class="btn small" onclick="claimBrew(&quot;' + esc(b.id) + '&quot;)">[[ok]] Забрать</button>' : '[[wait]] ' + Math.ceil(secondsLeft / 60) + ' мин') + '</span></div>' +
      '<div class="workshop-progress"><i style="width:' + progress + '%"></i></div></div>';
  });
  return '<div class="workshop-section">' +
    '<section class="workshop-block"><div class="workshop-block-head"><div><h4>[[potion]] Ингредиенты</h4><p class="muted">Запас для приготовления зелий</p></div></div>' +
      '<div class="workshop-material-grid">' + (materialCards || '<p class="muted">Ингредиентов пока нет</p>') + '</div></section>' +
    '<section class="workshop-block"><div class="workshop-block-head"><div><h4>[[flask]] Рецепты</h4><p class="muted">Нужные компоненты показаны в каждой карточке</p></div></div>' +
      '<div class="workshop-potion-grid">' + (potionCards || '<p class="muted">Рецептов пока нет</p>') + '</div></section>' +
    '<section class="workshop-block"><div class="workshop-block-head"><div><h4>[[wait]] Варка</h4><p class="muted">Здесь появятся готовящиеся зелья</p></div></div>' +
      (brewCards || '<p class="workshop-empty">Активных варок нет.</p>') + '</section>' +
    '</div>';
}
function renderWorkshopWarehouse() {
  var items = ((STATE && STATE.items) || []).slice();
  var slotNames = (META && META.slot_names) || {};
  var statNames = { hp: "[[heart]] Здоровье", str: "[[sword]] Сила", dmg: "[[sword]] Урон", def: "[[shield]] Защита", agi: "[[wind]] Ловкость", will: "[[orb]] Воля" };
  items.sort(function (a, b) { return Number(b.rarity || 0) - Number(a.rarity || 0); });
  var cards = items.map(function (item) {
    var stats = "";
    Object.keys(statNames).forEach(function (key) {
      var value = Number(item[key] || 0);
      if (value) stats += '<span class="workshop-item-stat">' + statNames[key] + ' +' + fmt(value) + '</span>';
    });
    return '<article class="workshop-item"><div class="workshop-item-head"><div><h4>' + esc(item.name || "Предмет") + '</h4><span>' + esc(slotNames[item.slot] || item.slot || "Снаряжение") + '</span></div><b>[[spark]]' + Number(item.rarity || 1) + '</b></div>' +
      '<div class="workshop-item-stats">' + (stats || '<span class="muted">Без бонусных характеристик</span>') + '</div></article>';
  }).join("");
  return '<div class="workshop-section"><section class="workshop-block"><div class="workshop-block-head"><div><h4>[[box]] Склад</h4><p class="muted">Предметы, доступные для экипировки · ' + items.length + '</p></div></div>' +
    (items.length ? '<div class="workshop-item-grid">' + cards + '</div>' : '<div class="workshop-empty">Склад пуст. Снаряжение появится здесь после получения предметов.</div>') +
    '</section></div>';
}
async function brew(pid) { var r = await api("/api/brew/start", { potion_id: pid }); toast(r.ok ? "Варка началась" : r.error); refresh(); }
async function claimBrew(bid) { var r = await api("/api/brew/claim", { brew_id: bid }); toast(r.ok ? "Готово!" : r.error); refresh(); }
async function usePotion(pid) { var r = await api("/api/potion/use", { potion_id: pid }); toast(r.ok ? "Использовано" : r.error); refresh(); }

/* ── Профиль ── */
// Keep API values as the emoji identifiers accepted by /api/profile/customize;
// render their redesigned SVG counterparts in the Mini App.
var PROFILE_ICONS = ["🌒","🩸","🔥","🧊","🕳️","🌀","💀","✨","⚡","🌿","💎","⚙️","👑","🐉","🦂","🐺","🦅","🎯","🎲","🃏","🏆","⚔️"];
var PROFILE_ICON_MARKERS = ["moon","blood","fire","ice","void","rift","skull","spark","bolt","leaf","crystal","gear","crown","dragon","scorpion","wolf","eagle","target","dice","card","trophy","sword"];
function profileIconMarkup(icon) {
  var index = PROFILE_ICONS.indexOf(icon);
  return index >= 0 ? "[[" + PROFILE_ICON_MARKERS[index] + "]]" : (icon || "[[moon]]");
}
var PROFILE_FRAMES = [
  { key: "none",   name: "Без рамки",   cls: "" },
  { key: "bronze", name: "Бронза",      cls: "frame-bronze" },
  { key: "silver", name: "Серебро",     cls: "frame-silver" },
  { key: "gold",   name: "Золото",      cls: "frame-gold" },
  { key: "dark",   name: "Тьма",        cls: "frame-dark" },
  { key: "neon",   name: "Неон",        cls: "frame-neon" },
  { key: "fire",   name: "Пламя",       cls: "frame-fire" },
  { key: "frost",  name: "Лёд",         cls: "frame-frost" },
];
var PROFILE_TITLES = ["Новичок", "Воин Тьмы", "Искатель", "Разрушитель", "Повелитель", "Легенда Арены", "Мастер Клинка", "Хранитель Пустоты", "Чемпион", "Неуязвимый"];
var PROFILE_BACKGROUNDS = [
  { key: "default", name: "По умолчанию", cls: "" },
  { key: "space",   name: "Космос",       cls: "bg-space" },
  { key: "ember",   name: "Угли",         cls: "bg-ember" },
  { key: "abyss",   name: "Бездна",       cls: "bg-abyss" },
  { key: "royal",   name: "Королевский",  cls: "bg-royal" },
];

function renderProfile() {
  var prof = (STATE && STATE.profile) || { icon: "🌒", frame: "none", title: "Новичок", bg: "default" };
  var frameCls = "";
  PROFILE_FRAMES.forEach(function (f) { if (f.key === prof.frame) frameCls = f.cls; });
  var bgCls = "";
  PROFILE_BACKGROUNDS.forEach(function (b) { if (b.key === prof.bg) bgCls = b.cls; });
  var icons = "";
  PROFILE_ICONS.forEach(function (ic) {
    icons += '<button class="pf-icon' + (prof.icon === ic ? " on" : "") + '" onclick="profileSet(\'icon\',\'' + ic + '\')">' + profileIconMarkup(ic) + '</button>';
  });
  var frames = "";
  PROFILE_FRAMES.forEach(function (f) {
    frames += '<button class="btn small' + (prof.frame === f.key ? " on" : "") + '" onclick="profileSet(\'frame\',\'' + f.key + '\')">' + f.name + '</button>';
  });
  var titles = "";
  PROFILE_TITLES.forEach(function (t) {
    titles += '<button class="btn small' + (prof.title === t ? " on" : "") + '" onclick="profileSet(\'title\',\'' + t + '\')">' + t + '</button>';
  });
  var bgs = "";
  PROFILE_BACKGROUNDS.forEach(function (b) {
    bgs += '<button class="btn small' + (prof.bg === b.key ? " on" : "") + '" onclick="profileSet(\'bg\',\'' + b.key + '\')">' + b.name + '</button>';
  });
  var html = '<div class="panel profile-panel ' + bgCls + '"><div class="pf-head ' + frameCls + '"><div class="pf-face">' + profileIconMarkup(prof.icon) + '</div><div><h3>' + esc(STATE.name || "") + '</h3><p class="muted">' + prof.title + ' · [[spark]] ' + (STATE.level || 1) + '</p></div></div>' +
    '<div class="row"><span>Опыт</span><b>&nbsp;' + fmt(STATE.xp) + ' / ' + fmt(STATE.xp_need || 0) + '</b></div>' +
    '<div class="row"><span>Глава</span><b>&nbsp;' + (STATE.chapter || 1) + '</b></div>' +
    '<div class="row"><span>Свитки боссов</span><b>&nbsp;' + fmt(STATE.boss_scroll_claimed || 0) + '</b></div>' +
    '<div class="row"><span>' + IC_DARK + ' Тьма</span><b>' + fmt(STATE.darkness) + '</b></div>' +
    '<div class="row"><span>' + IC_EGEZ + ' Э Gez</span><b>' + fmt(STATE.egez) + '</b></div>' +
    '<div class="row"><span>Персонажей</span><b>&nbsp;' + (STATE.characters || []).length + '</b></div>' +
    '<p class="muted" style="margin-top:10px">Бонус опыта: ' + (STATE.exp_boost || 50) + '%</p>' +
    '<div class="pf-section"><b>Иконка</b><div class="pf-icons">' + icons + '</div></div>' +
    '<div class="pf-section"><b>Рамка</b><div class="pf-btns">' + frames + '</div></div>' +
    '<div class="pf-section"><b>Титул</b><div class="pf-btns">' + titles + '</div></div>' +
    '<div class="pf-section"><b>Фон</b><div class="pf-btns">' + bgs + '</div></div></div>';
  html += '<div class="panel"><h3>[[ticket]] Промокод</h3><div style="display:flex;gap:8px"><input id="promo-code" placeholder="КОД" style="flex:1;padding:10px;border-radius:10px;border:1px solid var(--line2);background:rgba(0,0,0,.3);color:var(--text);font:inherit"><button class="btn" onclick="redeemPromo()">Получить</button></div></div>';
  screen.innerHTML = html;
}
async function profileSet(key, value) {
  var body = {}; body[key] = value;
  var r = await api("/api/profile/customize", body);
  if (r.ok) { STATE = r.state || STATE; renderProfile(); } else toast(r.error);
}

async function redeemPromo() {
  var code = ($("#promo-code") ? $("#promo-code").value : "").trim().toUpperCase();
  if (!code) { toast("Введите код"); return; }
  var r = await api("/api/promo", { code: code });
  if (r.ok) { toast("[[gift]] Награда получена!"); STATE = r.state || STATE; renderChip(); renderProfile(); }
  else toast(r.error);
}

/* ── Админка ── */
var ADMIN_LIST = [];
async function renderAdmin() {
  if (!IS_ADMIN) { screen.innerHTML = '<div class="panel"><h3>[[no]] нет доступа</h3></div>'; return; }
  var r = await api("/api/admin/players");
  ADMIN_LIST = (r.ok && r.players) ? r.players : [];
  var opts = ADMIN_LIST.map(function (p) {
    return '<div class="dd-item" onclick="pickAdminPlayer(' + p.tg_id + ')">' + esc(p.name || p.tg_id) + ' <span class="muted">[[spark]]' + p.level + '</span></div>';
  }).join("");
  screen.innerHTML =
    '<div class="panel"><h3>[[tools]] Админка</h3>' +
      '<div style="display:flex;gap:10px;margin-bottom:10px">' +
        '<button class="btn small" onclick="toggleMaintenance()">' + (MAINT ? "Выключить техперерыв [[ok]]" : "Включить техперерыв [[tools]]") + '</button>' +
      '</div>' +
      '<div class="row"><span>Игрок</span><span class="dd"><b id="adm-pick" onclick="ddT(\'adm-pick-list\')">— выбрать —</b><div class="dd-list hidden" id="adm-pick-list">' + opts + '</div></span></div>' +
      '<div id="adm-detail" style="margin-top:10px"><p class="muted">Выберите игрока</p></div>' +
    '</div>' +
    '<div class="panel"><h3>[[ticket]] Промокоды</h3>' +
      '<div class="row"><span>Код</span><input id="pc-code" placeholder="КОД" style="width:120px;padding:8px;border-radius:8px;border:1px solid var(--line2);background:rgba(0,0,0,.3);color:var(--text);font:inherit"></div>' +
      '<div class="row"><span>Тьма</span><input id="pc-dark" type="number" value="0" style="width:90px;padding:8px;border-radius:8px;border:1px solid var(--line2);background:rgba(0,0,0,.3);color:var(--text);font:inherit"></div>' +
      '<div class="row"><span>Э Gez</span><input id="pc-egez" type="number" value="0" style="width:90px;padding:8px;border-radius:8px;border:1px solid var(--line2);background:rgba(0,0,0,.3);color:var(--text);font:inherit"></div>' +
      '<div class="row"><span>Свитки</span><input id="pc-scroll" type="number" value="0" style="width:90px;padding:8px;border-radius:8px;border:1px solid var(--line2);background:rgba(0,0,0,.3);color:var(--text);font:inherit"></div>' +
      '<div class="row"><span>Персонаж</span><button type="button" class="btn small admin-character-open" id="pc-char-btn" onclick="adminOpenPromoCharPicker()">' + esc(adminCharNameByKey(ADMIN_PROMO_CHAR) || "— выбрать —") + '</button></div>' +
      '<div class="row"><span>Активаций</span><input id="pc-uses" type="number" value="1" style="width:90px;padding:8px;border-radius:8px;border:1px solid var(--line2);background:rgba(0,0,0,.3);color:var(--text);font:inherit"></div>' +
      '<input type="hidden" id="pc-char" value="' + esc(ADMIN_PROMO_CHAR) + '">' +
      '<div style="display:flex;gap:10px;margin-top:10px"><button class="btn" onclick="createPromo()">Создать промокод</button><button class="btn small" onclick="delPromo()">Удалить промокод</button></div>' +
    '</div>' +
    '<div class="panel"><h3>[[horn]] Рассылка</h3>' +
      '<textarea id="bc-text" rows="3" style="width:100%;padding:10px;border-radius:10px;border:1px solid var(--line2);background:rgba(0,0,0,.3);color:var(--text);font:inherit" placeholder="Текст сообщения"></textarea>' +
      '<button class="btn" style="margin-top:8px" onclick="doBroadcast()">Отправить</button>' +
    '</div>';
}
function ddT(id) { var l = document.getElementById(id); if (l) l.classList.toggle("hidden"); }
function pickAdminPlayer(tgId) {
  document.getElementById("adm-pick").textContent = "…";
  for (var i = 0; i < ADMIN_LIST.length; i++) {
    if (ADMIN_LIST[i].tg_id === tgId) {
      var p = ADMIN_LIST[i];
      document.getElementById("adm-pick").textContent = (p.name || p.tg_id);
      document.getElementById("adm-pick-list").classList.add("hidden");
      renderAdminDetail(p);
      return;
    }
  }
}
function renderAdminDetail(p) {
  document.getElementById("adm-detail").innerHTML =
    '<div class="row"><span>Ник</span><b>' + esc(p.name || "") + '</b></div>' +
    '<div class="row"><span>TG ID</span><b>' + p.tg_id + '</b></div>' +
    '<div class="row"><span>Уровень</span><b>[[spark]] ' + p.level + '</b></div>' +
    '<div class="row"><span>Тьма</span><b>' + fmt(p.darkness || 0) + '</b></div>' +
    '<div class="row"><span>Э Gez</span><b>' + fmt(p.egez || 0) + '</b></div>' +
    '<div class="row"><span>Свитки</span><b>' + fmt(p.scrolls || 0) + '</b></div>' +
    '<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(130px,1fr));gap:8px;margin-top:10px">' +
      '<button class="btn small" onclick="adminGiveField(' + p.tg_id + ',\'darkness\')">' + IC_DARK + ' Тьма</button>' +
      '<button class="btn small" onclick="adminGiveField(' + p.tg_id + ',\'egez\')">' + IC_EGEZ + ' Э Gez</button>' +
      '<button class="btn small" onclick="adminGiveField(' + p.tg_id + ',\'scrolls\')">[[scroll]] Свитки</button>' +
      '<button class="btn small" onclick="adminGiveField(' + p.tg_id + ',\'exp\')">[[spark]] Опыт</button>' +
      '<button class="btn small" onclick="adminGiveChar(' + p.tg_id + ')">[[card]] Персонаж</button>' +
      '<button class="btn small" onclick="adminReset(' + p.tg_id + ')" style="color:var(--bad)">[[refresh]] Сбросить</button>' +
    '</div>';
}
async function adminGive(tgId, field, val) {
  var body = { tg_id: tgId };
  body[field] = val;
  var r = await api("/api/admin/give", body);
  toast(r.ok ? "Выдано" : r.error);
  if (r.ok) renderAdmin();
}
function openModal(html, extraClass) {
  var box = $("#modal-box");
  box.className = "m-box" + (extraClass ? " " + extraClass : "");
  box.innerHTML = '<button class="m-close" onclick="closeModal()" aria-label="Закрыть">[[no]]</button>' + html;
  $("#modal").classList.remove("hidden");
}
function closeModal() {
  $("#modal").classList.add("hidden");
  if ($("#modal-box")) $("#modal-box").className = "m-box";
  ADMIN_CHAR_PICKER = null;
}
function adminGiveField(tgId, field) {
  var labels = { darkness: "Тьму", egez: "Э Gez", scrolls: "Свитков", exp: "опыта" };
  openModal(
    '<h3 style="margin-bottom:8px">Выдать: ' + (labels[field] || field) + '</h3>' +
    '<input id="ag-val" type="number" value="0" min="0">' +
    '<div style="display:flex;gap:8px;margin-top:12px">' +
      '<button class="btn" onclick="adminDoGive(' + tgId + ',\'' + field + '\')">Выдать</button>' +
      '<button class="btn small" onclick="closeModal()">Отмена</button>' +
    '</div>');
}
async function adminDoGive(tgId, field) {
  var v = parseInt($("#ag-val").value || "0", 10) || 0;
  closeModal();
  adminGive(tgId, field, v);
}
function adminCharNameByKey(key) {
  var items = (META && Array.isArray(META.characters)) ? META.characters : [];
  for (var i = 0; i < items.length; i++) if (String(items[i].key) === String(key)) return items[i].name || items[i].key;
  return "";
}
function adminOpenPromoCharPicker() {
  var hidden = $("#pc-char");
  openAdminCharPicker("promo", 0, ADMIN_PROMO_CHAR || (hidden ? hidden.value : ""));
}
function adminGiveChar(tgId) {
  openAdminCharPicker("give", tgId, "");
}
function openAdminCharPicker(mode, tgId, selectedKey) {
  var items = (META && Array.isArray(META.characters)) ? META.characters.slice() : [];
  if (!items.length) { toast("Список персонажей пуст"); return; }
  var startIndex = 0;
  items.forEach(function (item, i) { if (String(item.key) === String(selectedKey)) startIndex = i; });
  ADMIN_CHAR_PICKER = { mode: mode, tgId: tgId, items: items, filtered: items.slice(), index: startIndex, dragX: null, direction: 0 };
  var rarityOptions = '<option value="all">Любая редкость</option>';
  for (var rarity = 1; rarity <= 7; rarity++) rarityOptions += '<option value="' + rarity + '">Редкость ' + rarity + '</option>';
  var title = mode === "promo" ? "Выбрать персонажа для промокода" : "Выдать персонажа";
  openModal(
    '<div class="admin-char-picker" onkeydown="adminCharPickerKey(event)">' +
      '<h3>' + title + '</h3>' +
      '<p class="muted admin-char-picker-intro">Введи имя или листай карточки стрелками, свайпом либо колесом.</p>' +
      '<div class="admin-char-picker-tools">' +
        '<input id="admin-char-search" type="search" placeholder="Поиск по имени или ключу…" aria-label="Поиск персонажа" oninput="adminCharPickerFilter()">' +
        '<select id="admin-char-rarity" aria-label="Фильтр по редкости" onchange="adminCharPickerFilter()">' + rarityOptions + '</select>' +
      '</div>' +
      '<div class="admin-char-picker-controls">' +
        '<button type="button" class="btn admin-char-picker-arrow" onclick="adminCharPickerMove(-1)" aria-label="Предыдущий персонаж">‹</button>' +
        '<div class="admin-char-picker-card" id="admin-char-picker-card" tabindex="0" role="group" aria-label="Карточка персонажа" onpointerdown="adminCharPickerPointerDown(event)" onpointerup="adminCharPickerPointerUp(event)" onwheel="adminCharPickerWheel(event)">' +
          '<div id="admin-char-picker-current"></div>' +
        '</div>' +
        '<button type="button" class="btn admin-char-picker-arrow" onclick="adminCharPickerMove(1)" aria-label="Следующий персонаж">›</button>' +
      '</div>' +
      '<div class="admin-char-picker-position" id="admin-char-picker-position"></div>' +
      '<div class="admin-char-picker-hint">Клавиши ↑ / ↓ или ← / → · Enter — выбрать</div>' +
      '<div class="admin-char-picker-footer"><button type="button" class="btn small" onclick="closeModal()">Отмена</button><button type="button" class="btn btn-play" id="admin-char-picker-confirm" onclick="adminCharPickerConfirm()">Выбрать</button></div>' +
    '</div>',
    "admin-char-picker-modal"
  );
  adminCharPickerDraw();
  setTimeout(function () { var input = $("#admin-char-search"); if (input) input.focus(); }, 0);
}
function adminCharPickerDraw() {
  var state = ADMIN_CHAR_PICKER;
  if (!state) return;
  var current = $("#admin-char-picker-current");
  var card = $("#admin-char-picker-card");
  var position = $("#admin-char-picker-position");
  var buttons = document.querySelectorAll(".admin-char-picker-arrow");
  var confirm = $("#admin-char-picker-confirm");
  if (!state.filtered.length) {
    if (current) current.innerHTML = '<div class="admin-char-picker-empty">Ничего не найдено.<br>Измени поиск или редкость.</div>';
    if (position) position.textContent = "0 / 0";
    if (buttons.length) buttons.forEach(function (button) { button.disabled = true; });
    if (confirm) confirm.disabled = true;
    return;
  }
  state.index = Math.max(0, Math.min(state.index, state.filtered.length - 1));
  var character = state.filtered[state.index];
  var affs = characterAffinities(character);
  if (card) card.classList.remove("spin-next", "spin-prev");
  if (current) current.innerHTML = '<div class="admin-char-picker-art">' + fighterPortraitMarkup(character) + '</div>' +
    '<div class="admin-char-picker-name">' + esc(character.name || character.key) + '</div>' +
    '<div class="admin-char-picker-meta">Редкость ' + fighterRarity(character) + (affs.length ? ' · ' + esc(affs.join(" · ")) : "") + '</div>' +
    '<div class="admin-char-picker-key">' + esc(character.key || "") + '</div>';
  if (card && state.direction) {
    void card.offsetWidth;
    card.classList.add(state.direction > 0 ? "spin-next" : "spin-prev");
  }
  state.direction = 0;
  if (position) position.textContent = (state.index + 1) + " / " + state.filtered.length;
  if (buttons.length) buttons.forEach(function (button) { button.disabled = state.filtered.length < 2; });
  if (confirm) confirm.disabled = false;
}
function adminCharPickerFilter() {
  var state = ADMIN_CHAR_PICKER;
  if (!state) return;
  var input = $("#admin-char-search");
  var rarity = $("#admin-char-rarity");
  var query = normalizeSearch(input ? input.value : "");
  var rarityFilter = rarity ? rarity.value : "all";
  var previous = state.filtered[state.index];
  state.filtered = state.items.filter(function (character) {
    var text = normalizeSearch([character.name, character.key, character.aff].join(" "));
    return (!query || text.indexOf(query) >= 0) && (rarityFilter === "all" || String(fighterRarity(character)) === rarityFilter);
  });
  var newIndex = 0;
  if (previous) state.filtered.forEach(function (character, i) { if (character.key === previous.key) newIndex = i; });
  state.index = newIndex;
  state.direction = 0;
  adminCharPickerDraw();
}
function adminCharPickerMove(direction) {
  var state = ADMIN_CHAR_PICKER;
  if (!state || !state.filtered.length) return;
  state.direction = direction >= 0 ? 1 : -1;
  state.index = (state.index + direction + state.filtered.length) % state.filtered.length;
  adminCharPickerDraw();
}
function adminCharPickerKey(ev) {
  if (!ev || !ADMIN_CHAR_PICKER) return;
  if (ev.key === "Escape") { ev.preventDefault(); closeModal(); return; }
  var target = ev.target || {};
  if (target.tagName === "BUTTON" || target.tagName === "SELECT") return;
  if (target.id === "admin-char-search" && (ev.key === "ArrowLeft" || ev.key === "ArrowRight" || ev.key === " ")) return;
  if (target.id === "admin-char-search" && (ev.key === "Home" || ev.key === "End")) return;
  if (ev.key === "ArrowDown" || ev.key === "ArrowRight") { ev.preventDefault(); adminCharPickerMove(1); }
  else if (ev.key === "ArrowUp" || ev.key === "ArrowLeft") { ev.preventDefault(); adminCharPickerMove(-1); }
  else if (ev.key === "Home" || ev.key === "End") {
    ev.preventDefault();
    ADMIN_CHAR_PICKER.index = ev.key === "Home" ? 0 : ADMIN_CHAR_PICKER.filtered.length - 1;
    ADMIN_CHAR_PICKER.direction = 0;
    adminCharPickerDraw();
  }
  else if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); adminCharPickerConfirm(); }
}
function adminCharPickerPointerDown(ev) {
  if (ADMIN_CHAR_PICKER && ev) ADMIN_CHAR_PICKER.dragX = ev.clientX;
}
function adminCharPickerPointerUp(ev) {
  if (!ADMIN_CHAR_PICKER || !ev || ADMIN_CHAR_PICKER.dragX === null) return;
  var delta = ev.clientX - ADMIN_CHAR_PICKER.dragX;
  ADMIN_CHAR_PICKER.dragX = null;
  if (Math.abs(delta) > 35) adminCharPickerMove(delta < 0 ? 1 : -1);
}
function adminCharPickerWheel(ev) {
  if (!ev || !ADMIN_CHAR_PICKER || !ADMIN_CHAR_PICKER.filtered.length) return;
  if (ev.deltaY) { ev.preventDefault(); adminCharPickerMove(ev.deltaY > 0 ? 1 : -1); }
}
function adminCharPickerConfirm() {
  var state = ADMIN_CHAR_PICKER;
  if (!state || !state.filtered.length) return;
  var selected = state.filtered[state.index];
  if (state.mode === "promo") {
    ADMIN_PROMO_CHAR = selected.key;
    var hidden = $("#pc-char");
    var button = $("#pc-char-btn");
    if (hidden) hidden.value = selected.key;
    if (button) button.textContent = selected.name || selected.key;
    closeModal();
    return;
  }
  adminPickGiveChar(state.tgId, selected.key, selected.name || selected.key);
}
async function adminPickGiveChar(tgId, key, name) {
  closeModal();
  var r = await api("/api/admin/give", { tg_id: tgId, character: key });
  toast(r.ok ? "Выдано: " + name : r.error);
  if (r.ok) renderAdmin();
}
async function adminReset(tgId) {
  if (!confirm("Полностью сбросить прогресс игрока?")) return;
  var r = await api("/api/admin/reset", { tg_id: tgId });
  toast(r.ok ? "Сброшено" : r.error);
  if (r.ok) renderAdmin();
}
async function toggleMaintenance() {
  var target = !MAINT;
  var r = await api("/api/admin/maintenance", { on: target });
  if (r.ok) { MAINT = !!r.maintenance; toast(MAINT ? "[[tools]] Тех перерыв включён" : "[[ok]] Тех перерыв выключен"); renderAdmin(); }
  else toast(r.error);
}
async function createPromo() {
  var code = (document.getElementById("pc-code").value || "").trim().toUpperCase();
  if (!code) { toast("Введите код"); return; }
  var r = await api("/api/admin/promo/create", {
    code: code,
    darkness: parseInt(document.getElementById("pc-dark").value || "0", 10) || 0,
    egez: parseInt(document.getElementById("pc-egez").value || "0", 10) || 0,
    scrolls: parseInt(document.getElementById("pc-scroll").value || "0", 10) || 0,
    character: document.getElementById("pc-char").value || "",
    max_uses: parseInt(document.getElementById("pc-uses").value || "1", 10) || 1,
  });
  toast(r.ok ? "Промокод '" + code + "' создан" : r.error);
}
async function delPromo() {
  var code = (document.getElementById("pc-code").value || "").trim().toUpperCase();
  if (!code) { toast("Введите код"); return; }
  var r = await api("/api/admin/promo/delete", { code: code });
  toast(r.ok ? "Промокод удалён" : r.error);
}
async function doBroadcast() {
  var text = (document.getElementById("bc-text").value || "").trim();
  if (!text) { toast("Введите текст"); return; }
  if (!confirm("Отправить всем игрокам?")) return;
  var r = await api("/api/admin/broadcast", { text: text });
  toast(r.ok ? "Отправлено " + (r.sent || 0) : r.error);
}

/* ── Экраны сервиса ── */
function renderMaintenance() {
  screen.innerHTML = '<div class="center-screen"><div class="panel reg-panel"><h3>[[tools]] Тех перерыв</h3><p class="muted">Игра временно недоступна. Загляните позже!</p></div></div>';
}
function showRegister() {
  screen.innerHTML = '<div class="center-screen"><div class="panel reg-panel"><h3>[[sword]] Придумай ник</h3><p class="muted">Его увидят другие игроки. Выбирается один раз.</p>' +
    '<input id="reg-name" maxlength="16" placeholder="Ник"><button class="btn btn-play" style="width:100%" onclick="doRegister()">Создать</button></div></div>';
}
async function doRegister() {
  var name = ($("#reg-name") ? $("#reg-name").value : "").trim();
  var r = await api("/api/register", { name: name });
  if (r.ok) { STATE = r.state; toast("Добро пожаловать, " + name + "!"); renderChip(); TAB = "menu"; render(); }
  else toast(r.error);
}

/* ── Движок вкладок ── */
function goBack() { TAB = "menu"; render(); }
if (tg && tg.BackButton) {
  try { tg.BackButton.onClick(function () { goBack(); }); } catch (e) {}
}
function setTgBack() {
  if (!tg || !tg.BackButton) return;
  try {
    if (TAB === "menu") tg.BackButton.hide(); else tg.BackButton.show();
  } catch (e) {}
}
function adaptScreen() {
  var h = window.innerHeight || 800;
  document.body.classList.toggle("tiny", h < 480);
  document.body.classList.toggle("small", h >= 480 && h < 620);
}
window.addEventListener("resize", adaptScreen);
window.addEventListener("orientationchange", function () { setTimeout(adaptScreen, 200); });

function render() {
  if (!STATE) return;
  adaptScreen();
  tryFullscreen();
  setTgBack();
  if (MAINT && !IS_ADMIN) { renderMaintenance(); return; }
  if (!STATE.registered) { showRegister(); return; }
  if (TAB === "menu") renderMap();
  else if (TAB === "map") renderMapGrid();
  else if (TAB === "rifts") renderRifts();
  else if (TAB === "battle") renderBattle();
  else if (TAB === "ranked") renderRanked();
  else if (TAB === "chars") renderChars();
  else if (TAB === "shop") renderShop();
  else if (TAB === "brew") renderBrewing();
  else if (TAB === "profile") renderProfile();
  else if (TAB === "admin") renderAdmin();
}
function refresh() {
  return api("/api/state").then(function (r) {
    if (r.ok) { STATE = r.state; renderChip(); render(); }
    return r;
  });
}

/* ── Отладка ошибок на экране ── */
window.addEventListener("error", function (e) {
  var s = $("#screen");
  if (s) {
    s.innerHTML = '<div class="panel"><h3>[[alert]] Ошибка: ' + esc((e && e.message) || "JS error") + '</h3>' +
      '<p class="muted">' + esc((e && e.filename) || "") + ':' + esc((e && e.lineno) || "") + '</p>' +
      '<button class="btn" style="margin-top:10px" onclick="location.reload()">[[refresh]] Обновить</button></div>';
  }
});

/* ── Старт ── */
(function boot() {
  adaptScreen();
  tryFullscreen();
  var timeout = setTimeout(function () {
    if (!STATE) screen.innerHTML = '<div class="panel" style="margin-top:30px;text-align:center"><h3>[[alert]] Долгая загрузка</h3><p class="muted">Сервер не ответил. Обновите страницу.</p><button class="btn" onclick="location.reload()">[[refresh]] Обновить</button></div>';
  }, 10000);
  Promise.all([
    fetch("/api/meta").then(function (r) { return r.json(); }),
    api("/api/auth"),
  ]).then(function (res) {
    clearTimeout(timeout);
    META = res[0];
    var a = res[1];
    if (a.ok) {
      STATE = a.state;
      MAINT = !!a.maintenance;
      IS_ADMIN = !!a.admin;
      renderChip();
      if (IS_ADMIN) { var b = $("#m-admin"); if (b) b.classList.remove("hidden"); }
      render();
    } else {
      screen.innerHTML = '<div class="panel"><h3>[[no]] Не удалось авторизоваться</h3><p class="muted">' + esc(a.error || "") + '. Откройте мини-апп кнопкой из бота.</p></div>';
    }
  }).catch(function (e) {
    clearTimeout(timeout);
    screen.innerHTML = '<div class="panel"><h3>[[alert]] Нет связи с сервером</h3><p class="muted">' + esc(e.message) + '</p><button class="btn" onclick="location.reload()">[[refresh]] Обновить</button></div>';
  });
})();
