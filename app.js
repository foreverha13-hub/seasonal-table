/* =========================================================================
   건강·제철 밥상 — 앱 로직 (바닐라 JS, 외부 의존성 0)
   localStorage 키: seasonal_table_v1
   ========================================================================= */
(function () {
  'use strict';

  const D = window.SEASONAL_DATA;
  const LS_KEY = 'seasonal_table_v1';

  const RECIPE = Object.create(null);
  D.RECIPES.forEach(function (r) { RECIPE[r.id] = r; });
  const STYLE_BY_KEY = Object.create(null);
  D.STYLES.forEach(function (s) { STYLE_BY_KEY[s.key] = s; });
  const DAYS_FULL = D.DAYS.map(function (d) { return d + '요일'; });

  const $ = function (sel, root) { return (root || document).querySelector(sel); };
  const $$ = function (sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); };

  function esc(s) {
    return String(s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function roundQty(n) { return Math.round(n * 100) / 100; }
  function fmtNum(n) {
    const r = Math.round(n * 100) / 100;
    return String(r);
  }
  function fmtAmount(qty, unit) {
    let q = qty, u = unit;
    if (u === 'g' && q >= 1000) { q = q / 1000; u = 'kg'; }
    else if (u === 'ml' && q >= 1000) { q = q / 1000; u = 'L'; }
    return fmtNum(q) + ' ' + u;
  }

  /* ------------------------------ toast ------------------------------ */
  let toastTimer = null;
  function toast(msg) {
    const el = $('#toast');
    if (!el) return;
    el.textContent = msg;
    el.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { el.classList.remove('show'); }, 2400);
  }

  /* ------------------------------ state ------------------------------ */
  let state = null;
  let modalRecipeId = null;
  let lastFocus = null;

  function validWeek(w) {
    if (!Array.isArray(w) || w.length !== 21) return false;
    return w.every(function (m) {
      return m && RECIPE[m.soup] && RECIPE[m.side] && typeof m.grain === 'string';
    });
  }
  function validShopItem(x) {
    return x && typeof x.name === 'string' && x.name && isFinite(x.qty) && x.qty > 0 &&
      typeof x.unit === 'string' && D.CAT_ORDER.indexOf(x.cat) >= 0;
  }

  function loadState() {
    let raw = null;
    try { raw = JSON.parse(localStorage.getItem(LS_KEY) || 'null'); } catch (e) { raw = null; }
    const s = {
      v: 1, season: 'winter', servings: 2, style: 'all', bigText: false,
      week: null, favorites: [], shop: [],
      filter: { season: 'all', tag: 'all', q: '' }
    };
    if (raw && typeof raw === 'object') {
      if (D.SEASON_ORDER.indexOf(raw.season) >= 0) s.season = raw.season;
      if (D.SERVINGS.indexOf(raw.servings) >= 0) s.servings = raw.servings;
      if (raw.style && STYLE_BY_KEY[raw.style]) s.style = raw.style;
      s.bigText = !!raw.bigText;
      if (Array.isArray(raw.favorites)) s.favorites = raw.favorites.filter(function (id) { return !!RECIPE[id]; });
      if (Array.isArray(raw.shop)) {
        s.shop = raw.shop.filter(validShopItem).map(function (x) {
          return { name: x.name, qty: Number(x.qty), unit: x.unit, cat: x.cat, checked: !!x.checked };
        });
      }
      if (validWeek(raw.week)) {
        s.week = raw.week.map(function (m) { return { soup: m.soup, side: m.side, grain: m.grain }; });
      }
      if (raw.filter && typeof raw.filter === 'object') {
        if (raw.filter.season === 'all' || D.SEASON_ORDER.indexOf(raw.filter.season) >= 0) s.filter.season = raw.filter.season;
        if (raw.filter.tag === 'all' || D.TAG_ORDER.indexOf(raw.filter.tag) >= 0) s.filter.tag = raw.filter.tag;
        if (typeof raw.filter.q === 'string') s.filter.q = raw.filter.q;
      }
    }
    if (!s.week) s.week = makeWeek(s.season, s.style);
    return s;
  }
  function saveState() {
    try { localStorage.setItem(LS_KEY, JSON.stringify(state)); } catch (e) { /* 저장소가 막혀도 앱은 동작 */ }
  }

  /* --------------------------- 주간 식단 로직 --------------------------- */
  function poolFor(season, style) {
    const S = D.SEASONS[season];
    const pool = [];
    S.soups.forEach(function (sid) {
      S.sides.forEach(function (did) {
        const a = RECIPE[sid], b = RECIPE[did];
        if (style !== 'all' && (a.tags.indexOf(style) < 0 || b.tags.indexOf(style) < 0)) return;
        pool.push({ soup: sid, side: did });
      });
    });
    return pool;
  }
  function shuffle(arr) {
    for (let i = arr.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      const t = arr[i]; arr[i] = arr[j]; arr[j] = t;
    }
    return arr;
  }
  function makeWeek(season, style) {
    const pool = poolFor(season, style);
    const week = [];
    let order = shuffle(pool.slice()), k = 0;
    for (let i = 0; i < 21; i++) {
      if (k >= order.length) { order = shuffle(pool.slice()); k = 0; }
      const p = order[k++];
      const slot = D.SLOTS[i % 3].key;
      const gs = D.SLOT_GRAINS[slot];
      week.push({ soup: p.soup, side: p.side, grain: gs[Math.floor(Math.random() * gs.length)] });
    }
    return week;
  }
  function weekKey(w) {
    return w.map(function (m) { return m.soup + '|' + m.side + '|' + m.grain; }).join(',');
  }
  function menuTags(m) {
    const a = RECIPE[m.soup], b = RECIPE[m.side];
    return D.TAG_ORDER.filter(function (t) { return a.tags.indexOf(t) >= 0 && b.tags.indexOf(t) >= 0; });
  }
  function mealMinutes(m) {
    return Math.max(RECIPE[m.soup].time, RECIPE[m.side].time);
  }

  /* ----------------------------- 장보기 로직 ----------------------------- */
  function convertQty(qty, from, to) {
    if (from === to) return qty;
    if (from === '작은술' && to === '큰술') return qty / 3;
    if (from === '큰술' && to === '작은술') return qty * 3;
    return null;
  }
  function addShop(name, qty, unit, cat, force) {
    if (!force && name === '물') return 'skip';
    if (!isFinite(qty) || qty <= 0) return 'skip';
    const ex = state.shop.find(function (x) { return x.name === name; });
    if (ex) {
      // 단위 정리: 작은술로 먼저 담겼어도 큰술이 들어오면 큰술을 기준 단위로 통일
      if (ex.unit === '작은술' && unit === '큰술') { ex.qty = ex.qty / 3; ex.unit = '큰술'; }
      const conv = convertQty(qty, unit, ex.unit);
      ex.qty = roundQty(ex.qty + (conv != null ? conv : qty));
      ex.checked = false;
      return 'merged';
    }
    state.shop.push({ name: name, qty: roundQty(qty), unit: unit, cat: cat, checked: false });
    return 'new';
  }
  function addRecipeToShop(id, servings) {
    const r = RECIPE[id];
    const res = { added: 0, merged: 0 };
    r.ingredients.forEach(function (ing) {
      const q = roundQty(ing[1] * servings / 2);
      const st = addShop(ing[0], q, ing[2], ing[3]);
      if (st === 'new') res.added++;
      else if (st === 'merged') res.merged++;
    });
    return res;
  }
  function addWeekToShop() {
    let added = 0, merged = 0;
    state.week.forEach(function (m) {
      [m.soup, m.side].forEach(function (id) {
        const r = addRecipeToShop(id, state.servings);
        added += r.added; merged += r.merged;
      });
    });
    const g = D.GRAIN_SHOP;
    const gs = addShop(g.name, 21 * g.perServingGram * state.servings, 'g', 'g');
    if (gs === 'new') added++; else if (gs === 'merged') merged++;
    saveState();
    renderShopping();
    switchTab('shopping');
    toast('🛒 이번 주 식단 재료를 장보기에 담았어요 · 새로 ' + added + '종 (' + state.servings + '인 기준)');
  }

  /* ------------------------------ 렌더링 ------------------------------ */
  function renderBigText() {
    document.documentElement.classList.toggle('big-text', state.bigText);
    const btn = $('#bigtext-toggle');
    btn.setAttribute('aria-pressed', String(state.bigText));
    btn.textContent = state.bigText ? '🔎 글씨 보통' : '🔎 글씨 크게';
  }

  function renderMeal() {
    $$('#season-group button').forEach(function (b) { b.setAttribute('aria-pressed', String(b.dataset.season === state.season)); });
    $$('#servings-group button').forEach(function (b) { b.setAttribute('aria-pressed', String(Number(b.dataset.servings) === state.servings)); });
    $$('#style-group button').forEach(function (b) { b.setAttribute('aria-pressed', String(b.dataset.style === state.style)); });

    const S = D.SEASONS[state.season];
    $('#week-meta').textContent = S.emoji + ' ' + S.label + ' · ' + state.servings + '인 · ' +
      STYLE_BY_KEY[state.style].label + ' — 7일 21끼';

    const html = [];
    for (let d = 0; d < 7; d++) {
      const cards = [];
      for (let k = 0; k < 3; k++) {
        const i = d * 3 + k;
        const m = state.week[i];
        const slot = D.SLOTS[k];
        const soup = RECIPE[m.soup], side = RECIPE[m.side];
        const tags = menuTags(m).map(function (t) {
          return '<span class="badge badge-' + t + '">' + esc(D.TAGS[t]) + '</span>';
        }).join('');
        cards.push(
          '<div class="meal-card" data-meal-index="' + i + '" data-meal-key="' + m.soup + '|' + m.side + '">' +
            '<div class="meal-top"><span class="slot">' + slot.emoji + ' ' + slot.label + '</span>' +
            '<span class="meal-time">⏱ 약 ' + mealMinutes(m) + '분</span></div>' +
            '<p class="meal-dish"><span class="grain">' + esc(m.grain) + '</span> · ' +
              '<button class="dish-link" type="button" data-recipe="' + m.soup + '">' + esc(soup.name) + '</button> · ' +
              '<button class="dish-link" type="button" data-recipe="' + m.side + '">' + esc(side.name) + '</button></p>' +
            '<div class="meal-badges">' + tags + '</div>' +
            '<button class="btn-small swap-btn" type="button" data-swap="' + i + '">🔄 바꾸기</button>' +
          '</div>'
        );
      }
      html.push('<article class="day-card" data-day="' + d + '">' +
        '<h3><span class="day-name">' + DAYS_FULL[d] + '</span><span class="day-num">DAY ' + (d + 1) + '</span></h3>' +
        cards.join('') + '</article>');
    }
    $('#week-grid').innerHTML = html.join('');
  }

  function filteredRecipes() {
    const f = state.filter;
    const q = (f.q || '').trim().toLowerCase();
    return D.RECIPES.filter(function (r) {
      if (f.season !== 'all' && r.season !== f.season) return false;
      if (f.tag !== 'all' && r.tags.indexOf(f.tag) < 0) return false;
      if (q) {
        const hay = [r.name, r.desc, r.role].concat(r.ingredients.map(function (x) { return x[0]; })).join(' ').toLowerCase();
        if (hay.indexOf(q) < 0) return false;
      }
      return true;
    });
  }

  function renderRecipes() {
    const sEl = $('#recipe-search');
    if (sEl.value !== (state.filter.q || '')) sEl.value = state.filter.q || '';
    $$('#recipe-season-group button').forEach(function (b) { b.setAttribute('aria-pressed', String(b.dataset.rseason === state.filter.season)); });
    $$('#recipe-tag-group button').forEach(function (b) { b.setAttribute('aria-pressed', String(b.dataset.rtag === state.filter.tag)); });
    $$('#recipe-servings-group button').forEach(function (b) { b.setAttribute('aria-pressed', String(Number(b.dataset.servings) === state.servings)); });

    const list = filteredRecipes();
    $('#recipe-count').textContent = list.length === D.RECIPES.length ? '전체 ' + D.RECIPES.length + '종' : list.length + ' / ' + D.RECIPES.length + '종';
    $('#recipe-list').innerHTML = list.map(function (r) {
      const S = D.SEASONS[r.season];
      const fav = state.favorites.indexOf(r.id) >= 0;
      const tags = r.tags.map(function (t) { return '<span class="badge badge-' + t + '">' + esc(D.TAGS[t]) + '</span>'; }).join('');
      return '<article class="recipe-card" data-id="' + r.id + '" tabindex="0" role="button" aria-label="' + esc(r.name) + ' 레시피 열기">' +
        '<div class="rc-top"><span class="rc-season">' + S.emoji + ' ' + S.label + ' · ' + esc(r.role) + '</span>' +
          '<button class="fav-btn' + (fav ? ' is-fav' : '') + '" type="button" data-fav="' + r.id + '" aria-pressed="' + fav + '" aria-label="' + esc(r.name) + ' 즐겨찾기">' + (fav ? '♥' : '♡') + '</button></div>' +
        '<h3>' + esc(r.name) + '</h3>' +
        '<p class="rc-desc">' + esc(r.desc) + '</p>' +
        '<div class="rc-meta">' + tags + '<span class="rc-time">⏱ ' + r.time + '분</span></div>' +
      '</article>';
    }).join('');
    $('#recipe-empty').hidden = list.length > 0;
  }

  function renderShopping() {
    const shop = state.shop;
    const total = shop.length;
    const checked = shop.filter(function (x) { return x.checked; }).length;
    $('#shop-summary').textContent = total ? ('담은 재료 ' + total + '종 · 체크 ' + checked + '종') : '담은 재료 0종';

    const groups = [];
    D.CAT_ORDER.forEach(function (cat) {
      const items = shop.filter(function (x) { return x.cat === cat; }).slice()
        .sort(function (a, b) { return a.name.localeCompare(b.name, 'ko'); });
      if (!items.length) return;
      groups.push('<section class="shop-group" data-cat="' + cat + '">' +
        '<h3 class="shop-cat">' + D.CAT_ICONS[cat] + ' ' + esc(D.CATS[cat]) + ' <span class="shop-cat-n">' + items.length + '</span></h3>' +
        '<ul class="shop-items">' +
        items.map(function (it) {
          const nm = esc(it.name);
          return '<li class="shop-item' + (it.checked ? ' checked' : '') + '" data-name="' + nm + '">' +
            '<label class="shop-check"><input type="checkbox" data-shop-check="' + nm + '"' + (it.checked ? ' checked' : '') + ' aria-label="' + nm + ' 체크"><span class="box" aria-hidden="true">✓</span></label>' +
            '<span class="shop-name">' + nm + '</span>' +
            '<span class="shop-qty">' + esc(fmtAmount(it.qty, it.unit)) + '</span>' +
            '<button class="shop-del" type="button" data-shop-del="' + nm + '" aria-label="' + nm + ' 삭제">✕</button>' +
          '</li>';
        }).join('') +
        '</ul></section>');
    });
    $('#shop-list').innerHTML = groups.join('');
    $('#shop-empty').hidden = total > 0;
  }

  function renderTips() {
    $('#salt-tbody').innerHTML = D.TIPS.salt.map(function (r) {
      return '<tr><th scope="row">' + esc(r.from) + '</th><td>' + esc(r.to) + '</td><td>' + esc(r.point) + '</td></tr>';
    }).join('');
    $('#salt-note').textContent = '※ 위 비율은 맛을 위한 참고예요. ' + D.NOTICE;
    $('#storage-grid').innerHTML = D.TIPS.storage.map(function (s) {
      return '<article class="storage-card">' +
        '<div class="st-top"><span class="st-emoji" aria-hidden="true">' + s.e + '</span><span class="st-season">' + esc(s.s) + '</span></div>' +
        '<h4>' + esc(s.name) + '</h4><p>' + esc(s.how) + '</p></article>';
    }).join('');
    $('#cross-apps').innerHTML = D.LINKS.apps.map(function (a) {
      return '<li><a class="link-card" href="' + esc(a.url) + '" target="_blank" rel="noopener noreferrer">' +
        '<span class="lk-emoji" aria-hidden="true">' + a.emoji + '</span>' +
        '<span class="lk-body"><b>' + esc(a.name) + '</b><small>' + esc(a.desc) + '</small></span>' +
        '<span class="lk-go" aria-hidden="true">→</span></a></li>';
    }).join('');
    $('#cross-kmong').innerHTML = D.LINKS.kmong.map(function (k) {
      return '<li><a class="link-card" href="' + esc(k.url) + '" target="_blank" rel="noopener noreferrer">' +
        '<span class="lk-emoji" aria-hidden="true">' + k.emoji + '</span>' +
        '<span class="lk-body"><b>' + esc(k.name) + '</b><small>' + esc(k.price) + '</small></span>' +
        '<span class="lk-go" aria-hidden="true">→</span></a></li>';
    }).join('');
    $('#footer-notice').textContent = D.NOTICE;
    $('#modal-notice').textContent = '※ ' + D.NOTICE + ' ' + D.NOTICE_SHORT;
  }

  function coupangCardHtml(p) {
    return '<article class="cp-card" data-cp="' + p.id + '">' +
      '<div class="cp-top"><span class="cp-emoji" aria-hidden="true">' + p.emoji + '</span><span class="cp-cat">' + esc(p.cat) + '</span></div>' +
      '<h4 class="cp-name">' + esc(p.name) + '</h4>' +
      '<p class="cp-line">' + esc(p.note) + '</p>' +
      '<p class="cp-price"><b>' + esc(p.price) + '</b> <s>' + esc(p.was) + '</s></p>' +
      '<p class="cp-proof">' + esc(p.proof) + '</p>' +
      '<a class="cp-link" href="' + esc(p.url) + '" target="_blank" rel="noopener noreferrer">쿠팡에서 보기 →</a>' +
    '</article>';
  }
  function renderCoupang() {
    const html = D.COUPANG.map(coupangCardHtml).join('');
    $('#coupang-shop').innerHTML = html;
    $('#coupang-tips').innerHTML = html;
    $('#shop-disclosure').textContent = D.DISCLOSURE;
    $('#tips-disclosure').textContent = D.DISCLOSURE;
    $('#shop-coupang-note').textContent = D.COUPANG_NOTE;
    $('#tips-coupang-note').textContent = D.COUPANG_NOTE;
  }

  function initShopCatSelect() {
    const sel = $('#shop-add-cat');
    sel.innerHTML = D.CAT_ORDER.map(function (c) {
      return '<option value="' + c + '">' + D.CAT_ICONS[c] + ' ' + esc(D.CATS[c]) + '</option>';
    }).join('');
    sel.value = 'v';
  }

  /* ------------------------------ 탭 전환 ------------------------------ */
  function switchTab(tab) {
    const known = ['meal', 'recipes', 'shopping', 'tips'];
    if (known.indexOf(tab) < 0) tab = 'meal';
    $$('.tab-btn').forEach(function (b) {
      const on = b.dataset.tab === tab;
      b.setAttribute('aria-selected', String(on));
      b.classList.toggle('active', on);
      b.tabIndex = on ? 0 : -1;
    });
    $$('.panel').forEach(function (p) { p.hidden = (p.id !== 'panel-' + tab); });
    window.scrollTo(0, 0);
  }

  /* ------------------------------ 모달 ------------------------------ */
  function openRecipe(id, focus) {
    const r = RECIPE[id];
    if (!r) return;
    if (focus && $('#recipe-modal').hidden) lastFocus = document.activeElement;
    modalRecipeId = id;
    const S = D.SEASONS[r.season];
    $('#modal-eyebrow').textContent = S.emoji + ' ' + S.label + ' · ' + r.role + ' · ⏱ ' + r.time + '분';
    $('#modal-title').textContent = r.name;
    $('#modal-desc').textContent = r.desc;
    $('#modal-meta').innerHTML = r.tags.map(function (t) {
      return '<span class="badge badge-' + t + '">' + esc(D.TAGS[t]) + '</span>';
    }).join('');
    $('#modal-servings').textContent = state.servings + '인 기준';
    $('#modal-ingredients').innerHTML = r.ingredients.map(function (ing) {
      const q = roundQty(ing[1] * state.servings / 2);
      return '<li data-ing="' + esc(ing[0]) + '" data-qty="' + q + '">' +
        '<span class="ing-name">' + esc(ing[0]) + '</span>' +
        '<span class="ing-amt">' + esc(fmtAmount(q, ing[2])) + '</span></li>';
    }).join('');
    $('#modal-steps').innerHTML = r.steps.map(function (s) { return '<li>' + esc(s) + '</li>'; }).join('');
    $('#modal-tip').textContent = r.tip;
    $('#recipe-modal').hidden = false;
    document.body.classList.add('modal-open');
    if (focus) $('#modal-close').focus();
  }
  function closeRecipe() {
    const m = $('#recipe-modal');
    if (!m || m.hidden) return;
    m.hidden = true;
    document.body.classList.remove('modal-open');
    modalRecipeId = null;
    if (lastFocus && typeof lastFocus.focus === 'function') { try { lastFocus.focus(); } catch (e) {} }
    lastFocus = null;
  }
  function refreshModalIfOpen() {
    if (modalRecipeId && !$('#recipe-modal').hidden) openRecipe(modalRecipeId, false);
  }

  /* ---------------------------- 상태 변경 동작 ---------------------------- */
  function setSeason(season) {
    if (state.season === season || D.SEASON_ORDER.indexOf(season) < 0) return;
    state.season = season;
    state.week = makeWeek(state.season, state.style);
    saveState();
    renderMeal();
    toast(D.SEASONS[season].emoji + ' ' + D.SEASONS[season].label + ' 밥상으로 새로 짰어요');
  }
  function setStyle(style) {
    if (state.style === style || !STYLE_BY_KEY[style]) return;
    state.style = style;
    state.week = makeWeek(state.season, state.style);
    saveState();
    renderMeal();
    toast('🍽️ ' + STYLE_BY_KEY[style].label + ' 스타일로 새로 짰어요');
  }
  function setServings(n) {
    n = Number(n);
    if (D.SERVINGS.indexOf(n) < 0 || state.servings === n) return;
    state.servings = n;
    saveState();
    renderMeal();
    renderRecipes();
    refreshModalIfOpen();
    toast('👥 ' + n + '인 기준으로 바꿨어요 · 레시피 재료량도 함께 바뀌어요');
  }
  function swapMeal(i) {
    const cur = state.week[i];
    if (!cur) return;
    const pool = poolFor(state.season, state.style).filter(function (p) {
      return !(p.soup === cur.soup && p.side === cur.side);
    });
    if (!pool.length) return;
    const used = Object.create(null);
    state.week.forEach(function (w) { used[w.soup + '|' + w.side] = true; });
    let cands = pool.filter(function (p) { return !used[p.soup + '|' + p.side]; });
    if (!cands.length) cands = pool;
    const pick = cands[Math.floor(Math.random() * cands.length)];
    const slot = D.SLOTS[i % 3].key;
    const gs = D.SLOT_GRAINS[slot];
    state.week[i] = { soup: pick.soup, side: pick.side, grain: gs[Math.floor(Math.random() * gs.length)] };
    saveState();
    renderMeal();
    toast('🔄 ' + RECIPE[pick.soup].name + ' + ' + RECIPE[pick.side].name + ' 로 바꿨어요');
  }
  function replan() {
    const before = weekKey(state.week);
    let w = makeWeek(state.season, state.style);
    let tries = 0;
    while (weekKey(w) === before && tries < 8) { w = makeWeek(state.season, state.style); tries++; }
    if (weekKey(w) === before) {
      const pool = poolFor(state.season, state.style).filter(function (p) { return !(p.soup === w[0].soup && p.side === w[0].side); });
      if (pool.length) {
        const p = pool[Math.floor(Math.random() * pool.length)];
        w[0] = { soup: p.soup, side: p.side, grain: w[0].grain };
      }
    }
    state.week = w;
    saveState();
    renderMeal();
    toast('🔀 이번 주 식단을 새로 짰어요');
  }
  function toggleFav(id) {
    if (!RECIPE[id]) return;
    const i = state.favorites.indexOf(id);
    if (i >= 0) state.favorites.splice(i, 1); else state.favorites.push(id);
    saveState();
    renderRecipes();
    toast(i >= 0 ? '💔 ' + RECIPE[id].name + ' 즐겨찾기에서 뺐어요' : '❤️ ' + RECIPE[id].name + ' 즐겨찾기에 담았어요');
  }
  function addManual() {
    const nameEl = $('#shop-add-name'), qtyEl = $('#shop-add-qty'), unitEl = $('#shop-add-unit'), catEl = $('#shop-add-cat');
    const name = nameEl.value.trim();
    if (!name) { toast('✏️ 재료 이름을 적어 주세요'); nameEl.focus(); return; }
    const qty = qtyEl.value === '' ? 1 : Number(qtyEl.value);
    if (!isFinite(qty) || qty <= 0) { toast('✏️ 수량을 확인해 주세요'); qtyEl.focus(); return; }
    const unit = unitEl.value.trim() || '개';
    const cat = catEl.value || 's';
    const st = addShop(name, qty, unit, cat, true);
    saveState();
    renderShopping();
    nameEl.value = ''; qtyEl.value = ''; unitEl.value = '';
    toast(st === 'new' ? '➕ ' + name + ' ' + fmtAmount(qty, unit) + ' 추가했어요' : '➕ ' + name + '에 합쳤어요');
  }

  /* ------------------------------ 복사 ------------------------------ */
  function weekShareText() {
    const S = D.SEASONS[state.season];
    const st = STYLE_BY_KEY[state.style].label;
    const lines = [];
    lines.push('🍽️ 이번 주 건강 밥상 (' + S.emoji + ' ' + S.label + ' · ' + state.servings + '인 · ' + st + ')');
    lines.push('━━━━━━━━━━━━━━━━');
    for (let d = 0; d < 7; d++) {
      lines.push('📅 ' + DAYS_FULL[d]);
      for (let k = 0; k < 3; k++) {
        const m = state.week[d * 3 + k];
        const slot = D.SLOTS[k];
        lines.push('  ' + slot.emoji + ' ' + slot.label + ' | ' + m.grain + ' · ' + RECIPE[m.soup].name + ' · ' + RECIPE[m.side].name);
      }
    }
    lines.push('');
    lines.push('※ 일반적인 식단 참고 정보예요.');
    return lines.join('\n');
  }
  function shopShareText() {
    const t = new Date();
    const dateStr = t.getFullYear() + '.' + String(t.getMonth() + 1).padStart(2, '0') + '.' + String(t.getDate()).padStart(2, '0');
    const lines = [];
    lines.push('🛒 장보기 목록 (' + dateStr + ' · ' + state.servings + '인 기준)');
    lines.push('━━━━━━━━━━━━━━━━');
    if (!state.shop.length) { lines.push('(비어 있음)'); return lines.join('\n'); }
    D.CAT_ORDER.forEach(function (cat) {
      const items = state.shop.filter(function (x) { return x.cat === cat; });
      if (!items.length) return;
      lines.push(D.CAT_ICONS[cat] + ' ' + D.CATS[cat]);
      items.forEach(function (it) {
        lines.push('  ' + (it.checked ? '☑' : '☐') + ' ' + it.name + ' ' + fmtAmount(it.qty, it.unit));
      });
    });
    return lines.join('\n');
  }
  function copyText(text, okMsg) {
    const done = function () { toast(okMsg || '📋 복사했어요'); };
    let p = null;
    try { if (navigator.clipboard && navigator.clipboard.writeText) p = navigator.clipboard.writeText(text); } catch (e) { p = null; }
    if (p && typeof p.then === 'function') {
      p.then(done).catch(function () { fallbackCopy(text); done(); });
    } else { fallbackCopy(text); done(); }
  }
  function fallbackCopy(text) {
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.setAttribute('readonly', '');
    ta.style.position = 'fixed'; ta.style.left = '-9999px'; ta.style.top = '0';
    document.body.appendChild(ta);
    ta.select();
    try { document.execCommand('copy'); } catch (e) { /* noop */ }
    document.body.removeChild(ta);
  }

  /* ------------------------------ 이벤트 ------------------------------ */
  function bindEvents() {
    document.addEventListener('click', function (e) {
      const t = e.target;
      if (!(t instanceof Element)) return;

      const tabBtn = t.closest('.tab-btn');
      if (tabBtn) { switchTab(tabBtn.dataset.tab); return; }

      const seasonBtn = t.closest('#season-group button');
      if (seasonBtn) { setSeason(seasonBtn.dataset.season); return; }

      const servBtn = t.closest('#servings-group button, #recipe-servings-group button');
      if (servBtn) { setServings(servBtn.dataset.servings); return; }

      const styleBtn = t.closest('#style-group button');
      if (styleBtn) { setStyle(styleBtn.dataset.style); return; }

      const swap = t.closest('.swap-btn');
      if (swap) { swapMeal(Number(swap.dataset.swap)); return; }

      const dish = t.closest('.dish-link');
      if (dish) { openRecipe(dish.dataset.recipe, true); return; }

      const rseason = t.closest('#recipe-season-group button');
      if (rseason) { state.filter.season = rseason.dataset.rseason; saveState(); renderRecipes(); return; }

      const rtag = t.closest('#recipe-tag-group button');
      if (rtag) { state.filter.tag = rtag.dataset.rtag; saveState(); renderRecipes(); return; }

      const fav = t.closest('[data-fav]');
      if (fav) { e.stopPropagation(); toggleFav(fav.dataset.fav); return; }

      const card = t.closest('.recipe-card');
      if (card) { openRecipe(card.dataset.id, true); return; }

      const del = t.closest('[data-shop-del]');
      if (del) {
        const nm = del.dataset.shopDel;
        state.shop = state.shop.filter(function (x) { return x.name !== nm; });
        saveState(); renderShopping();
        toast('🗑 ' + nm + ' 삭제했어요');
        return;
      }
    });

    document.addEventListener('change', function (e) {
      const t = e.target;
      if (!(t instanceof Element)) return;
      const cb = t.closest('[data-shop-check]');
      if (cb) {
        const item = state.shop.find(function (x) { return x.name === cb.dataset.shopCheck; });
        if (item) { item.checked = !!cb.checked; saveState(); renderShopping(); }
      }
    });

    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') { closeRecipe(); return; }
      if ((e.key === 'Enter' || e.key === ' ') && document.activeElement &&
          document.activeElement.classList && document.activeElement.classList.contains('recipe-card')) {
        e.preventDefault();
        openRecipe(document.activeElement.dataset.id, true);
        return;
      }
      if (document.activeElement && document.activeElement.classList && document.activeElement.classList.contains('tab-btn')) {
        const order = ['meal', 'recipes', 'shopping', 'tips'];
        const cur = order.indexOf(document.activeElement.dataset.tab);
        if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') {
          e.preventDefault();
          const next = order[(cur + (e.key === 'ArrowRight' ? 1 : order.length - 1)) % order.length];
          switchTab(next);
          const nb = document.getElementById('tabbtn-' + next);
          if (nb) nb.focus();
        }
      }
    });

    $('#bigtext-toggle').addEventListener('click', function () {
      state.bigText = !state.bigText;
      saveState(); renderBigText();
      toast(state.bigText ? '🔎 글씨를 크게 했어요' : '🔎 글씨를 보통 크기로 되돌렸어요');
    });

    $('#replan-btn').addEventListener('click', replan);
    $('#week-to-shopping').addEventListener('click', addWeekToShop);
    $('#week-copy').addEventListener('click', function () { copyText(weekShareText(), '📋 가족 카톡 공유용 식단을 복사했어요'); });
    $('#shop-copy').addEventListener('click', function () { copyText(shopShareText(), '📋 카톡용 장보기 목록을 복사했어요'); });
    $('#shop-clear-checked').addEventListener('click', function () {
      const before = state.shop.length;
      state.shop = state.shop.filter(function (x) { return !x.checked; });
      saveState(); renderShopping();
      toast('🧹 체크한 ' + (before - state.shop.length) + '개를 지웠어요');
    });
    $('#shop-clear-all').addEventListener('click', function () {
      const before = state.shop.length;
      state.shop = [];
      saveState(); renderShopping();
      toast('🗑 장보기 목록을 모두 비웠어요 (' + before + '종)');
    });
    $('#shop-add-form').addEventListener('submit', function (e) { e.preventDefault(); addManual(); });

    $('#recipe-search').addEventListener('input', function () {
      state.filter.q = this.value;
      saveState();
      renderRecipes();
    });

    $('#modal-close').addEventListener('click', closeRecipe);
    $('#recipe-modal').addEventListener('click', function (e) { if (e.target === this) closeRecipe(); });
    $('#modal-add-shopping').addEventListener('click', function () {
      if (!modalRecipeId) return;
      const r = RECIPE[modalRecipeId];
      const res = addRecipeToShop(modalRecipeId, state.servings);
      saveState(); renderShopping();
      toast('🛒 ' + r.name + ' 재료를 담았어요 · 새로 ' + res.added + '종 (' + state.servings + '인 기준)');
    });
  }

  /* ------------------------------ 시작 ------------------------------ */
  function init() {
    state = loadState();
    saveState(); // 저장 형식 정리
    renderBigText();
    renderMeal();
    renderRecipes();
    renderShopping();
    renderTips();
    renderCoupang();
    initShopCatSelect();
    bindEvents();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
