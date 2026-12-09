"use strict";
// Shared by the Housing Signal Board (index.html) and its phone version (app/).
// These are the functions that compute the board's trends and write its
// elevator pitch and executive summary from data.json, moved here unchanged so
// the board and the app always say exactly the same thing. They read the
// page's global D (the parsed data.json), which each page declares itself.

const fmt = v => v == null ? '-'
  : Math.abs(v) >= 1e9   ? (v/1e9).toFixed(1) + 'B'
  : Math.abs(v) >= 1e6   ? (v/1e6).toFixed(2) + 'M'
  : Math.abs(v) >= 10000 ? (v/1000).toFixed(1) + 'k'
  : Math.abs(v) >= 100   ? v.toFixed(0)
  : Math.abs(v) >= 10    ? v.toFixed(1) : v.toFixed(2);

// sid -> how to decorate a formatted number for that series' actual unit.
// Mirrors fetch.py's own unit strings exactly, so a change there is the only
// place this ever needs to follow. fmt() above is a pure magnitude formatter
// with no currency or percent awareness; every prefix/suffix is attached
// here, once, so a dollar value scaled to billions never double-prefixes.
const UNIT_DISPLAY = {
  '%':          {suffix: '%'},
  'bp':         {suffix: 'bp'},
  'months':     {suffix: ' mo'},
  'jobs':       {suffix: ' jobs'},
  'units':      {suffix: ' units'},
  'units SAAR': {suffix: ' units'},
  '$':          {prefix: '$'},
  '$ SAAR':     {prefix: '$'},
  'index':      {suffix: ''},
  'days':       {suffix: ' days'},
};
function unitOf(units){ return UNIT_DISPLAY[units] || {}; }

function fmtU(v, units){
  if(v == null) return '\u2014';
  const u = unitOf(units);
  return (u.prefix || '') + fmt(v) + (u.suffix || '');
}

function obsBefore(obs, iso){
  let best = null;
  for(const o of obs){ if(o.d <= iso) best = o; else break; }
  return best;
}

function shiftYears(iso, n){
  const d = new Date(iso + 'T12:00:00'); d.setFullYear(d.getFullYear() + n);
  return d.toISOString().slice(0,10);
}

// Year-on-year measured by DATE, not by row count. Daily, weekly, monthly and
// quarterly series all sit in the same payload, so counting rows back would
// mean thirteen days for SOFR and thirteen months for permits.
function trend(obs){
  const none = {dir:'flat', pct:null, abs:null, usePct:false, last:null, date:null, since:null};
  if(!obs || obs.length < 2) return none;
  const last = obs[obs.length-1];
  const ya = obsBefore(obs, shiftYears(last.d, -1));
  if(!ya || ya.d === last.d) return {...none, last:last.v, date:last.d};
  const abs = last.v - ya.v;
  // Percentage change is meaningless for anything that crosses zero, and nobody
  // quotes a yield curve that way regardless of where it currently sits. If the
  // series has been on both sides of zero, report the move in points instead.
  const w = obs.slice(-96).map(o => o.v);
  const crossesZero = Math.min(...w) < 0 && Math.max(...w) > 0;
  const usePct = !crossesZero && Math.abs(ya.v) > 0.5 && Math.abs(last.v) > 0.5
                 && (ya.v > 0) === (last.v > 0);
  const pct = usePct ? (abs/Math.abs(ya.v))*100 : null;
  const move = usePct ? pct : abs;
  const gate = usePct ? 0.6 : 0.05;
  const dir = move > gate ? 'up' : move < -gate ? 'down' : 'flat';
  return {dir, pct, abs, usePct, last:last.v, date:last.d, since:ya.d};
}

const health = s => { const t = trend(s.obs); return t.dir === 'flat' ? 'flat' : (t.dir === s.good ? 'up' : 'down'); };

function bucketHealth(bucket){
  const ids = Object.keys(D.series || {}).filter(id => D.series[id].bucket === bucket);
  let up = 0, down = 0, flat = 0;
  ids.forEach(id => {
    const h = health(D.series[id]);
    if(h === 'up') up++; else if(h === 'down') down++; else flat++;
  });
  return {up, down, flat, total: ids.length};
}

function lowerFirst(s){
  return s ? s.charAt(0).toLowerCase() + s.slice(1) : s;
}

function computeExecSignals(){
  const structural = bucketHealth('structural');
  const demand = bucketHealth('demand');
  const capital = bucketHealth('capital');
  const coincident = bucketHealth('coincident');
  const cost = bucketHealth('cost');
  const distress = bucketHealth('distress');
  const ca = bucketHealth('ca');

  const leadingUp = structural.up + demand.up + capital.up;
  const leadingDown = structural.down + demand.down + capital.down;
  const leadingTotal = structural.total + demand.total + capital.total;

  const curve = D.series && D.series['T10Y2Y'];
  const curveObs = curve && curve.obs || [];
  const curveNow = curveObs.length ? curveObs[curveObs.length-1].v : null;
  const curveInverted = curveNow != null ? curveNow < 0 : null;

  const spreadSeries = D.series && D.series['SPREAD'];
  const spreadTrend = spreadSeries ? trend(spreadSeries.obs) : null;

  const rateSeries = D.series && D.series['MORTGAGE30US'];
  const rateTrend = rateSeries ? trend(rateSeries.obs) : null;

  const resaleByKey = {};
  ((D.resale && D.resale.levels) || []).forEach(l => resaleByKey[l.key] = l);

  const stocks = (D.stocks || []).filter(s => s.ytd_pct != null);
  const avgYtd = stocks.length ? stocks.reduce((a,s) => a + s.ytd_pct, 0) / stocks.length : null;

  const distressSeries = D.series && D.series['DRSFRMACBS'];
  const distressTrend = distressSeries ? trend(distressSeries.obs) : null;

  return {structural, demand, capital, coincident, cost, distress, ca,
          leadingUp, leadingDown, leadingTotal, curveInverted, curveNow,
          spreadTrend, rateTrend, resaleByKey, avgYtd, distressTrend};
}

function execPitch(sig){
  const net = sig.leadingUp - sig.leadingDown;
  let lead;
  if(sig.leadingTotal === 0) lead = 'Not enough leading data has loaded yet to call a direction';
  else if(net >= 3) lead = 'Leading indicators are broadly pointing toward expansion';
  else if(net >= 1) lead = 'Leading indicators are leaning toward expansion, though not uniformly';
  else if(net <= -3) lead = 'Leading indicators are broadly pointing toward continued softness';
  else if(net <= -1) lead = 'Leading indicators are leaning toward softness, though not uniformly';
  else lead = 'Leading indicators are genuinely split, with no clear direction yet';

  let out = lead + '.';
  const headline = D.brief && D.brief.headline;
  if(headline){
    out += ' Among the public builders, ' + lowerFirst(headline.replace(/\.$/, '')) + '.';
  }
  return out;
}

function execSummary(sig){
  const paras = [];

  // 1. structural / leading
  if(sig.leadingTotal > 0){
    paras.push(sig.leadingUp + ' of ' + sig.leadingTotal + ' tracked leading series, covering the land pipeline, '
      + 'demand and credit, are currently trending in the expansionary direction, against ' + sig.leadingDown
      + ' trending the other way'
      + (sig.leadingUp + sig.leadingDown < sig.leadingTotal ? ' and the remainder essentially flat.' : '.'));
  }

  // 2. capital markets
  if(sig.curveInverted != null || sig.spreadTrend){
    let p = '';
    if(sig.curveInverted != null){
      p += 'The 2s10s curve is currently ' + (sig.curveInverted ? 'inverted' : 'positively sloped')
        + (sig.curveInverted ? ', historically the more cautious signal of the two, though the curve leads by roughly a year so this is not a near-term call. ' : '. ');
    }
    if(sig.rateTrend && sig.rateTrend.last != null){
      p += 'The 30-year mortgage rate sits at ' + fmtU(sig.rateTrend.last, '%')
        + (sig.rateTrend.usePct && sig.rateTrend.pct != null
           ? ', ' + (sig.rateTrend.pct >= 0 ? 'up ' : 'down ') + Math.abs(sig.rateTrend.pct).toFixed(1) + '% over the year'
           : '') + '. ';
    }
    if(sig.spreadTrend && sig.spreadTrend.last != null){
      const dir = sig.spreadTrend.dir;
      p += 'The spread over the 10-year Treasury is ' + fmtU(sig.spreadTrend.last, 'bp') + ', '
        + (dir === 'down' ? 'narrower than a year ago, which on its own improves affordability with no Fed move required.'
           : dir === 'up' ? 'wider than a year ago.'
           : 'little changed over the past year.');
    }
    if(p) paras.push(p.trim());
  }

  // 3. builders, leaning on the already-written brief rather than re-deriving it
  if(D.brief && (D.brief.takeaway || []).length){
    paras.push(D.brief.takeaway[0]);
  }

  // 4. resale market across the three levels
  const r = sig.resaleByKey;
  if(r.national || r.ca || r.ventura){
    const line = (key, label) => {
      const lvl = r[key]; if(!lvl) return null;
      const p = trend(lvl.median_price), s = trend(lvl.homes_sold);
      const bits = [];
      if(p.last != null && p.usePct) bits.push('median price ' + (p.pct >= 0 ? 'up ' : 'down ') + Math.abs(p.pct).toFixed(1) + '%');
      if(s.last != null && s.usePct) bits.push('volume ' + (s.pct >= 0 ? 'up ' : 'down ') + Math.abs(s.pct).toFixed(1) + '%');
      return bits.length ? label + ' ' + bits.join(', ') : null;
    };
    const parts = [line('national','nationally'), line('ca','in California'), line('ventura','in Ventura County')].filter(Boolean);
    if(parts.length){
      let sentence = 'In the resale market, ' + parts.join('; ') + ' over the past year.';
      if(r.national && r.national.estimated){
        sentence += ' The national figure is an estimate, aggregated from state-level data '
          + 'because the Redfin national file is currently unavailable, not their own calculation.';
      }
      paras.push(sentence);
    }
  }

  // 5. equity close
  if(sig.avgYtd != null){
    let p = 'The tracked public builders are averaging ' + (sig.avgYtd >= 0 ? '+' : '') + sig.avgYtd.toFixed(1)
      + '% year to date, ' + (sig.avgYtd >= 0 ? 'a market that is still giving the group credit' : 'a market that has been marking the group down')
      + ' despite the mixed operating picture above.';
    const lv = D.live;
    if(lv && lv.avgDay != null && lv.sessionIsToday){
      const mv = Math.abs(lv.avgDay) < 0.05 ? 'flat on average' : (lv.avgDay > 0 ? 'up ' : 'down ') + Math.abs(lv.avgDay).toFixed(1) + '% on average';
      p += lv.open ? ' As of ' + liveTime(lv.time) + ' they are trading ' + mv + ' today.'
                   : ' They closed ' + mv + ' today.';
    }
    paras.push(p);
  }

  return paras;
}



// ---------------------------------------------------------------------------
// Live share prices
//
// data.json carries each builder's previous close from the nightly run, which
// goes stale the moment the market opens. When a page opens, and every minute
// while the regular session is open, it asks the hsb-live Cloudflare Worker
// (worker/ in this repository) for current quotes and lays them over
// D.stocks: price, today's move, and year to date recomputed the way fetch.py
// does it (from each stock's first close of the year). Everything that reads
// D.stocks, including the executive summary's equity sentence, then reads the
// live numbers. With LIVE_QUOTES_URL empty, or the Worker unreachable, the
// pages show the nightly close exactly as before.
const LIVE_QUOTES_URL = 'https://hsb-live.plain-meadow-0e5d.workers.dev/quotes';

const LIVE = {last: null, timer: null, fetchedAt: 0};

const nyDate = sec => new Intl.DateTimeFormat('en-CA',
  {timeZone: 'America/New_York', year: 'numeric', month: '2-digit', day: '2-digit'}).format(new Date(sec * 1000));
const liveTime = sec => new Date(sec * 1000).toLocaleTimeString('en-US', {hour: 'numeric', minute: '2-digit'});
const round1 = v => Math.round(v * 10) / 10;

function fetchLiveQuotes(){
  if(!LIVE_QUOTES_URL) return Promise.resolve(null);
  return fetch(LIVE_QUOTES_URL, {cache: 'no-store'})
    .then(r => r.ok ? r.json() : null)
    .catch(() => null);
}

// Lays a /quotes payload over D.stocks. Safe to call again on the same D, or
// on a freshly loaded D, with the same payload. Returns true if any price moved
// onto the board.
function applyLiveQuotes(live){
  if(!live || !Array.isArray(live.quotes) || !D || !Array.isArray(D.stocks)) return false;
  const by = {};
  live.quotes.forEach(q => { if(q && q.symbol && typeof q.price === 'number' && q.time) by[q.symbol] = q; });
  let applied = 0, latest = 0, daySum = 0, dayN = 0, session = null;
  // Land bankers and commodity futures ride the same overlay; only the
  // builders feed the group's average move and the session clock.
  [...(D.landbanks || []), ...(D.commodities || [])].forEach(r => overlayQuote(r, by[r.ticker]));
  D.stocks.forEach(r => {
    const q = by[r.ticker];
    if(!q) return;
    const day = nyDate(q.time);
    const series = r.series || (r.series = []);
    const last = series[series.length - 1];
    if(last && day < last.d) return;                  // older than the nightly close already on file
    const v = Math.round(q.price * 100) / 100;
    if(last && last.d === day) last.v = v; else series.push({d: day, v});
    r.price = q.price;
    r.as_of = day;
    const base = series[0];
    if(base && base.v && base.d.slice(0, 4) === day.slice(0, 4)) r.ytd_pct = round1((q.price - base.v) / base.v * 100);
    r.day_pct = q.prevClose ? round1((q.price - q.prevClose) / q.prevClose * 100) : null;
    r.live_time = q.time;
    if(r.day_pct != null){ daySum += (q.price - q.prevClose) / q.prevClose * 100; dayN++; }
    if(q.time > latest){ latest = q.time; session = day; }
    applied++;
  });
  if(!applied) return false;
  D.live = {
    time: latest,
    session,
    sessionIsToday: session === nyDate(Date.now() / 1000),
    open: !!(live.market && live.market.open),
    avgDay: dayN ? daySum / dayN : null,
    count: applied,
    fetched: live.fetched || null,
  };
  return true;
}

// One non-builder row (land banker or commodity future): same arithmetic as
// the builder rows, without touching the builder average or session clock.
function overlayQuote(r, q){
  if(!r || !q) return;
  const day = nyDate(q.time), series = r.series || (r.series = []), last = series[series.length - 1];
  if(last && day < last.d) return;
  const dp = r.decimals != null ? Math.max(r.decimals, 2) : 2, v = +q.price.toFixed(dp);
  if(last && last.d === day) last.v = v; else series.push({d: day, v});
  r.price = q.price; r.as_of = day; r.live_time = q.time;
  const base = series[0];
  if(base && base.v && base.d.slice(0, 4) === day.slice(0, 4)) r.ytd_pct = round1((q.price - base.v) / base.v * 100);
  r.day_pct = q.prevClose ? round1((q.price - q.prevClose) / q.prevClose * 100) : null;
}

// Short label for wherever prices are shown: "Live 10:47 AM", "Close 1:00 PM"
// on an early-close day, or "Nov 14 close" when the last trade is not today.
function liveLabel(){
  const lv = D && D.live;
  if(!lv) return '';
  if(lv.open) return 'Live ' + liveTime(lv.time);
  if(lv.sessionIsToday) return 'Today’s close';
  const [y, m, d] = lv.session.split('-').map(Number);
  return new Date(y, m - 1, d).toLocaleDateString('en-US', {month: 'short', day: 'numeric'}) + ' close';
}

// Runs the live-price loop for a page: fetch now, then every minute while the
// page is visible and the market is open, and at the next open otherwise.
// onUpdate() is the page's own redraw of whatever shows prices.
function startLiveQuotes(onUpdate){
  if(!LIVE_QUOTES_URL) return;
  const schedule = live => {
    clearTimeout(LIVE.timer);
    if(document.hidden) return;
    const m = live && live.market, now = Date.now() / 1000;
    let wait = 15 * 60;                                          // closed, or no answer: look again in 15 min
    if(m && m.open) wait = 60;
    else if(m && m.start && m.start > now) wait = Math.min(wait, Math.max(60, m.start - now + 30));
    LIVE.timer = setTimeout(tick, wait * 1000);
  };
  const tick = () => {
    LIVE.fetchedAt = Date.now();
    fetchLiveQuotes().then(live => {
      if(live && applyLiveQuotes(live)){ LIVE.last = live; onUpdate(); }
      schedule(live || LIVE.last);
    });
  };
  document.addEventListener('visibilitychange', () => {
    if(document.hidden){ clearTimeout(LIVE.timer); return; }
    if(Date.now() - LIVE.fetchedAt > 30 * 1000) tick(); else schedule(LIVE.last);
  });
  tick();
}

// After a page reloads data.json, the nightly close replaces the live prices;
// this puts the most recent quotes back on top.
function reapplyLiveQuotes(){ return LIVE.last ? applyLiveQuotes(LIVE.last) : false; }

// ---------------------------------------------------------------------------
// Shared pieces for the commodity, land banker and news panels on both pages.

// Year-to-date line for a price row ({series: [{d, v}]}), as a scalable SVG.
// The dashed line is the first close of the year, so the distance from it to
// the end of the line is the year-to-date move.
function ytdSvg(series, color, h){
  if(!series || series.length < 2) return '';
  const vals = series.map(p => p.v), mn = Math.min(...vals), mx = Math.max(...vals), sp = (mx - mn) || 1;
  const W = 300, H = h || 72, pad = 4;
  const x = i => (i / (vals.length - 1)) * W, y = v => pad + (H - 2 * pad) * (1 - (v - mn) / sp);
  const d = vals.map((v, i) => (i ? 'L' : 'M') + x(i).toFixed(1) + ' ' + y(v).toFixed(1)).join(' ');
  const b = y(vals[0]).toFixed(1);
  return '<svg class="ytd-svg" viewBox="0 0 ' + W + ' ' + H + '" preserveAspectRatio="none" aria-hidden="true">'
    + '<path d="' + d + ' L' + W + ' ' + H + ' L0 ' + H + ' Z" fill="' + color + '" fill-opacity="0.08"/>'
    + '<line x1="0" x2="' + W + '" y1="' + b + '" y2="' + b + '" stroke="#E8E2D9" stroke-opacity="0.4" stroke-dasharray="3 3" vector-effect="non-scaling-stroke"/>'
    + '<path d="' + d + '" fill="none" stroke="' + color + '" stroke-width="1.6" stroke-linejoin="round" vector-effect="non-scaling-stroke"/>'
    + '</svg>';
}

const COST_UP = '#CF6E76', COST_DOWN = '#63B08F', COST_FLAT = '#E8E2D9';
// For a cost input, a rising price is pressure on the builder; for an equity
// it is the reverse. Returns the line colour and a tone word for text.
function priceTone(pct, isCost){
  if(pct == null || Math.abs(pct) < 0.5) return {color: COST_FLAT, tone: 'flat'};
  const bad = isCost ? pct > 0 : pct < 0;
  return {color: bad ? COST_UP : COST_DOWN, tone: bad ? 'worse' : 'better'};
}

function fmtPx(r, v){
  const dp = r.decimals != null ? r.decimals : 2, n = v == null ? r.price : v;
  return '$' + Number(n).toLocaleString('en-US', {minimumFractionDigits: dp, maximumFractionDigits: dp});
}

// "Jan 2 $533 · low $480 · high $640" pieces for under a YTD chart.
function ytdRange(r){
  const s = r.series || []; if(s.length < 2) return null;
  const vals = s.map(p => p.v), [y, m, d] = s[0].d.split('-').map(Number);
  return {start: fmtPx(r, vals[0]), startLabel: new Date(y, m - 1, d).toLocaleDateString('en-US', {month: 'short', day: 'numeric'}),
          lo: fmtPx(r, Math.min(...vals)), hi: fmtPx(r, Math.max(...vals))};
}

const signedPct = v => v == null ? '—' : (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v).toFixed(1) + '%';

// A dated list of news items ({title, link, source, published}).
function newsRows(items, n){
  return (items || []).slice(0, n || 8).map(it => {
    let when = '';
    if(it.published){ const [y, m, d] = it.published.split('-').map(Number); when = new Date(y, m - 1, d).toLocaleDateString('en-US', {month: 'short', day: 'numeric'}); }
    return '<a class="news-row" href="' + esc(it.link) + '" target="_blank" rel="noopener"><span class="news-t">' + esc(it.title) + '</span>'
      + '<span class="news-m">' + esc([it.source, when].filter(Boolean).join(' · ')) + '</span></a>';
  }).join('');
}

// ---------------------------------------------------------------------------
// The daily narrative (D.narrative), written each morning by fetch.py from the
// previous edition plus whatever is new. [n] markers in its text point at
// D.narrative.sources; both pages turn them into small source links.
const NARR_SECTIONS = [['national', 'National', 'Macro, rates and the public builders'],
                       ['west', 'California and the West', 'Builders, private builders, land'],
                       ['ventura', 'Ventura County', 'Local market and cities']];

function narrHtml(t){
  const src = (D.narrative || {}).sources || {};
  return esc(t || '').replace(/\[(\d+)\]/g, (m, n) => {
    const s = src[n];
    if(!s) return '';
    const title = esc([s.source, s.date, s.title].filter(Boolean).join(' · '));
    return s.url ? '<sup class="cite"><a href="' + esc(s.url) + '" target="_blank" rel="noopener" title="' + title + '">' + n + '</a></sup>'
                 : '<sup class="cite" title="' + title + '">' + n + '</sup>';
  });
}
const narrRefs = refs => (refs || []).map(n => narrHtml('[' + n + ']')).join('');
const narrDate = iso => { if(!iso) return ''; const [y, m, d] = iso.split('-').map(Number); return new Date(y, m - 1, d).toLocaleDateString('en-US', {month: 'short', day: 'numeric'}); };

// "Since Nov 20" bullets and any revisions to earlier calls.
function narrChangesHtml(N){
  const ch = (N.changes || []).map(c => '<li>' + narrHtml(c.text) + narrRefs(c.refs) + '</li>').join('');
  const rv = (N.revisions || []).map(r => '<div class="rev"><div class="rev-k">Revised call</div>'
      + '<p><b>Earlier:</b> ' + narrHtml(r.earlier) + '</p><p><b>Now:</b> ' + narrHtml(r.now) + narrRefs(r.refs) + '</p>'
      + (r.why ? '<p><b>Why it changed:</b> ' + narrHtml(r.why) + '</p>' : '') + '</div>').join('');
  return (ch ? '<div class="narr-since"><div class="narr-k">Since ' + esc(narrDate(N.since)) + '</div><ul>' + ch + '</ul></div>' : '') + rv;
}

// One line on when the narrative was written and checked.
function narrStamp(N){
  let t = 'Written ' + narrDate(N.as_of) + ' from ' + (N.evidence_count || 0) + ' new item' + (N.evidence_count === 1 ? '' : 's') + ' since ' + narrDate(N.since);
  if(N.checked && N.checked > N.as_of) t += '; checked ' + narrDate(N.checked) + ', nothing material since';
  return t + '.';
}

function narrSourcesHtml(N){
  const src = N.sources || {};
  return Object.keys(src).sort((a, b) => a - b).map(n => {
    const s = src[n];
    return '<li><span class="cite-n">' + n + '</span> ' + (s.url ? '<a href="' + esc(s.url) + '" target="_blank" rel="noopener">' + esc(s.title) + '</a>' : esc(s.title))
      + ' <span class="dim">' + esc([s.source, narrDate(s.date)].filter(Boolean).join(' · ')) + '</span></li>';
  }).join('');
}

function narrHistoryHtml(N){
  return (N.history || []).slice().reverse().map(h => '<li><b>' + esc(narrDate(h.date)) + '</b> ' + esc(h.headline)
    + ((h.revisions || []).length ? ' <span class="dim">Revised: ' + esc(h.revisions.join(' ')) + '</span>' : '') + '</li>').join('');
}


// ---------------------------------------------------------------------------
// Credit alerts for the two paid APIs (D.billing, set by fetch.py each run).
// Anything other than ok/off gets an alert with a link to where credits are
// bought; the X balance also shows as a quiet line while it is healthy.
const BILLING_LINKS = {
  anthropic: {name: 'Claude API', url: 'https://platform.claude.com/settings/billing', where: 'Claude Console'},
  x: {name: 'X API', url: 'https://console.x.com', where: 'X Developer Console'},
};
function billingAlerts(){
  const b = D.billing || {};
  return Object.keys(BILLING_LINKS).map(k => ({k, ...(b[k] || {}), ...BILLING_LINKS[k]}))
    .filter(x => x.status && !['ok', 'off'].includes(x.status));
}
function billingAlertHtml(a){
  const head = a.status === 'low' ? a.name + ' credits running low'
    : a.status === 'out' ? a.name + ' credits used up'
    : a.status === 'limit' ? a.name + ' spend limit reached'
    : a.status === 'rejected' ? a.name + ' key rejected' : a.name + ' check failed';
  const action = ['low', 'out', 'limit'].includes(a.status) ? 'Buy credits' : 'Open';
  return '<strong>' + esc(head) + '.</strong> ' + esc(a.message || '')
    + ' <a href="' + esc(a.url) + '" target="_blank" rel="noopener">' + esc(action) + ' in the ' + esc(a.where) + ' ↗</a>';
}
function xBalanceLine(){
  const x = (D.billing || {}).x || {};
  return x.balance != null && ['ok', 'low'].includes(x.status) ? 'X credit $' + Number(x.balance).toFixed(2) : '';
}

// Official posts on X that passed the business-news screen, as news rows.
// group: 'public', 'private' or 'capital'; optional key narrows to one company.
// Posts older than this are not shown even if an older data file still holds
// them; the collector applies the same 45-day window.
const X_MAX_AGE_DAYS = 45;
function xNews(group, key){
  const cutoff = new Date(Date.now() - X_MAX_AGE_DAYS * 864e5).toISOString().slice(0, 10);
  return ((((D.news || {}).x_posts || {}).items) || [])
    .filter(p => p.keep && (p.published || '') >= cutoff && (!group || (p.group || 'public') === group) && (!key || p.key === key || p.ticker === key))
    .map(p => ({title: p.summary || p.text, link: p.link, published: p.published,
                source: (p.name || '@' + p.handle) + ' on X' + (p.topic && typeof X_TOPIC_NAMES !== 'undefined' ? ' · ' + (X_TOPIC_NAMES[p.topic] || '') : '')}));
}
const X_TOPIC_NAMES = {rates_market: 'rates and market', land_capital: 'land and capital', deals: 'deal',
                       results: 'results', leadership: 'leadership', socal: 'SoCal', policy_costs: 'policy and costs'};
const byDate = (a, b) => (b.published || '').localeCompare(a.published || '');

// ---------------------------------------------------------------------------
// What management said on each company's latest earnings call (D.calls),
// summarized by fetch.py from the call transcript when a free one exists and
// from the SEC-filed earnings release otherwise.
const CALL_TOPIC_NAMES = {demand: 'Demand', pricing: 'Pricing', margins_costs: 'Margins and costs', land: 'Land',
                          capital: 'Capital', guidance: 'Guidance', west: 'West', rates: 'Rates'};
function callFor(tk){ return (D.calls || []).find(c => c.ticker === tk) || null; }
function callDate(iso){
  if(!iso) return '';
  const [y, m, d] = iso.split('-').map(Number);
  return new Date(y, m - 1, d).toLocaleDateString('en-US', {month: 'short', day: 'numeric'});
}
function callWhen(c){
  return [c.period, (c.source === 'call' ? 'earnings call' : 'earnings release') + (c.filed ? ', ' + callDate(c.filed) : '')].filter(Boolean).join(' \u00b7 ');
}
function callPointsHtml(c){
  return '<ul class="call-pts">' + (c.points || []).map(p => '<li><span class="call-k">' + esc(CALL_TOPIC_NAMES[p.topic] || p.topic) + '</span>' + esc(p.text) + '</li>').join('') + '</ul>'
    + (c.west && !(c.points || []).some(p => p.topic === 'west') ? '<div class="call-west"><span class="call-k">West</span>' + esc(c.west) + '</div>' : '');
}
function callSourceHtml(c){
  const links = [];
  if(c.transcript_url) links.push('<a href="' + esc(c.transcript_url) + '" target="_blank" rel="noopener">Call transcript' + (c.transcript_source ? ', ' + esc(c.transcript_source) : '') + ' \u2197</a>');
  if(c.release_url) links.push('<a href="' + esc(c.release_url) + '" target="_blank" rel="noopener">Earnings release 8-K on SEC.gov \u2197</a>');
  return '<div class="call-src">' + links.join('<span class="dim"> \u00b7 </span>') + '</div>';
}

// ---------------------------------------------------------------------------
// Guidance Track Record: how reliably each public builder does what it tells
// investors. Renders D.track_record (scored nightly by fetch.py from
// guidance.json) for both pages: builder tiles comparing everyone, one card per
// builder, then the analyst layer. Brings its own styles, keyed to each page's
// color tokens, so the board and the app share one component. Every value is
// escaped: data.json is text, never markup.
// ---------------------------------------------------------------------------
const gtrEsc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const GTR_OUT = {beat: 'beat the promise', on: 'on target', short: 'fell short', pending: 'not reported yet'};
const gtrSgn = (v, d) => (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v).toFixed(d);
const gtrNum = (v, d, u) => v == null ? 'n/a' : v.toFixed(d) + (u || '');
const gtrSgnN = (v, d, u) => v == null ? 'n/a' : gtrSgn(v, d) + (u || '');
const gtrVolWord = b => b.vol_unit === 'homes' ? 'Homes' : 'Revenue';
const GTR_METRICS = [
  {k: 'kept_pct', a: 'kept_pct', lab: 'Promises kept', u: '%', d: 0, lower: false},
  {k: 'vol_gap', a: 'vol_gap', lab: 'Volume miss', u: '%', d: 1, lower: true},
  {k: 'gm_gap', a: 'gm_gap', lab: 'Margin miss', u: ' pt', d: 2, lower: true},
  {k: 'fy_avg_gap', a: 'fy_gap', lab: 'Full-year miss', u: '%', d: 1, lower: true}];

const GTR_CSS = `
.gtr{--g-panel:var(--panel);--g-line:var(--line);--g-line2:var(--line-bright,var(--slate));--g-paper:var(--paper);--g-dim:var(--paper-dim,var(--dim));--g-acc:var(--brass,var(--gold-light));--g-ink:var(--ink);--g-hover:var(--panel-hover,#343B41);--g-r:var(--radius,2px);--gtr-beat:#D4A865;--gtr-beat-ink:#2C3035;--gtr-on:#5C707B;--gtr-on-ink:#FAF8F5;--gtr-fy:#9AABB3;color:var(--g-paper)}
@media screen and (prefers-color-scheme: light){:root:not([data-theme="dark"]) .gtr.gtr-themed{--gtr-beat:#8E6B2E;--gtr-beat-ink:#FAF8F5;--gtr-on:#3D4F58;--gtr-fy:#A9B5BC}}
:root[data-theme="light"] .gtr.gtr-themed{--gtr-beat:#8E6B2E;--gtr-beat-ink:#FAF8F5;--gtr-on:#3D4F58;--gtr-fy:#A9B5BC}
.gtr *{box-sizing:border-box}
.gtr-head{font-size:clamp(17px,2.2vw,21px);font-weight:500;margin:0 0 6px;line-height:1.35;text-wrap:balance}
.gtr-sub{font-size:13px;color:var(--g-dim);margin:0 0 20px}
.gtr-subh{font-size:11px;letter-spacing:.12em;text-transform:uppercase;color:var(--g-acc);font-weight:500;margin:6px 0 12px}
.gtr-note{font-size:12.5px;color:var(--g-dim);line-height:1.55;margin:8px 0 0}
.gtr-blk{margin:0 0 28px}
.gtr-box{background:var(--g-panel);border:1px solid var(--g-line);border-radius:var(--g-r);padding:15px 17px 13px}
.gtr-t{font-weight:600;font-size:14px}
.gtr-legend{display:flex;flex-wrap:wrap;gap:6px 16px;font-size:12px;color:var(--g-dim);margin:0 0 12px;align-items:center}
.gtr-legend span{display:inline-flex;align-items:center;gap:6px}
.gtr-legend svg{width:14px;height:14px}
.gtr-legend i{display:inline-block;width:14px;height:10px;border-radius:2px}
.gtr-tiles{display:grid;gap:14px;grid-template-columns:repeat(auto-fill,minmax(230px,1fr))}
.gtr-tile{display:flex;flex-direction:column;gap:8px}
.gtr-tile .gtr-top{display:flex;justify-content:space-between;align-items:baseline;gap:8px}
.gtr-rank{font-size:11.5px;color:var(--g-dim);white-space:nowrap}
.gtr-big{font-size:32px;font-weight:500;line-height:1;font-variant-numeric:tabular-nums}
.gtr-big small{font-size:12px;font-weight:400;color:var(--g-dim);margin-left:6px}
.gtr-vs{font-size:12.5px;font-variant-numeric:tabular-nums}
.gtr-cap{font-size:10.5px;letter-spacing:.08em;text-transform:uppercase;color:var(--g-dim);margin:2px 0 -4px}
.gtr-strip{display:block;overflow:visible}
.gtr-strip text{font-family:inherit}
.gtr-strip .gtr-dot{cursor:pointer}
.gtr-leg{display:flex;flex-wrap:wrap;gap:3px 12px;font-size:11px;color:var(--g-dim);margin:-2px 0 2px}
.gtr-leg span{display:inline-flex;align-items:center;gap:5px}
.gtr-rel{display:grid;gap:5px;margin:8px 0 0;font-size:12.5px}
.gtr-rel div{display:flex;justify-content:space-between;gap:8px;align-items:baseline;border-top:1px solid var(--g-line);padding-top:5px}
.gtr-rel dt{color:var(--g-dim);margin:0}
.gtr-rel dd{margin:0;text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
.gtr-rel dd small{display:block;font-size:11px;color:var(--g-dim)}
.gtr-tag{font-size:10.5px;padding:1px 6px;border-radius:2px;margin-left:6px;border:1px solid var(--g-line2);color:var(--g-dim)}
.gtr-tag.gtr-better{border-color:var(--gtr-beat);color:var(--g-acc)}
.gtr-tile.gtr-avg .gtr-big{color:var(--g-dim)}
.gtr-foot{font-size:10.5px;color:var(--g-dim);border-top:1px solid var(--g-line);padding-top:9px;margin-top:auto;display:flex;justify-content:space-between;gap:10px;line-height:1.45}
.gtr-cards{display:grid;gap:14px;grid-template-columns:repeat(auto-fill,minmax(290px,1fr))}
.gtr-card{display:flex;flex-direction:column;gap:10px;padding:16px 17px 13px}
.gtr-card .gtr-top{display:flex;justify-content:space-between;align-items:flex-start;gap:12px}
.gtr-card .gtr-nm{font-weight:600;font-size:14.5px;line-height:1.3}
.gtr-card .gtr-src{font-size:10.5px;letter-spacing:.06em;text-transform:uppercase;color:var(--g-dim);margin-top:5px}
.gtr-card .gtr-val{text-align:right;white-space:nowrap}
.gtr-card .gtr-val b{display:block;font-size:21px;font-weight:500;line-height:1}
.gtr-card .gtr-val small{font-size:11px;color:var(--g-dim)}
.gtr-card .gtr-read{font-size:12.5px;color:var(--g-dim);line-height:1.5}
.gtr-card .gtr-lab{font-size:11px;color:var(--g-dim);margin:2px 0 -4px}
.gtr-pg{display:grid;grid-template-columns:56px repeat(4,minmax(0,1fr)) 4px repeat(4,minmax(0,1fr)) 4px repeat(4,minmax(0,1fr));gap:3px 2px;align-items:center}
.gtr-pg .gtr-ml{font-size:12px;color:var(--g-dim)}
.gtr-pg .gtr-sp{width:4px}
.gtr-pg .gtr-nil{grid-column:2 / -1;font-size:11.5px;color:var(--g-dim);font-style:italic;padding:2px 0}
.gtr-pg .gtr-yr{grid-column:span 4;font-size:10px;color:var(--g-dim);text-align:center;white-space:nowrap;border-top:1px solid var(--g-line);padding-top:3px;letter-spacing:.04em}
.gtr-none{font-size:12.5px;color:var(--g-dim);font-style:italic;margin:0}
.gtr-basis{font-size:11px;color:var(--g-dim);line-height:1.4}
.gtr-pg .gtr-c{display:block;width:100%;max-width:18px;aspect-ratio:1;justify-self:center;border:0;padding:0;background:none;cursor:pointer}
.gtr-pg .gtr-c svg{display:block;width:100%;height:100%}
.gtr-pg .gtr-c:focus-visible,.gtr-sw button:focus-visible{outline:2px solid var(--g-acc);outline-offset:2px}
.gtr-bar{display:flex;gap:2px;height:22px;background:var(--g-panel);border:1px solid var(--g-line);border-radius:2px;padding:2px}
.gtr-bar i{display:flex;align-items:center;justify-content:center;font-style:normal;font-size:11px;border-radius:2px;overflow:hidden;white-space:nowrap}
.gtr-bar i.gtr-k{background:var(--gtr-beat);color:var(--gtr-beat-ink)}.gtr-bar i.gtr-q{background:var(--gtr-on);color:var(--gtr-on-ink)}.gtr-bar i.gtr-f{background:var(--gtr-fy);color:#2C3035}
.gtr-fyb{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:4px 10px;align-items:start}
.gtr-fyb .gtr-h{font-size:11px;color:var(--g-dim);text-align:center}
.gtr-fyc{font-size:11.5px;color:var(--g-dim);text-align:center;line-height:1.35}
.gtr-fyc.gtr-open{opacity:.55}
.gtr-fyc .gtr-v{font-size:13px;color:var(--g-paper);font-variant-numeric:tabular-nums}
.gtr-fyc .gtr-wh{display:block;font-size:10.5px;color:var(--g-dim);margin:1px 0 3px;letter-spacing:.01em}
.gtr-bkey{display:flex;flex-wrap:wrap;gap:4px 14px;font-size:11.5px;color:var(--g-dim);margin:6px 0 2px}
.gtr-bkey span{display:inline-flex;align-items:center;gap:5px;white-space:nowrap}
.gtr-bkey b{color:var(--g-paper);font-weight:500;font-variant-numeric:tabular-nums}
.gtr-bkey i{display:inline-block;width:10px;height:10px;border-radius:2px}
.gtr-bkey i.gtr-k{background:var(--gtr-beat)}.gtr-bkey i.gtr-q{background:var(--gtr-on)}.gtr-bkey i.gtr-f{background:var(--gtr-fy)}
.gtr-trk{position:relative;height:12px;margin:3px 0 5px}
.gtr-trk::before{content:"";position:absolute;left:0;right:0;top:50%;height:1px;background:var(--g-line)}
.gtr-trk::after{content:"";position:absolute;left:50%;top:-3px;bottom:-3px;width:1px;background:var(--g-line2)}
.gtr-trk b{position:absolute;top:1px;height:10px;border-radius:2px}
.gtr-more{border-top:1px solid var(--g-line);padding-top:6px}
.gtr-more>summary{list-style:none;cursor:pointer;min-height:44px;display:flex;align-items:center;gap:10px;font-size:13px;color:var(--g-acc);font-weight:500}
.gtr-more>summary::-webkit-details-marker,.gtr-all>summary::-webkit-details-marker{display:none}
.gtr-more>summary::before{content:"\\25B8";transition:transform .15s}
.gtr-more[open]>summary::before{transform:rotate(90deg)}
.gtr-all>summary{list-style:none;cursor:pointer;min-height:44px;display:flex;align-items:center;font-size:13px;font-weight:500;color:var(--g-acc)}
.gtr-sw{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 10px}
.gtr-sw button{min-height:36px;padding:0 12px;border:1px solid var(--g-line);background:transparent;color:var(--g-dim);border-radius:2px;font-size:12.5px;font-weight:500;font-family:inherit;cursor:pointer}
.gtr-sw button[aria-pressed="true"]{border-color:var(--g-acc);color:var(--g-paper)}
.gtr-fig{position:relative;height:250px;margin:0 0 6px}
.gtr-fig>svg{position:absolute;inset:0;width:100%;height:100%;overflow:visible}
.gtr-fig text{font-size:11px;fill:var(--g-dim)}
.gtr-tbl{overflow-x:auto;border:1px solid var(--g-line);background:var(--g-panel)}
.gtr-tbl table{border-collapse:collapse;width:100%;min-width:760px;font-size:13px}
.gtr-tbl th{font-size:10.5px;letter-spacing:.08em;text-transform:uppercase;color:var(--g-dim);font-weight:500;text-align:left;padding:9px 12px;border-bottom:1px solid var(--g-line)}
.gtr-tbl td{padding:8px 12px;border-bottom:1px solid var(--g-line);vertical-align:top;line-height:1.5}
.gtr-tbl .gtr-n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.gtr-method{font-size:13px;color:var(--g-dim);line-height:1.6;max-width:78ch}
.gtr-method code{font-size:12px;color:var(--g-paper)}
#gtr-tip{position:fixed;z-index:70;max-width:300px;background:var(--kb-3d4f58,#3D4F58);border:1px solid var(--line-bright,var(--slate,#5C707B));border-radius:var(--radius,2px);padding:9px 12px;font-size:12.5px;line-height:1.45;color:var(--paper);pointer-events:none;display:none}
#gtr-tip b{font-weight:600}#gtr-tip .gtr-s{display:block;margin-top:6px;font-size:11.5px;color:var(--paper-dim,var(--dim))}
@media (max-width:560px){.gtr-fig{height:220px}}
@media (prefers-reduced-motion:reduce){.gtr *{transition:none!important}}
`;

function gtrGlyph(c){
  if(!c) return '';
  let s = '<svg viewBox="0 0 20 20" aria-hidden="true">';
  if(c.out === 'beat') s += '<rect x="1" y="1" width="18" height="18" rx="2" fill="var(--gtr-beat)"/><path d="M10 5.2 14.6 13.6H5.4Z" fill="var(--gtr-beat-ink)"/>';
  else if(c.out === 'on') s += '<rect x="1" y="1" width="18" height="18" rx="2" fill="var(--gtr-on)"/><path d="M5.6 10.4 8.7 13.4 14.4 6.9" fill="none" stroke="var(--gtr-on-ink)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>';
  else if(c.out === 'short') s += '<rect x="1.75" y="1.75" width="16.5" height="16.5" rx="2" fill="none" stroke="var(--g-dim)" stroke-width="1.5"/><path d="M10 14.6 14.6 6.4H5.4Z" fill="var(--g-dim)"/>';
  else s += '<rect x="1.75" y="1.75" width="16.5" height="16.5" rx="2" fill="none" stroke="var(--g-line2)" stroke-width="1.25" stroke-dasharray="3 2.5"/>';
  if(!c.ver) s += '<circle cx="16.6" cy="3.4" r="2.6" fill="var(--g-ink)" stroke="var(--g-paper)" stroke-width="1.1"/>';
  return s + '</svg>';
}
function gtrTipCell(b, m, c){
  const lab = m === 'volume' ? b.vol_label : 'Gross margin';
  const g = c.gap != null ? ' (' + GTR_OUT[c.out] + ', ' + (m === 'volume' ? gtrSgn(c.gap, 1) + '%' : gtrSgn(c.gap, 2) + ' pt') + ')' : ' (' + GTR_OUT[c.out] + ')';
  return '<b>' + gtrEsc(b.name) + ' &middot; ' + gtrEsc(c.fq) + '</b>' + (c.pe ? ' <span style="opacity:.75">(ended ' + gtrEsc(c.pe) + ')</span>' : '') + '<br>' + gtrEsc(lab) + '<br>Promised ' + gtrEsc(c.promised)
    + '<br>Reported ' + gtrEsc(c.reported) + gtrEsc(g) + '<span class="gtr-s">Promise: ' + gtrEsc(c.src_g)
    + (c.src_a ? '<br>Result: ' + gtrEsc(c.src_a) : '') + (c.ver ? '' : '<br>Source check pending. ' + gtrEsc(c.note)) + '</span>';
}
function gtrLegend(){
  const g = o => gtrGlyph({out: o, ver: true});
  return '<div class="gtr-legend"><span>' + g('beat') + 'Beat the promise</span><span>' + g('on') + 'On target</span><span>' + g('short')
    + 'Fell short</span><span>' + g('pending') + 'Not reported yet</span><span>' + gtrGlyph({out: 'pending', ver: false}).replace('stroke-dasharray="3 2.5"', 'stroke="none"') + 'Source check pending</span></div>';
}
function gtrGrid(b, T){
  if(!b.promises && !(b.rows.volume || []).some(Boolean)) return '<p class="gtr-none">Gives no next-quarter guidance. Scored on its full-year forecasts below.</p>';
  // Columns group by calendar year (a year can be partial at either end of the 12-quarter window)
  const yl = (T && T.col_labels) || [], runs = [];
  yl.forEach((c, i) => { if(i && c.y === yl[i - 1].y) runs[runs.length - 1].n++; else runs.push({y: c.y, n: 1}); });
  const brk = i => yl.length ? (i > 0 && yl[i] && yl[i - 1] && yl[i].y !== yl[i - 1].y) : (i && i % 4 === 0);
  const cols = runs.length ? '56px ' + runs.map(r => 'repeat(' + r.n + ',minmax(0,1fr))').join(' 4px ') : '';
  let h = '<div class="gtr-pg"' + (cols ? ' style="grid-template-columns:' + cols + '"' : '') + '>';
  ['volume', 'margin'].forEach(m => {
    const cells = b.rows[m] || [];
    h += '<span class="gtr-ml">' + (m === 'volume' ? gtrVolWord(b) : 'Margin') + '</span>';
    if(!cells.some(Boolean)){ h += '<span class="gtr-nil">' + (m === 'margin' ? 'No numeric margin guidance' : 'No next-quarter guidance') + '</span>'; return; }
    cells.forEach((c, i) => {
      if(brk(i)) h += '<span class="gtr-sp"></span>';
      h += c ? '<button type="button" class="gtr-c" data-gtr-tip="' + gtrEsc(gtrTipCell(b, m, c)) + '" aria-label="' + gtrEsc(b.name + ' ' + c.fq + ' ' + m + ': ' + GTR_OUT[c.out]) + '">' + gtrGlyph(c) + '</button>' : '<span></span>';
    });
  });
  if(runs.length){
    h += '<span></span>';
    runs.forEach((r, k) => { if(k) h += '<span class="gtr-sp"></span>'; h += '<span class="gtr-yr" style="grid-column:span ' + r.n + '">' + gtrEsc(r.y) + '</span>'; });
  }
  return h + '</div>';
}
function gtrBar(b){
  const p = {kept: b.parts.kept || 0, volume: b.parts.volume || 0, margin: b.parts.margin || 0, full_year: b.parts.full_year || 0}, q = +(p.volume + p.margin).toFixed(1);
  const seg = (cls, v, lab) => v > 0 ? '<i class="' + cls + '" style="width:' + v + '%" title="' + gtrEsc(lab + ': ' + v.toFixed(1) + ' points') + '">' + (v >= 7 ? v.toFixed(0) : '') + '</i>' : '';
  // Each part's maximum: its weight, scaled up when a builder has no number for another part
  const W = {kept: 40, volume: 20, margin: 20, full_year: 20}, has = k => b.parts[k] != null;
  const sc = 100 / Object.keys(W).filter(has).reduce((a, k) => a + W[k], 0);
  const mx = {kept: has('kept') ? W.kept * sc : 0, q: ((has('volume') ? W.volume : 0) + (has('margin') ? W.margin : 0)) * sc, full_year: has('full_year') ? W.full_year * sc : 0};
  const key = (cls, v, m, lab) => m ? '<span><i class="' + cls + '"></i>' + lab + ' <b>' + v.toFixed(0) + '</b> of ' + m.toFixed(0) + '</span>' : '';
  return '<div class="gtr-bar" role="img" aria-label="' + gtrEsc(b.name + ' index ' + b.score + ': kept ' + p.kept + ', close each quarter ' + q + ', full-year ' + p.full_year) + '">'
    + seg('gtr-k', p.kept, 'Kept the promise') + seg('gtr-q', q, 'Close each quarter') + seg('gtr-f', p.full_year, 'Full-year forecast held') + '</div>'
    + '<div class="gtr-bkey">' + key('gtr-k', p.kept, mx.kept, 'Kept the promise') + key('gtr-q', q, mx.q, 'Close each quarter') + key('gtr-f', p.full_year, mx.full_year, 'Full year') + '</div>';
}
function gtrFyBars(b){
  // This builder's last three fiscal years, skipping a year that has only its first forecast so far.
  const rows = b.fy.filter(f => !(f.open && f.path.length < 2)).slice(-3), years = rows.map(f => f.fy);
  const cell = f => {
    if(!f) return '<div class="gtr-fyc"></div>';
    const w = Math.min(Math.abs(f.gap), 16) / 16 * 50, pos = f.gap >= 0;
    const txt = f.open ? 'first ' + f.first + ', latest ' + f.latest + ' (open)' : f.first + ' forecast, ended ' + f.final;
    return '<div class="gtr-fyc' + (f.open ? ' gtr-open' : '') + '"><div class="gtr-trk"><b style="' + (pos ? 'left:50%' : 'right:50%') + ';width:' + w.toFixed(1)
      + '%;background:var(' + (pos ? '--gtr-beat' : '--gtr-on') + ')"></b></div><span class="gtr-v">' + gtrSgn(f.gap, 1) + '%</span>' + (f.open ? ' so far' : '')
      + (f.where ? '<span class="gtr-wh">' + (f.where === 'in' ? 'inside' : f.where) + ' the range</span>' : '<br>') + gtrEsc(txt) + '</div>';
  };
  return '<div class="gtr-fyb">' + years.map(y => '<span class="gtr-h">' + gtrEsc(y) + '</span>').join('') + rows.map(cell).join('') + '</div>';
}
const GTR_SCORE_LEGEND = '<div class="gtr-legend"><span><i style="background:var(--gtr-beat)"></i>Kept the promise (up to 40)</span><span><i style="background:var(--gtr-on)"></i>Close each quarter (up to 40)</span><span><i style="background:var(--gtr-fy)"></i>Full-year forecast held (up to 20)</span></div>';

// Where one builder sits among all of them: a labeled strip zoomed to the range the
// scores actually span (whole tens), the average marked, a key under it. Tap a circle
// for that builder.
function gtrStrip(b, T){
  const B = T.builders, A = T.avg, n = B.length, vals = B.map(o => o.score).concat([A.score]);
  let lo = Math.max(0, Math.floor(Math.min(...vals) / 10) * 10), hi = Math.min(100, Math.ceil(Math.max(...vals) / 10) * 10);
  if(hi - lo < 20){ hi = Math.min(100, lo + 20); lo = Math.max(0, hi - 20); }
  const X = v => 10 + (v - lo) / (hi - lo) * 250;
  const tip = o => gtrEsc('<b>' + gtrEsc(o.name) + '</b><br>Index ' + o.score.toFixed(1) + ' &middot; #' + o.rank + ' of ' + n + '<br>' + gtrSgn(o.score - A.score, 1) + ' vs the average of ' + A.score.toFixed(1));
  let s = '<div class="gtr-cap">All ' + n + ' builders, index ' + lo + ' to ' + hi + '</div><svg class="gtr-strip" viewBox="0 0 270 50" width="100%" role="img" aria-label="' + gtrEsc(b.name + ' at ' + b.score.toFixed(1) + ', #' + b.rank + ' of ' + n + '; average ' + A.score.toFixed(1)) + '">';
  for(let v = lo; v <= hi; v += 10) s += '<line x1="' + X(v) + '" x2="' + X(v) + '" y1="22" y2="30" stroke="var(--g-line)" stroke-width="1"/><text x="' + X(v) + '" y="44" font-size="9.5" fill="var(--g-dim)" text-anchor="middle">' + v + '</text>';
  s += '<line x1="10" x2="260" y1="26" y2="26" stroke="var(--g-line)" stroke-width="2" stroke-linecap="round"/>'
    + '<line x1="' + X(A.score) + '" x2="' + X(A.score) + '" y1="4" y2="33" stroke="var(--g-dim)" stroke-width="1" stroke-dasharray="2 2"/>'
    + '<text x="' + (X(A.score) + (A.score > (lo + hi) / 2 + 12 ? -4 : 4)) + '" y="10" font-size="9.5" fill="var(--g-dim)" text-anchor="' + (A.score > (lo + hi) / 2 + 12 ? 'end' : 'start') + '">avg ' + A.score.toFixed(1) + '</text>';
  B.filter(o => o !== b).forEach(o => { s += '<circle class="gtr-dot" data-gtr-tip="' + tip(o) + '" cx="' + X(o.score).toFixed(1) + '" cy="26" r="3.5" fill="var(--g-panel)" stroke="var(--g-line2)" stroke-width="1.5"/>'; });
  s += '<circle class="gtr-dot" data-gtr-tip="' + tip(b) + '" cx="' + X(b.score).toFixed(1) + '" cy="26" r="6.5" fill="var(--g-acc)" stroke="var(--g-panel)" stroke-width="2"/></svg>';
  return s + '<div class="gtr-leg"><span><svg width="12" height="12" aria-hidden="true"><circle cx="6" cy="6" r="5" fill="var(--g-acc)"/></svg>' + gtrEsc(b.name) + '</span>'
    + '<span><svg width="10" height="10" aria-hidden="true"><circle cx="5" cy="5" r="3.5" fill="none" stroke="var(--g-line2)" stroke-width="1.5"/></svg>the other ' + (n - 1) + '</span>'
    + '<span><svg width="6" height="12" aria-hidden="true"><line x1="3" x2="3" y1="0" y2="12" stroke="var(--g-dim)" stroke-dasharray="2 2"/></svg>average</span></div>';
}
function gtrTiles(T){
  const A = T.avg, B = T.builders, n = B.length;
  const cmp = (v, a, lower) => Math.abs(v - a) < 1e-9 ? 'level' : ((lower ? v < a : v > a) ? 'better' : 'worse');
  const tag = c => '<span class="gtr-tag gtr-' + c + '">' + (c === 'level' ? 'at avg' : c + ' than avg') + '</span>';
  let h = '<div class="gtr-tiles">';
  B.forEach(b => {
    const dv = b.score - A.score;
    h += '<div class="gtr-box gtr-tile"><div class="gtr-top"><span class="gtr-t">' + gtrEsc(b.name) + '</span><span class="gtr-rank">#' + b.rank + ' of ' + n + '</span></div>'
      + '<div class="gtr-big">' + b.score.toFixed(1) + '<small>index</small></div>' + (b.basis ? '<div class="gtr-basis">' + gtrEsc(b.basis) + '</div>' : '')
      + '<div class="gtr-vs" style="color:' + (dv >= 0 ? 'var(--g-acc)' : 'var(--g-dim)') + '">' + gtrSgn(dv, 1) + ' vs the ' + n + '-builder average of ' + A.score.toFixed(1) + '</div>'
      + gtrStrip(b, T)
      + '<dl class="gtr-rel">' + GTR_METRICS.map(m => { const v = b[m.k], av = A[m.a]; if(v == null || av == null) return '';
          return '<div><dt>' + m.lab + '</dt><dd>' + v.toFixed(m.d) + m.u + tag(cmp(v, av, m.lower)) + '<small>avg ' + av.toFixed(m.d) + m.u + '</small></dd></div>'; }).join('') + '</dl></div>';
  });
  h += '<div class="gtr-box gtr-tile gtr-avg"><div class="gtr-top"><span class="gtr-t">' + n + '-builder average</span><span class="gtr-rank">composite</span></div><div class="gtr-big">' + A.score.toFixed(1) + '<small>index</small></div>'
    + '<div class="gtr-vs" style="color:var(--g-dim)">' + A.kept_pct + '% of all promises kept</div><dl class="gtr-rel">'
    + GTR_METRICS.slice(1).map(m => A[m.a] == null ? '' : '<div><dt>' + m.lab + '</dt><dd>' + A[m.a].toFixed(m.d) + m.u + '</dd></div>').join('')
    + '</dl><div class="gtr-foot"><span>Builders with no number for a part are averaged without it.</span></div></div>';
  return h + '</div>';
}
function gtrCards(T){
  return gtrLegend() + '<div class="gtr-cards">' + T.builders.map(b => '<article class="gtr-box gtr-card"><div class="gtr-top"><div><div class="gtr-nm">' + gtrEsc(b.name) + '</div><div class="gtr-src">'
    + (b.promises ? 'Kept ' + b.kept + ' of ' + b.promises + ' &middot; ' : '') + gtrEsc(b.label) + '</div></div><div class="gtr-val"><b>' + b.score.toFixed(1) + '</b><small>index of 100</small></div></div>'
    + gtrGrid(b, T) + gtrBar(b) + '<div class="gtr-lab">Full-year forecast: final result vs the first guide\'s midpoint</div>' + gtrFyBars(b)
    + '<div class="gtr-read">' + gtrEsc(b.finding) + '</div><div class="gtr-foot"><span>FY ends ' + gtrEsc(b.fye) + (b.note ? ' &middot; ' + gtrEsc(b.note) : '') + '</span><span>' + T.builders.length + '-builder avg ' + T.avg.score.toFixed(1) + '</span></div></article>').join('')
    + '</div><div style="margin-top:12px">' + GTR_SCORE_LEGEND + '</div>';
}
function gtrAnalyst(T){
  const B = T.builders;
  const btns = (id, extra) => '<div class="gtr-sw" data-gtr-sw="' + id + '">' + B.map((b, i) => '<button type="button" data-v="' + i + '" aria-pressed="' + (i ? 'false' : 'true') + '">' + gtrEsc(b.name) + '</button>').join('') + '</div>' + (extra || '');
  let h = '<div class="gtr-blk"><div class="gtr-subh">The numbers behind the index</div><div class="gtr-tbl"><table><thead><tr><th>Builder</th><th class="gtr-n">Index</th><th class="gtr-n">Kept pts</th><th class="gtr-n">Quarter pts</th><th class="gtr-n">Full-year pts</th><th class="gtr-n">Met or beaten</th><th class="gtr-n">Beat / on / short</th><th class="gtr-n">Volume miss</th><th class="gtr-n">Margin miss</th><th class="gtr-n">Lean, volume</th><th class="gtr-n">Lean, margin</th><th>Full-year gap by year</th></tr></thead><tbody>'
    + B.map(b => { const qp = b.parts.volume == null && b.parts.margin == null ? null : (b.parts.volume || 0) + (b.parts.margin || 0); return '<tr><td>' + gtrEsc(b.name) + '</td><td class="gtr-n">' + b.score.toFixed(1) + '</td><td class="gtr-n">' + gtrNum(b.parts.kept, 1) + '</td><td class="gtr-n">' + gtrNum(qp, 1)
      + '</td><td class="gtr-n">' + gtrNum(b.parts.full_year, 1) + '</td><td class="gtr-n">' + (b.promises ? b.kept + ' of ' + b.promises : 'n/a') + '</td><td class="gtr-n">' + (b.promises ? b.beat + ' / ' + b.on + ' / ' + b.short : 'n/a')
      + '</td><td class="gtr-n">' + gtrNum(b.vol_gap, 1, '%') + '</td><td class="gtr-n">' + gtrNum(b.gm_gap, 2, ' pt') + '</td><td class="gtr-n">' + gtrSgnN(b.lean_vol, 1, '%') + '</td><td class="gtr-n">' + gtrSgnN(b.lean_gm, 2, ' pt') + '</td><td>'
      + b.fy.map(f => gtrEsc(f.fy) + ' ' + gtrSgn(f.gap, 1) + '%' + (f.open ? ' open' : '')).join(', ') + '</td></tr>'; }).join('') + '</tbody></table></div></div>';
  h += '<div class="gtr-blk"><div class="gtr-subh">Promised range against the result</div>' + btns('rc-b', '<div class="gtr-sw" data-gtr-sw="rc-m"><button type="button" data-v="volume" aria-pressed="true">Homes or revenue</button><button type="button" data-v="margin" aria-pressed="false">Gross margin</button></div>')
    + '<div class="gtr-fig" data-gtr-rc="0:volume"></div><p class="gtr-note">Band: the promised range (a tick where the builder gave a single number). Dot: the reported result, gold above, slate inside, hollow below. Quarters are labeled by the calendar quarter they end in. Tap a quarter for its sources.</p></div>';
  h += '<div class="gtr-blk"><div class="gtr-subh">How each full-year forecast moved</div>' + btns('fp-b') + '<div class="gtr-fig" data-gtr-fp="0"></div><p class="gtr-note">Each line is one fiscal year: the forecast midpoint after every update, as a change from the first forecast, ending at the final count. A hollow end means the year is still open.</p></div>';
  h += '<div class="gtr-blk"><div class="gtr-subh">Every promise and its source</div><details class="gtr-all"><summary>Show all ' + T.ledger.length + ' promises</summary><div class="gtr-tbl"><table><thead><tr><th>Builder</th><th>Quarter</th><th>Metric</th><th>Promised</th><th>Reported</th><th>Promise source</th><th>Result source</th><th>Checked</th></tr></thead><tbody>'
    + T.ledger.map(r => '<tr>' + r.map((v, j) => '<td' + (j === 3 || j === 4 ? ' class="gtr-n"' : '') + '>' + gtrEsc(v) + '</td>').join('') + '</tr>').join('') + '</tbody></table></div></details></div>';
  h += '<div class="gtr-blk gtr-method"><div class="gtr-subh">How the index works</div><p>Index = 40 &times; share of promises met or beaten + 20 &times; volume accuracy + 20 &times; margin accuracy + 20 &times; full-year accuracy. Volume accuracy is 1 minus the average miss from the promised midpoint over 10%; margin accuracy is 1 minus the average miss over 1.0 point; full-year accuracy compares the first full-year forecast with the final count, finished years only. A beat counts as a miss in the accuracy terms, so guiding low on purpose costs points; the signed average (lean) is shown on its own so that habit stays visible.</p>'
    + '<p>Builders guide different things. Where a builder gives no number for a part (no next-quarter guidance, or no margin figure), that part is left out and the rest are scaled up to 100, so each builder is judged on the promises it actually makes; its card says when that applies. Fiscal years differ, so quarters are lined up by the calendar quarter they end in, and next-quarter promises are scored over the last 12 calendar quarters shown in the grids. A builder is ranked once it has four scored next-quarter promises or two finished years. The set is every public homebuilder with California operations.</p>'
    + '<p>Every figure comes from an SEC filing, a company release or a verbatim call transcript; ' + T.unverified + ' of ' + T.ledger.length + ' rows still await a primary-source check and are marked. The data is <code>guidance.json</code> in the board’s repository, checked ' + gtrEsc(T.updated) + '. Operating guidance only: not a stock call and not investment advice.</p></div>';
  return h;
}
// Whole body of the section. Empty when the nightly run has not scored yet.
// themed: the page has a light mode (the board); the app is always dark.
function gtrHtml(opts){
  const T = D && D.track_record;
  if(!T || !T.builders || !T.builders.length) return '';
  const n = T.builders.length;
  return '<div class="gtr' + (opts && opts.themed ? ' gtr-themed' : '') + '">' + (T.headline ? '<p class="gtr-head">' + gtrEsc(T.headline) + '</p>' : '')
    + '<p class="gtr-sub">' + n + '-builder average index ' + T.avg.score.toFixed(1) + ' of 100; ' + T.avg.kept_pct + '% of promises met or beaten.</p>'
    + '<div class="gtr-blk"><div class="gtr-subh">How the builders compare</div>' + gtrTiles(T) + '</div>'
    + '<div class="gtr-blk"><div class="gtr-subh">Builder by builder</div>' + gtrCards(T) + '</div>'
    + '<details class="gtr-more"><summary>For the analysts: the full data</summary><div style="padding-top:8px">' + gtrAnalyst(T) + '</div></details>'
    + '<p class="gtr-note" style="margin-top:18px">Covers every public homebuilder with California operations. Land bankers come next: Millrose (an AFFO run rate) and Forestar (lots delivered and revenue), scored on their own promises with their own average.</p></div>';
}

function gtrRange(el){
  const T = D.track_record, [bi, m] = el.dataset.gtrRc.split(':'), b = T.builders[+bi]; if(!b) return;
  const cs = (b.rows[m] || []).map((c, i) => c ? Object.assign({i}, c) : null).filter(Boolean);
  const W = el.clientWidth, H = el.clientHeight; if(!W || !H) return;
  if(!cs.length){ el.innerHTML = '<p class="gtr-none" style="padding-top:90px;text-align:center">' + gtrEsc(b.name) + (m === 'margin' ? ' gives no numeric margin guidance.' : ' gives no next-quarter guidance.') + '</p>'; return; }
  const nc = b.rows[m].length, small = W < 520, L = small ? 34 : 46, R = 8, T0 = 10, Bm = 22;
  const vals = cs.flatMap(c => [c.lo, c.hi, c.act]).filter(v => v != null);
  let lo = Math.min(...vals), hi = Math.max(...vals); const pad = (hi - lo) * .12 || 1; lo -= pad; hi += pad;
  const cw = (W - L - R) / nc, x = i => L + (i + .5) * cw, y = v => T0 + (hi - v) / (hi - lo) * (H - T0 - Bm);
  const fv = v => m === 'margin' ? v.toFixed(1) + '%' : (b.vol_unit === 'usd_b' ? '$' + v.toFixed(2) + 'B' : b.vol_unit === 'usd_m' ? '$' + v.toFixed(0) + 'M' : (v / 1000).toFixed(1) + 'k');
  let s = '';
  for(let k = 0; k <= 3; k++){ const v = lo + (hi - lo) * k / 3; s += '<line x1="' + L + '" x2="' + (W - R) + '" y1="' + y(v) + '" y2="' + y(v) + '" stroke="var(--g-line)"/><text x="' + (L - 6) + '" y="' + (y(v) + 4) + '" text-anchor="end">' + fv(v) + '</text>'; }
  const bw = Math.max(6, cw * .5);
  cs.forEach(c => {
    const cx = x(c.i);
    if(c.lo === c.hi) s += '<line x1="' + (cx - bw / 2) + '" x2="' + (cx + bw / 2) + '" y1="' + y(c.lo) + '" y2="' + y(c.lo) + '" stroke="var(--g-line2)" stroke-width="2"/>';
    else s += '<rect x="' + (cx - bw / 2) + '" y="' + y(c.hi) + '" width="' + bw + '" height="' + Math.max(2, y(c.lo) - y(c.hi)) + '" rx="2" fill="var(--g-line)" stroke="var(--g-line2)"/>';
    if(c.act != null){
      const f = c.out === 'beat' ? 'var(--gtr-beat)' : c.out === 'on' ? 'var(--gtr-on)' : 'var(--g-panel)';
      s += '<circle cx="' + cx + '" cy="' + y(c.act) + '" r="' + (small ? 4.5 : 5.5) + '" fill="' + f + '" stroke="' + (c.out === 'beat' ? 'var(--g-panel)' : 'var(--g-paper)') + '" stroke-width="' + (c.out === 'beat' ? 2 : 1.6) + '"/>';
    }
    s += '<rect x="' + (cx - cw / 2) + '" y="' + T0 + '" width="' + cw + '" height="' + (H - T0 - Bm) + '" fill="transparent" data-gtr-tip="' + gtrEsc(gtrTipCell(b, m, c)) + '"/>';
    const cl = (T.col_labels || [])[c.i] || {y: '', q: ''}, lab = cw >= 66 ? 'Q' + cl.q + ' ' + cl.y : 'Q' + cl.q + ' ’' + String(cl.y).slice(2);
    if(cw >= 40 || c.i % 2 === 0) s += '<text x="' + cx + '" y="' + (H - 6) + '" text-anchor="middle">' + lab + '</text>';
  });
  el.innerHTML = '<svg role="img" aria-label="' + gtrEsc(b.name + ' ' + m + ': promised ranges and results') + '">' + s + '</svg>';
}
function gtrPath(el){
  const b = D.track_record.builders[+el.dataset.gtrFp]; if(!b) return;
  const W = el.clientWidth, H = el.clientHeight; if(!W || !H) return;
  const small = W < 520, L = small ? 36 : 44, R = small ? 58 : 84, T0 = 12, Bm = 22;
  const ser = b.fy.map(f => ({f, pts: f.path.map(p => p.pct).concat(f.open ? [] : [f.gap])})).filter(z => z.pts.length);
  const all = ser.flatMap(z => z.pts).concat([0]), lo = Math.min(...all) - 2, hi = Math.max(...all) + 2;
  const n = Math.max(...ser.map(z => z.pts.length)), x = i => L + i * (W - L - R) / Math.max(1, n - 1), y = v => T0 + (hi - v) / (hi - lo) * (H - T0 - Bm);
  const inks = ['var(--gtr-fy)', 'var(--gtr-on)', 'var(--gtr-beat)', 'var(--g-paper)'];
  let s = '<line x1="' + L + '" x2="' + (W - R) + '" y1="' + y(0) + '" y2="' + y(0) + '" stroke="var(--g-line2)"/><text x="' + (L - 6) + '" y="' + (y(0) + 4) + '" text-anchor="end">0%</text>';
  [lo + 1, hi - 1].forEach(v => { s += '<text x="' + (L - 6) + '" y="' + (y(v) + 4) + '" text-anchor="end">' + gtrSgn(v, 0) + '%</text>'; });
  const fin = ser.some(z => !z.f.open && z.pts.length === n);
  for(let i = 0; i < n; i++) s += '<text x="' + x(i) + '" y="' + (H - 6) + '" text-anchor="middle">' + (i === 0 ? 'first' : (i === n - 1 && fin) ? 'final' : (small ? i : 'update ' + i)) + '</text>';
  const used = [];
  ser.forEach((z, k) => {
    const c = inks[k % inks.length], p = z.pts;
    s += '<polyline points="' + p.map((v, i) => x(i) + ',' + y(v)).join(' ') + '" fill="none" stroke="' + c + '" stroke-width="2" stroke-linejoin="round"/>';
    p.forEach((v, i) => { const last = i === p.length - 1; s += '<circle cx="' + x(i) + '" cy="' + y(v) + '" r="' + (last ? 5 : 3.5) + '" fill="' + (last && z.f.open ? 'var(--g-panel)' : c) + '" stroke="' + c + '" stroke-width="2"/>'; });
    let ly = y(p[p.length - 1]) + 4; while(used.some(u => Math.abs(u - ly) < 13)) ly += 13; used.push(ly);
    s += '<text x="' + (x(p.length - 1) + 9) + '" y="' + ly + '" style="fill:var(--g-paper)">' + gtrEsc(z.f.fy) + ' ' + gtrSgn(z.f.gap, 1) + '%' + (z.f.open && !small ? ' open' : '') + '</text>';
  });
  el.innerHTML = '<svg role="img" aria-label="' + gtrEsc(b.name + ' full-year forecast paths') + '">' + s + '</svg>';
}

// Call after the section's HTML is in the page. Safe to call on every re-render.
let GTR_RO = null;
function gtrMount(root){
  root = root || document;
  if(!document.getElementById('gtr-css')){
    const st = document.createElement('style'); st.id = 'gtr-css'; st.textContent = GTR_CSS; document.head.appendChild(st);
  }
  const box = root.querySelector ? root.querySelector('.gtr') : null;
  if(!box) return;
  const draw = () => { box.querySelectorAll('[data-gtr-rc]').forEach(gtrRange); box.querySelectorAll('[data-gtr-fp]').forEach(gtrPath); };
  if(GTR_RO) GTR_RO.disconnect();
  if(window.ResizeObserver){ GTR_RO = new ResizeObserver(draw); GTR_RO.observe(box); }
  box.querySelectorAll('details').forEach(d => d.addEventListener('toggle', draw));
  box.addEventListener('click', e => {
    const t = e.target.closest('.gtr-sw button'); if(!t) return;
    const g = t.parentElement, id = g.dataset.gtrSw;
    g.querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', String(x === t)));
    const blk = g.closest('.gtr-blk');
    if(id === 'rc-b' || id === 'rc-m'){ const f = blk.querySelector('[data-gtr-rc]'), p = f.dataset.gtrRc.split(':'); f.dataset.gtrRc = id === 'rc-b' ? t.dataset.v + ':' + p[1] : p[0] + ':' + t.dataset.v; gtrRange(f); }
    if(id === 'fp-b'){ const f = blk.querySelector('[data-gtr-fp]'); f.dataset.gtrFp = t.dataset.v; gtrPath(f); }
  });
  draw();
  gtrWireTip();
}
// One tooltip for the section: opens on tap (stays until the next tap or a
// scroll) or on hover where there is a mouse. Fixed position, so it never
// shifts the page.
let GTR_TIP_ON = false;
function gtrWireTip(){
  if(GTR_TIP_ON) return; GTR_TIP_ON = true;
  let tip = null, pinned = null;
  const el = () => tip || (tip = Object.assign(document.createElement('div'), {id: 'gtr-tip'}), tip.setAttribute('role', 'tooltip'), document.body.appendChild(tip), tip);
  const show = t => {
    const p = el(); p.innerHTML = t.getAttribute('data-gtr-tip'); p.style.display = 'block';
    const r = t.getBoundingClientRect(), w = p.offsetWidth, h = p.offsetHeight, vw = document.documentElement.clientWidth;
    p.style.left = Math.max(8, Math.min(r.left + r.width / 2 - w / 2, vw - w - 8)) + 'px';
    p.style.top = (r.top - h - 8 < 8 ? r.bottom + 8 : r.top - h - 8) + 'px';
  };
  const hide = () => { if(tip) tip.style.display = 'none'; pinned = null; };
  document.addEventListener('click', e => {
    const t = e.target.closest('[data-gtr-tip]');
    if(t){ if(pinned === t) hide(); else { pinned = t; show(t); } } else if(pinned) hide();
  });
  if(window.matchMedia && matchMedia('(hover:hover)').matches){
    document.addEventListener('mouseover', e => { const t = e.target.closest('[data-gtr-tip]'); if(t && !pinned) show(t); });
    document.addEventListener('mouseout', e => { if(!pinned && e.target.closest('[data-gtr-tip]')) hide(); });
  }
  document.addEventListener('keydown', e => { if(e.key === 'Escape') hide(); });
  addEventListener('scroll', hide, {passive: true});
}
