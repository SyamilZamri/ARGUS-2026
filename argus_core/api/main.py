from __future__ import annotations

from fastapi import FastAPI, Query, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel

from argus_core.engine.scanner import ArgusScanner
from argus_core.engine.regime import MarketRegimeAnalyzer
from argus_core.storage.sqlite_store import SQLiteStore
from argus_core.utils.watchlists import load_watchlists, save_user_watchlist, delete_user_watchlist
from argus_core.engine.outcome_tracker import OutcomeTracker
from argus_core.engine.candle_validator import CandleOutcomeValidator
from argus_core.engine.intraday_validator import IntradayOutcomeValidator
from argus_core.engine.ml_ranker import MLSignalRanker, MLTrainer
from argus_core.storage.ml_store import MLStore

VERSION = "4.0.0"
app = FastAPI(title="ARGUS Core App Mode", version=VERSION)

DASHBOARD_HTML = r'''
<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ARGUS Core V1.8</title>
<style>
:root{--bg:#08101f;--panel:#111b31;--panel2:#0c1428;--line:#263554;--muted:#91a3c8;--text:#eaf0ff;--accent:#7dd3fc;--good:#22c55e;--warn:#f59e0b;--bad:#ef4444;--violet:#c4b5fd}
*{box-sizing:border-box}body{margin:0;font-family:Inter,Segoe UI,Arial,sans-serif;background:linear-gradient(135deg,#050914,#0e1930);color:var(--text)}
header{padding:26px 34px 12px;display:flex;justify-content:space-between;gap:16px;align-items:flex-end}h1{margin:0;font-size:30px}.sub,.small{color:var(--muted);font-size:13px}.pill{border:1px solid var(--line);border-radius:999px;padding:8px 12px;color:var(--accent);background:#0b1326}
main{padding:16px 34px 42px}.panel{background:rgba(17,27,49,.92);border:1px solid var(--line);border-radius:22px;padding:18px;box-shadow:0 12px 35px rgba(0,0,0,.22);margin-bottom:16px}.controls{display:grid;grid-template-columns:160px 210px 1fr 90px 170px 140px;gap:12px;align-items:end}label{display:block;text-transform:uppercase;letter-spacing:.07em;color:var(--muted);font-size:12px;margin-bottom:6px}input,select,textarea{width:100%;padding:12px;border-radius:14px;border:1px solid var(--line);background:#0b1326;color:var(--text)}button{cursor:pointer;border:0;border-radius:14px;padding:12px 16px;font-weight:800;color:#07101d;background:linear-gradient(135deg,#7dd3fc,#a7f3d0)}button.ghost{background:#0b1326;color:var(--text);border:1px solid var(--line)}button.danger{background:#3b0b12;color:#fecaca;border:1px solid #7f1d1d}.status{min-height:22px;color:var(--muted);margin:12px 0}.cards{display:grid;grid-template-columns:repeat(7,1fr);gap:12px;margin-bottom:16px}.card{background:#0b1326;border:1px solid var(--line);border-radius:18px;padding:14px}.num{font-size:24px;font-weight:900;color:var(--accent)}.tabbar{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:14px}table{width:100%;border-collapse:separate;border-spacing:0 10px}th{text-align:left;color:var(--muted);font-size:12px;text-transform:uppercase;letter-spacing:.07em;padding:0 10px}td{background:#0b1326;border-top:1px solid var(--line);border-bottom:1px solid var(--line);padding:12px 10px;vertical-align:top}td:first-child{border-left:1px solid var(--line);border-radius:14px 0 0 14px;font-weight:800}td:last-child{border-right:1px solid var(--line);border-radius:0 14px 14px 0}.badge{display:inline-block;border-radius:999px;padding:5px 9px;font-size:12px;font-weight:900}.buy{background:var(--good);color:#052e16}.watch{background:var(--warn);color:#422006}.avoid{background:var(--bad);color:#450a0a}.neutral{background:#334155;color:#dbeafe}.regimeRiskOn{color:#86efac}.regimeNeutral{color:#93c5fd}.regimeCaution{color:#fbbf24}.regimeRiskOff{color:#fca5a5}.hidden{display:none}.mono{font-family:Consolas,monospace;white-space:pre-wrap}.grid2{display:grid;grid-template-columns:1fr 1fr;gap:16px}.footer{margin-top:14px;color:var(--muted);font-size:13px}
@media(max-width:1200px){.controls{grid-template-columns:1fr 1fr}.cards{grid-template-columns:repeat(2,1fr)}.grid2{grid-template-columns:1fr}}@media(max-width:720px){header{display:block;padding:22px}main{padding:14px}.controls,.cards{grid-template-columns:1fr}}
</style></head><body>
<header><div><h1>ARGUS Core V4 Complete</h1><div class="sub"><a href="/v3" style="color:#7dd3fc;font-weight:900">Open V4 ML Ranker Dashboard</a> · <a href="/v3" style="color:#7dd3fc;font-weight:900">V3 News/Catalyst</a> · US Growth Scanner · Market Regime · Watchlists · Journal · Outcome Tracker · Candle Validator · Intraday Validator · Chart View · Backtest Lite</div></div><div class="pill" id="health">Checking…</div></header>
<main>
<section class="panel">
 <div class="controls">
  <div><label>Source</label><select id="source"><option value="demo">Demo / Offline</option><option value="tvscreener">TradingView Live</option></select></div>
  <div><label>Universe</label><select id="universe"></select></div>
  <div><label>Symbols Override</label><input id="symbols" placeholder="NVDA,AMD,PLTR or leave blank for universe"></div>
  <div><label>Limit</label><input id="limit" type="number" min="1" max="200" value="25"></div>
  <div><label>Regime Gate</label><select id="regimeGate"><option value="true">On - Safer</option><option value="false">Off - Raw Scanner</option></select></div>
  <button id="runBtn" onclick="runScan()">Run Scan</button>
 </div>
 <div class="small">Rule: scan universe first, journal only clean setups, never treat BUY_WATCH as automatic buy.</div>
</section>
<div class="status" id="status">Ready.</div>
<div class="cards">
 <div class="card"><div class="small">Market Regime</div><div class="num" id="regimeCard">-</div></div>
 <div class="card"><div class="small">BUY WATCH</div><div class="num" id="buyCount">0</div></div>
 <div class="card"><div class="small">WATCH</div><div class="num" id="watchCount">0</div></div>
 <div class="card"><div class="small">WATCH ONLY</div><div class="num" id="watchOnlyCount">0</div></div>
 <div class="card"><div class="small">AVG SCORE</div><div class="num" id="avgScore">0</div></div>
 <div class="card"><div class="small">JOURNAL WIN RATE</div><div class="num" id="journalWinRate">0%</div></div>
 <div class="card"><div class="small">AVG CLOSED P/L</div><div class="num" id="journalAvgPnl">0%</div></div>
</div>
<div class="tabbar">
 <button class="ghost" onclick="showTab('scanner')">Scanner</button>
 <button class="ghost" onclick="showTab('regime')">Market Regime</button>
 <button class="ghost" onclick="showTab('watchlists')">Watchlists</button>
 <button class="ghost" onclick="showTab('journal')">Signal Journal</button>
 <button class="ghost" onclick="showTab('performance')">Performance</button>
 <button class="ghost" onclick="showTab('outcomes')">Outcome Tracker</button>
 <button class="ghost" onclick="showTab('candles')">Candle Validator</button>
 <button class="ghost" onclick="showTab('intraday')">Intraday + Chart</button>
 <button class="ghost" onclick="showTab('backtest')">Backtest Lite</button>
</div>
<section class="panel" id="scannerTab"><table><thead><tr><th>#</th><th>Symbol</th><th>Price</th><th>Score</th><th>Decision</th><th>Setup</th><th>Risk</th><th>Plan</th><th>Reason</th><th>Action</th></tr></thead><tbody id="results"><tr><td colspan="10" class="small">No scan yet.</td></tr></tbody></table><div class="footer">Educational assistant only. Validate market, chart, news, liquidity, stop loss and position size.</div></section>
<section class="panel hidden" id="regimeTab"><h3>Market Regime</h3><div id="regimeBox" class="small">Click refresh.</div><br><button class="ghost" onclick="loadRegime()">Refresh Regime</button></section>
<section class="panel hidden" id="watchlistsTab"><h3>Watchlist Manager</h3><div class="grid2"><div><label>Name</label><input id="wlName" placeholder="my_ai_watchlist"><label>Symbols</label><textarea id="wlSymbols" placeholder="NVDA,AMD,PLTR,AVGO"></textarea><br><br><button onclick="saveWatchlist()">Save / Replace Watchlist</button></div><div><pre class="small mono" id="watchlistText">Loading…</pre></div></div></section>
<section class="panel hidden" id="journalTab"><h3>Signal Journal</h3><div class="small">Tick entries you want to remove, then delete selected. Clear all is kept for test resets only.</div><br><button class="danger" onclick="deleteSelectedJournal()">Delete Selected</button> <button class="ghost" onclick="selectAllJournal(true)">Select All</button> <button class="ghost" onclick="selectAllJournal(false)">Unselect All</button> <button class="danger" onclick="clearJournal()">Clear All Journal Test Data</button><table><thead><tr><th>Select</th><th>#</th><th>ID</th><th>Time</th><th>Symbol</th><th>Status</th><th>Decision</th><th>Setup</th><th>Entry</th><th>Current/Exit</th><th>P/L %</th><th>Notes</th><th>Action</th></tr></thead><tbody id="journalRows"><tr><td colspan="13" class="small">No journal loaded.</td></tr></tbody></table></section>
<section class="panel hidden" id="performanceTab"><h3>Performance</h3><div class="cards"><div class="card"><div class="small">Total</div><div class="num" id="perfTotal">0</div></div><div class="card"><div class="small">Open</div><div class="num" id="perfOpen">0</div></div><div class="card"><div class="small">Closed</div><div class="num" id="perfClosed">0</div></div><div class="card"><div class="small">Win Rate</div><div class="num" id="perfWinRate">0%</div></div><div class="card"><div class="small">Avg P/L</div><div class="num" id="perfAvgPnl">0%</div></div><div class="card"><div class="small">Avg Win/Loss</div><div class="num" id="perfWinLoss">0 / 0</div></div></div><table><thead><tr><th>Setup</th><th>Closed</th><th>Win Rate</th><th>Avg P/L</th></tr></thead><tbody id="setupPerfRows"></tbody></table></section>
<section class="panel hidden" id="outcomesTab"><h3>V1.6 Historical Outcome Tracker</h3>
 <div class="small">Auto-refresh open journal signals using latest price from Demo/TradingView. This does not auto-buy or auto-sell. It only updates tracking status and P/L.</div><br>
 <div class="controls" style="grid-template-columns:160px 120px 130px 130px 160px 140px;">
  <div><label>Source</label><select id="outcomeSource"><option value="demo">Demo / Offline</option><option value="tvscreener">TradingView Live</option></select></div>
  <div><label>Horizon Days</label><input id="outcomeHorizon" type="number" value="5" min="1" max="60"></div>
  <div><label>Win Target %</label><input id="outcomeTarget" type="number" value="3" step="0.25"></div>
  <div><label>Loss Limit %</label><input id="outcomeLoss" type="number" value="-2" step="0.25"></div>
  <div><label>Auto Close</label><select id="outcomeAutoClose"><option value="false">No - update only</option><option value="true">Yes - close hit signals</option></select></div>
  <button onclick="refreshOutcomes()">Refresh Outcomes</button>
 </div>
 <div id="outcomeBox" class="small" style="margin-top:14px;">Ready.</div>
 <table><thead><tr><th>ID</th><th>Symbol</th><th>Days Held</th><th>Entry</th><th>Latest</th><th>P/L %</th><th>Outcome</th><th>Status</th><th>Message</th></tr></thead><tbody id="outcomeRows"><tr><td colspan="9" class="small">No refresh yet.</td></tr></tbody></table>
</section>
<section class="panel hidden" id="candlesTab"><h3>V1.7 Candle-Based Historical Validation</h3>
 <div class="small">Validates open journal signals using daily OHLC candles. This is stronger than latest-price tracking because ARGUS can estimate whether stop loss or take-profit was touched first.</div><br>
 <div class="controls" style="grid-template-columns:160px 120px 130px 130px 170px 160px 140px;">
  <div><label>Candle Source</label><select id="candleSource"><option value="demo">Demo / Offline</option><option value="yfinance">Yahoo Finance</option></select></div>
  <div><label>Horizon Days</label><input id="candleHorizon" type="number" value="10" min="1" max="90"></div>
  <div><label>Win Target %</label><input id="candleTarget" type="number" value="3" step="0.25"></div>
  <div><label>Loss Limit %</label><input id="candleLoss" type="number" value="-2" step="0.25"></div>
  <div><label>Same-candle Conflict</label><select id="candlePolicy"><option value="conservative">Conservative - stop first</option><option value="nearest_open">Nearest to open</option><option value="optimistic">Optimistic - target first</option></select></div>
  <div><label>Auto Close</label><select id="candleAutoClose"><option value="false">No - update only</option><option value="true">Yes - close validated signals</option></select></div>
  <button onclick="validateCandles()">Validate Candles</button>
 </div>
 <div id="candleBox" class="small" style="margin-top:14px;">Ready.</div>
 <table><thead><tr><th>ID</th><th>Symbol</th><th>Entry</th><th>Stop</th><th>TP</th><th>Latest Close</th><th>P/L %</th><th>Candles</th><th>Hit Date</th><th>Outcome</th><th>Status</th><th>Message</th></tr></thead><tbody id="candleRows"><tr><td colspan="12" class="small">No validation yet.</td></tr></tbody></table>
</section>


<section class="panel hidden" id="intradayTab"><h3>V1.8 Intraday Validation + Chart View</h3>
 <div class="small">Validates open journal signals using intraday OHLC candles and shows a simple chart for any journal entry. Use Yahoo Finance for live intraday data, or Demo / Offline for testing.</div><br>
 <div class="controls" style="grid-template-columns:150px 110px 100px 110px 110px 180px 130px;">
  <div><label>Source</label><select id="intraSource"><option value="demo">Demo / Offline</option><option value="yfinance">Yahoo Finance</option></select></div>
  <div><label>Interval</label><select id="intraInterval"><option value="60m">60m</option><option value="30m">30m</option><option value="15m">15m</option><option value="90m">90m</option></select></div>
  <div><label>Days</label><input id="intraHorizon" type="number" value="10" min="1" max="30"></div>
  <div><label>Target %</label><input id="intraTarget" type="number" value="3" step="0.25"></div>
  <div><label>Loss %</label><input id="intraLoss" type="number" value="-2" step="0.25"></div>
  <div><label>Conflict</label><select id="intraPolicy"><option value="conservative">Conservative - stop first</option><option value="nearest_open">Nearest to open</option><option value="optimistic">Optimistic - target first</option></select></div>
  <div><label>Auto Close</label><select id="intraAutoClose"><option value="false">No</option><option value="true">Yes</option></select></div>
 </div><br>
 <button class="ghost" onclick="validateIntraday()">Validate Intraday Outcomes</button>
 <div id="intraBox" class="small" style="margin-top:14px;">Ready.</div>
 <table><thead><tr><th>ID</th><th>Symbol</th><th>Entry</th><th>Stop</th><th>TP</th><th>Latest Close</th><th>P/L %</th><th>Candles</th><th>Hit Time</th><th>Outcome</th><th>Status</th><th>Message</th></tr></thead><tbody id="intraRows"><tr><td colspan="12" class="small">No intraday validation yet.</td></tr></tbody></table>
 <hr style="border-color:var(--line);border-width:1px 0 0;margin:20px 0;">
 <h3>Chart View</h3>
 <div class="controls" style="grid-template-columns:130px 160px 110px 100px 120px;">
  <div><label>Journal ID</label><input id="chartJournalId" placeholder="e.g. 1"></div>
  <div><label>Source</label><select id="chartSource"><option value="demo">Demo / Offline</option><option value="yfinance">Yahoo Finance</option></select></div>
  <div><label>Interval</label><select id="chartInterval"><option value="60m">60m</option><option value="30m">30m</option><option value="15m">15m</option><option value="90m">90m</option></select></div>
  <div><label>Days</label><input id="chartHorizon" type="number" value="10" min="1" max="30"></div>
  <button class="ghost" onclick="loadChart()">Load Chart</button>
 </div>
 <div id="chartInfo" class="small" style="margin-top:12px;">Pick a journal ID from the Signal Journal table.</div>
 <canvas id="priceChart" width="1100" height="360" style="width:100%;max-height:420px;background:#07101d;border:1px solid var(--line);border-radius:18px;margin-top:12px;"></canvas>
</section>

<section class="panel hidden" id="backtestTab"><h3>Backtest Lite</h3><div class="small">Uses only closed journal entries. It is not full historical candle backtesting yet.</div><br><button class="ghost" onclick="loadBacktest()">Run Backtest Lite</button><div id="backtestBox" class="small"></div></section>
</main>
<script>
let latestRows=[]; let watchlists={};
function esc(v){return (v===null||v===undefined?'':String(v)).replace(/[&<>\"]/g,s=>({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[s]));}
function decisionClass(t){t=(t||'').toLowerCase(); if(t.includes('buy'))return'buy'; if(t.includes('watch'))return'watch'; if(t.includes('avoid')||t.includes('off'))return'avoid'; return'neutral';}
function showTab(name){['scanner','regime','watchlists','journal','performance','outcomes','candles','intraday','backtest'].forEach(x=>document.getElementById(x+'Tab').classList.toggle('hidden',x!==name)); if(name==='journal')loadJournal(); if(name==='performance')loadPerformance(); if(name==='watchlists')loadWatchlists(); if(name==='regime')loadRegime(); if(name==='backtest')loadBacktest();}
async function checkHealth(){try{let r=await fetch('/health'),j=await r.json();document.getElementById('health').textContent='Engine Online · v'+j.version;}catch(e){document.getElementById('health').textContent='Engine Offline';}}
async function loadWatchlists(){let r=await fetch('/watchlists?meta=true'); let j=await r.json(); watchlists=j.merged||j; document.getElementById('watchlistText').textContent=JSON.stringify(j,null,2); let sel=document.getElementById('universe'); let current=sel.value; sel.innerHTML='<option value="custom">Custom Symbols</option>'+Object.keys(watchlists).map(k=>`<option value="${esc(k)}">${esc(k)}</option>`).join(''); sel.value=current && [...sel.options].some(o=>o.value===current)?current:'default_us_growth';}
async function saveWatchlist(){let name=document.getElementById('wlName').value.trim();let symbols=document.getElementById('wlSymbols').value.trim(); if(!name||!symbols){alert('Put name and symbols first.');return;}let r=await fetch('/watchlists/'+encodeURIComponent(name),{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({symbols})}); if(!r.ok){alert(await r.text());return;} await loadWatchlists(); alert('Watchlist saved.');}
function updateStats(rows){let buy=rows.filter(r=>r.decision==='BUY_WATCH').length, watch=rows.filter(r=>r.decision==='WATCH').length, wo=rows.filter(r=>r.decision==='WATCH_ONLY').length; let avg=rows.length?rows.reduce((a,r)=>a+(Number(r.score)||0),0)/rows.length:0; document.getElementById('buyCount').textContent=buy; document.getElementById('watchCount').textContent=watch; document.getElementById('watchOnlyCount').textContent=wo; document.getElementById('avgScore').textContent=avg.toFixed(1); if(rows[0]?.market_regime)document.getElementById('regimeCard').textContent=rows[0].market_regime;}
async function runScan(){showTab('scanner');let btn=document.getElementById('runBtn'),body=document.getElementById('results'),status=document.getElementById('status');btn.disabled=true;status.textContent='Scanning…';try{let source=document.getElementById('source').value,universe=document.getElementById('universe').value,symbols=document.getElementById('symbols').value.trim(),limit=document.getElementById('limit').value||25,rg=document.getElementById('regimeGate').value;let useUniverse=universe==='custom'?'':universe;let url=`/scan?source=${encodeURIComponent(source)}&limit=${limit}&symbols=${encodeURIComponent(symbols)}&universe=${encodeURIComponent(useUniverse)}&regime_gate=${rg}`;let r=await fetch(url); if(!r.ok)throw new Error(await r.text());let rows=await r.json();latestRows=rows;updateStats(rows); if(!rows.length){body.innerHTML='<tr><td colspan="10" class="small">No result returned.</td></tr>';return;} body.innerHTML=rows.map((row,i)=>{let s=row.snapshot||{},d=esc(row.decision||'WAIT'),cls=decisionClass(d),plan=`Stop: ${row.suggested_stop?Number(row.suggested_stop).toFixed(2):'-'}<br>TP: ${row.suggested_take_profit?Number(row.suggested_take_profit).toFixed(2):'-'}<br>Risk: ${row.position_risk_pct??'-'}%`;return `<tr><td>${i+1}</td><td>${esc(s.symbol)}<div class="small">${esc(s.name||'')}</div></td><td>${s.price==null?'':Number(s.price).toFixed(2)}</td><td class="num" style="font-size:18px">${Number(row.score||0).toFixed(1)}</td><td><span class="badge ${cls}">${d}</span><div class="small">${esc(row.market_regime||'')}</div></td><td class="small">${esc(row.setup_type||'')}</td><td>${esc(row.risk_level||'')}<div class="small">${esc((row.warnings||[]).join(' | '))}</div></td><td class="small">${plan}</td><td class="small">${esc((row.reasons||[]).join(' | '))}</td><td><button class="ghost" onclick="journal(${i})">Journal</button></td></tr>`}).join('');status.textContent='Scan complete. Journal only signals worth tracking.';}catch(e){body.innerHTML='<tr><td colspan="10" class="small">Scan failed: '+esc(e.message||e)+'</td></tr>';status.textContent='Scan failed.';}finally{btn.disabled=false;}}
async function loadRegime(){let source=document.getElementById('source').value;let r=await fetch('/market/regime?source='+encodeURIComponent(source));let j=await r.json();document.getElementById('regimeCard').textContent=j.regime||'-';let cls=j.regime==='RISK_ON'?'regimeRiskOn':j.regime==='RISK_OFF'?'regimeRiskOff':j.regime==='CAUTION'?'regimeCaution':'regimeNeutral';document.getElementById('regimeBox').innerHTML=`<h2 class="${cls}">${esc(j.regime)} · ${j.score}</h2><p>${esc(j.action_bias)}</p><p><b>Reasons:</b> ${esc((j.reasons||[]).join(' | '))}</p><p><b>Warnings:</b> ${esc((j.warnings||[]).join(' | '))}</p><table><thead><tr><th>Symbol</th><th>Status</th><th>Price</th><th>Change</th><th>RSI</th><th>EMA20/50/200</th></tr></thead><tbody>${(j.indicators||[]).map(x=>`<tr><td>${esc(x.symbol)}</td><td>${esc(x.status)}</td><td>${x.price??''}</td><td>${x.change_pct??''}</td><td>${x.rsi14??''}</td><td>${x.above_ema20}/${x.above_ema50}/${x.above_ema200}</td></tr>`).join('')}</tbody></table>`;}
async function journal(index){let row=latestRows[index]; if(!row)return;let notes=prompt('Journal notes for '+(row.snapshot?.symbol||''),'Track setup; validate chart, catalyst, market regime and risk.'); if(notes===null)return;let r=await fetch('/journal',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({signal:row,notes})}); if(!r.ok){alert(await r.text());return;} alert('Signal journaled.');}
async function loadJournal(){let body=document.getElementById('journalRows');let r=await fetch('/journal?limit=200');let rows=await r.json();if(!rows.length){body.innerHTML='<tr><td colspan="13" class="small">No journal entries.</td></tr>';return;}body.innerHTML=rows.map((x,i)=>{let px=x.exit_price??x.current_price??'',pnl=x.pnl_pct==null?'':Number(x.pnl_pct).toFixed(2)+'%';return `<tr><td><input type="checkbox" class="journalPick" value="${x.id}"></td><td>${i+1}</td><td>${x.id}</td><td class="small">${esc(x.created_at)}</td><td>${esc(x.symbol)}</td><td>${esc(x.status||'OPEN')}<div class="small">${esc(x.outcome||'TRACKING')}</div></td><td>${esc(x.decision)}</td><td class="small">${esc(x.setup_type)}</td><td>${x.entry_price??''}</td><td>${px}</td><td>${pnl}</td><td class="small">${esc(x.notes||'')}</td><td><button class="ghost" onclick="updateJournal(${x.id})">Update</button><br><br><button class="danger" onclick="deleteJournal(${x.id})">Delete</button></td></tr>`}).join('');loadPerformance(false);}
async function updateJournal(id){let priceText=prompt('Current/exit price?'); if(priceText===null||priceText.trim()==='')return;let status=(prompt('Status? OPEN or CLOSED','CLOSED')||'CLOSED').toUpperCase();let notes=prompt('Notes to append?','Manual update')||'';let price=Number(priceText);if(!Number.isFinite(price)||price<=0){alert('Invalid price');return;}let body=status==='OPEN'?{current_price:price,status:'OPEN',notes_append:notes}:{exit_price:price,status:'CLOSED',notes_append:notes};let r=await fetch('/journal/'+id+'/outcome',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});if(!r.ok){alert(await r.text());return;}loadJournal();}
async function deleteJournal(id){if(!confirm('Delete journal entry '+id+'?'))return;let r=await fetch('/journal/'+id,{method:'DELETE'});if(!r.ok){alert(await r.text());return;}loadJournal();}
function selectedJournalIds(){return Array.from(document.querySelectorAll('.journalPick:checked')).map(x=>Number(x.value)).filter(Boolean);}
function selectAllJournal(flag){document.querySelectorAll('.journalPick').forEach(x=>x.checked=!!flag);}
async function deleteSelectedJournal(){let ids=selectedJournalIds();if(!ids.length){alert('Pick at least one journal entry first.');return;}if(!confirm('Delete '+ids.length+' selected journal entr'+(ids.length===1?'y':'ies')+'?'))return;let failed=[];for(const id of ids){let r=await fetch('/journal/'+id,{method:'DELETE'});if(!r.ok)failed.push(id);}if(failed.length){alert('Failed to delete journal ID(s): '+failed.join(', '));}loadJournal();}

async function clearJournal(){if(!confirm('Clear ALL journal data? Use this only for testing reset.'))return;let r=await fetch('/journal/clear-all',{method:'DELETE'});if(!r.ok){alert(await r.text());return;}loadJournal();}
async function loadPerformance(switchTab=true){if(switchTab)showTab('performance');let r=await fetch('/performance'),p=await r.json();document.getElementById('journalWinRate').textContent=(p.win_rate_pct||0)+'%';document.getElementById('journalAvgPnl').textContent=(p.avg_pnl_pct||0)+'%';document.getElementById('perfTotal').textContent=p.total_journaled||0;document.getElementById('perfOpen').textContent=p.open_signals||0;document.getElementById('perfClosed').textContent=p.closed_signals||0;document.getElementById('perfWinRate').textContent=(p.win_rate_pct||0)+'%';document.getElementById('perfAvgPnl').textContent=(p.avg_pnl_pct||0)+'%';document.getElementById('perfWinLoss').textContent=(p.avg_win_pct||0)+' / '+(p.avg_loss_pct||0);let rows=Object.entries(p.by_setup||{});document.getElementById('setupPerfRows').innerHTML=rows.length?rows.map(([k,d])=>`<tr><td>${esc(k)}</td><td>${d.count||0}</td><td>${Number(d.win_rate||0).toFixed(1)}%</td><td>${Number(d.avg_pnl||0).toFixed(2)}%</td></tr>`).join(''):'<tr><td colspan="4" class="small">No closed entries yet.</td></tr>';}

async function refreshOutcomes(){
  let payload={
    source:document.getElementById('outcomeSource').value,
    horizon_days:Number(document.getElementById('outcomeHorizon').value||5),
    target_pct:Number(document.getElementById('outcomeTarget').value||3),
    loss_pct:Number(document.getElementById('outcomeLoss').value||-2),
    auto_close:document.getElementById('outcomeAutoClose').value==='true'
  };
  document.getElementById('outcomeBox').textContent='Refreshing open journal outcomes…';
  try{
    let r=await fetch('/outcomes/refresh',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
    let j=await r.json();
    if(!r.ok) throw new Error(j.detail||JSON.stringify(j));
    document.getElementById('outcomeBox').textContent=`Checked ${j.checked_count} open signals · Updated ${j.updated_count} · Missing ${j.missing_count} · Source ${j.source}`;
    let rows=j.results||[];
    document.getElementById('outcomeRows').innerHTML=rows.length?rows.map(x=>`<tr><td>${x.id}</td><td>${esc(x.symbol)}</td><td>${x.days_held}</td><td>${x.entry_price??''}</td><td>${x.latest_price??''}</td><td>${x.pnl_pct??''}</td><td>${esc(x.outcome)}</td><td>${esc(x.status)}</td><td class="small">${esc(x.message)}</td></tr>`).join(''):'<tr><td colspan="9" class="small">No open journal signals to update.</td></tr>';
    loadJournal(); loadPerformance();
  }catch(e){document.getElementById('outcomeBox').textContent='Outcome refresh failed: '+e.message;}
}


async function validateCandles(){
  let payload={
    source:document.getElementById('candleSource').value,
    horizon_days:Number(document.getElementById('candleHorizon').value||10),
    target_pct:Number(document.getElementById('candleTarget').value||3),
    loss_pct:Number(document.getElementById('candleLoss').value||-2),
    conflict_policy:document.getElementById('candlePolicy').value,
    auto_close:document.getElementById('candleAutoClose').value==='true'
  };
  document.getElementById('candleBox').textContent='Validating open journal signals with daily candles…';
  try{
    let r=await fetch('/outcomes/candle-validate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
    let j=await r.json();
    if(!r.ok) throw new Error(j.detail||JSON.stringify(j));
    document.getElementById('candleBox').textContent=`Validated ${j.validated_count} open signals · Updated ${j.updated_count} · Errors ${j.error_count} · Source ${j.source} · Policy ${j.rule.conflict_policy}`;
    let rows=j.results||[];
    document.getElementById('candleRows').innerHTML=rows.length?rows.map(x=>`<tr><td>${x.id}</td><td>${esc(x.symbol)}</td><td>${x.entry_price??''}</td><td>${x.stop_price??''}</td><td>${x.take_profit??''}</td><td>${x.latest_close??''}</td><td>${x.pnl_pct??''}</td><td>${x.candles??''}</td><td>${esc(x.hit_date||'')}</td><td>${esc(x.outcome)}</td><td>${esc(x.status)}</td><td class="small">${esc(x.message)}</td></tr>`).join(''):'<tr><td colspan="12" class="small">No open journal signals to validate.</td></tr>';
    loadJournal(); loadPerformance(false);
  }catch(e){document.getElementById('candleBox').textContent='Candle validation failed: '+e.message;}
}


async function validateIntraday(){
  let payload={
    source:document.getElementById('intraSource').value,
    interval:document.getElementById('intraInterval').value,
    horizon_days:Number(document.getElementById('intraHorizon').value||10),
    target_pct:Number(document.getElementById('intraTarget').value||3),
    loss_pct:Number(document.getElementById('intraLoss').value||-2),
    conflict_policy:document.getElementById('intraPolicy').value,
    auto_close:document.getElementById('intraAutoClose').value==='true'
  };
  document.getElementById('intraBox').textContent='Validating open journal signals with intraday candles…';
  try{
    let r=await fetch('/outcomes/intraday-validate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
    let j=await r.json();
    if(!r.ok) throw new Error(j.detail||JSON.stringify(j));
    document.getElementById('intraBox').textContent=`Validated ${j.validated_count} open signals · Updated ${j.updated_count} · Errors ${j.error_count} · Source ${j.source} · Interval ${j.rule.interval}`;
    let rows=j.results||[];
    document.getElementById('intraRows').innerHTML=rows.length?rows.map(x=>`<tr><td>${x.id}</td><td>${esc(x.symbol)}</td><td>${x.entry_price??''}</td><td>${x.stop_price??''}</td><td>${x.take_profit??''}</td><td>${x.latest_close??''}</td><td>${x.pnl_pct??''}</td><td>${x.candles??''}</td><td>${esc(x.hit_time||'')}</td><td>${esc(x.outcome)}</td><td>${esc(x.status)}</td><td class="small">${esc(x.message)}</td></tr>`).join(''):'<tr><td colspan="12" class="small">No open journal signals to validate.</td></tr>';
    loadJournal(); loadPerformance(false);
  }catch(e){document.getElementById('intraBox').textContent='Intraday validation failed: '+e.message;}
}

function drawPriceChart(payload){
  const canvas=document.getElementById('priceChart');
  const ctx=canvas.getContext('2d');
  const W=canvas.width,H=canvas.height;
  ctx.clearRect(0,0,W,H);
  ctx.fillStyle='#07101d'; ctx.fillRect(0,0,W,H);
  const candles=payload.candles||[];
  if(!candles.length){ctx.fillStyle='#91a3c8';ctx.font='16px Segoe UI';ctx.fillText('No candles returned.',30,50);return;}
  const padL=64,padR=26,padT=24,padB=42;
  let values=[]; candles.forEach(c=>{values.push(c.high,c.low)}); values.push(payload.entry_price,payload.stop_price,payload.take_profit);
  let min=Math.min(...values), max=Math.max(...values); let span=max-min || 1; min-=span*0.08; max+=span*0.08;
  const x=(i)=>padL+(i/(Math.max(1,candles.length-1)))*(W-padL-padR);
  const y=(v)=>padT+((max-v)/(max-min))*(H-padT-padB);
  ctx.strokeStyle='#263554'; ctx.lineWidth=1;
  for(let i=0;i<5;i++){let yy=padT+i*(H-padT-padB)/4; ctx.beginPath();ctx.moveTo(padL,yy);ctx.lineTo(W-padR,yy);ctx.stroke(); let price=max-i*(max-min)/4; ctx.fillStyle='#91a3c8';ctx.font='12px Segoe UI';ctx.fillText(price.toFixed(2),8,yy+4);}
  // Wick + close line approximation
  candles.forEach((c,i)=>{let xx=x(i); ctx.strokeStyle=c.close>=c.open?'#22c55e':'#ef4444'; ctx.beginPath();ctx.moveTo(xx,y(c.high));ctx.lineTo(xx,y(c.low));ctx.stroke(); ctx.fillStyle=ctx.strokeStyle; ctx.fillRect(xx-2, Math.min(y(c.open),y(c.close)), 4, Math.max(2,Math.abs(y(c.open)-y(c.close))));});
  ctx.strokeStyle='#7dd3fc'; ctx.lineWidth=2; ctx.beginPath(); candles.forEach((c,i)=>{let xx=x(i), yy=y(c.close); if(i===0)ctx.moveTo(xx,yy); else ctx.lineTo(xx,yy);}); ctx.stroke();
  function hline(value,label,color){ctx.strokeStyle=color;ctx.lineWidth=1.5;ctx.setLineDash([7,5]);let yy=y(value);ctx.beginPath();ctx.moveTo(padL,yy);ctx.lineTo(W-padR,yy);ctx.stroke();ctx.setLineDash([]);ctx.fillStyle=color;ctx.font='13px Segoe UI';ctx.fillText(`${label} ${Number(value).toFixed(2)}`,padL+8,yy-6);}
  hline(payload.entry_price,'ENTRY','#c4b5fd'); hline(payload.stop_price,'STOP','#fca5a5'); hline(payload.take_profit,'TP','#86efac');
  ctx.fillStyle='#eaf0ff';ctx.font='14px Segoe UI';ctx.fillText(`${payload.symbol} · ${payload.source} · ${payload.interval} · ${candles.length} candles`,padL,padT-6);
  ctx.fillStyle='#91a3c8';ctx.font='11px Segoe UI';ctx.fillText(candles[0].time.slice(0,16),padL,H-16);ctx.fillText(candles[candles.length-1].time.slice(0,16),W-180,H-16);
}

async function loadChart(){
  const id=document.getElementById('chartJournalId').value.trim();
  if(!id){document.getElementById('chartInfo').textContent='Enter a journal ID first.';return;}
  const params=new URLSearchParams({source:document.getElementById('chartSource').value,interval:document.getElementById('chartInterval').value,horizon_days:document.getElementById('chartHorizon').value});
  document.getElementById('chartInfo').textContent='Loading intraday chart…';
  try{
    let r=await fetch(`/journal/${id}/chart?`+params.toString());
    let j=await r.json();
    if(!r.ok) throw new Error(j.detail||JSON.stringify(j));
    document.getElementById('chartInfo').textContent=`${j.symbol} · ${j.count} candles · entry ${j.entry_price} · stop ${j.stop_price} · TP ${j.take_profit}`;
    drawPriceChart(j);
  }catch(e){document.getElementById('chartInfo').textContent='Chart load failed: '+e.message;}
}

async function loadBacktest(){let r=await fetch('/backtest/lite'),b=await r.json();let html=`<p>${esc(b.message||b.warning||'')}</p><h4>Best Threshold</h4><pre class="mono">${esc(JSON.stringify(b.best_threshold,null,2))}</pre><h4>Score Thresholds</h4><table><thead><tr><th>Threshold</th><th>Count</th><th>Win Rate</th><th>Avg P/L</th><th>Expectancy</th></tr></thead><tbody>${(b.thresholds||[]).map(x=>`<tr><td>${x.score_threshold}</td><td>${x.count}</td><td>${x.win_rate_pct}%</td><td>${x.avg_pnl_pct}%</td><td>${x.expectancy_pct}%</td></tr>`).join('')}</tbody></table><h4>By Setup</h4><pre class="mono">${esc(JSON.stringify(b.by_setup||{},null,2))}</pre>`;document.getElementById('backtestBox').innerHTML=html;}
checkHealth();loadWatchlists();loadRegime();loadPerformance(false);
</script></body></html>
'''

class JournalRequest(BaseModel):
    signal: dict
    notes: str = ""

class JournalOutcomeRequest(BaseModel):
    current_price: float | None = None
    exit_price: float | None = None
    status: str | None = None
    outcome: str | None = None
    notes_append: str = ""

class WatchlistRequest(BaseModel):
    symbols: list[str] | str


class OutcomeRefreshRequest(BaseModel):
    source: str = "demo"
    horizon_days: int = 5
    target_pct: float = 3.0
    loss_pct: float = -2.0
    auto_close: bool = False


class CandleValidationRequest(BaseModel):
    source: str = "yfinance"
    horizon_days: int = 10
    target_pct: float = 3.0
    loss_pct: float = -2.0
    conflict_policy: str = "conservative"
    auto_close: bool = False


class IntradayValidationRequest(BaseModel):
    source: str = "yfinance"
    interval: str = "60m"
    horizon_days: int = 10
    target_pct: float = 3.0
    loss_pct: float = -2.0
    conflict_policy: str = "conservative"
    auto_close: bool = False


@app.get('/', response_class=HTMLResponse)
def dashboard():
    return HTMLResponse(DASHBOARD_HTML)

@app.get('/dashboard')
def dashboard_redirect():
    return RedirectResponse(url='/')

@app.get('/health')
def health():
    return {'status': 'ok', 'service': 'ARGUS Core App Mode', 'version': VERSION}

@app.get('/scan')
def scan(source: str = 'demo', limit: int = Query(25, ge=1, le=200), symbols: str = '', universe: str = '', regime_gate: bool = True):
    try:
        symbol_list = [s.strip().upper() for s in symbols.split(',') if s.strip()] or None
        rows = ArgusScanner(source=source, persist=True).scan_us(limit=limit, symbols=symbol_list, universe=universe or None, use_regime_gate=regime_gate)
        return [r.model_dump(mode='json') for r in rows]
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f'{type(exc).__name__}: {exc}')

@app.get('/debug/scan')
def debug_scan(source: str = 'demo', limit: int = Query(5, ge=1, le=50), symbols: str = 'NVDA,AMD,PLTR', universe: str = '', regime_gate: bool = True):
    symbol_list = [s.strip().upper() for s in symbols.split(',') if s.strip()] or None
    try:
        rows = ArgusScanner(source=source, persist=False).scan_us(limit=limit, symbols=symbol_list, universe=universe or None, use_regime_gate=regime_gate)
        return {'ok': True, 'source': source, 'symbols': symbol_list, 'universe': universe, 'count': len(rows), 'sample': [r.model_dump(mode='json') for r in rows[:3]]}
    except Exception as exc:
        return {'ok': False, 'source': source, 'symbols': symbol_list, 'universe': universe, 'error_type': type(exc).__name__, 'error': str(exc)}

@app.get('/market/regime')
def market_regime(source: str = 'demo'):
    try:
        return MarketRegimeAnalyzer(source=source).analyze().model_dump(mode='json')
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f'{type(exc).__name__}: {exc}')

@app.get('/latest')
def latest(limit: int = Query(25, ge=1, le=200)):
    return SQLiteStore().latest(limit=limit)

@app.get('/watchlists')
def watchlists(meta: bool = False):
    return load_watchlists(include_meta=meta)

@app.put('/watchlists/{name}')
def put_watchlist(name: str, req: WatchlistRequest):
    try:
        return save_user_watchlist(name, req.symbols)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f'{type(exc).__name__}: {exc}')

@app.delete('/watchlists/{name}')
def delete_watchlist(name: str):
    try:
        return delete_user_watchlist(name)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

@app.post('/journal')
def create_journal(req: JournalRequest):
    from argus_core.models import ScoredOpportunity
    signal = ScoredOpportunity.model_validate(req.signal)
    journal_id = SQLiteStore().save_journal_signal(signal, notes=req.notes)
    return {'status': 'saved', 'id': journal_id}

@app.get('/journal')
def journal(limit: int = Query(50, ge=1, le=500)):
    return SQLiteStore().latest_journal(limit=limit)

@app.delete('/journal/clear-all')
def clear_journal():
    return SQLiteStore().clear_journal()

@app.put('/journal/{journal_id}/outcome')
def update_journal_outcome(journal_id: int, req: JournalOutcomeRequest):
    try:
        return SQLiteStore().update_journal_outcome(journal_id, req.current_price, req.exit_price, req.status, req.outcome, req.notes_append)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f'{type(exc).__name__}: {exc}')

@app.delete('/journal/{journal_id}')
def delete_journal(journal_id: int):
    try:
        return SQLiteStore().delete_journal(journal_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.post('/outcomes/refresh')
def refresh_outcomes(req: OutcomeRefreshRequest):
    try:
        return OutcomeTracker(source=req.source).refresh_open_signals(
            horizon_days=req.horizon_days,
            target_pct=req.target_pct,
            loss_pct=req.loss_pct,
            auto_close=req.auto_close,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f'{type(exc).__name__}: {exc}')


@app.post('/outcomes/candle-validate')
def candle_validate(req: CandleValidationRequest):
    try:
        return CandleOutcomeValidator(source=req.source).validate_open_signals(
            horizon_days=req.horizon_days,
            target_pct=req.target_pct,
            loss_pct=req.loss_pct,
            auto_close=req.auto_close,
            conflict_policy=req.conflict_policy,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f'{type(exc).__name__}: {exc}')



@app.post('/outcomes/intraday-validate')
def intraday_validate(req: IntradayValidationRequest):
    try:
        return IntradayOutcomeValidator(source=req.source).validate_open_signals(
            horizon_days=req.horizon_days,
            target_pct=req.target_pct,
            loss_pct=req.loss_pct,
            interval=req.interval,
            auto_close=req.auto_close,
            conflict_policy=req.conflict_policy,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f'{type(exc).__name__}: {exc}')

@app.get('/journal/{journal_id}/chart')
def journal_chart(journal_id: int, source: str = 'demo', interval: str = '60m', horizon_days: int = Query(10, ge=1, le=30), target_pct: float = 3.0, loss_pct: float = -2.0):
    try:
        return IntradayOutcomeValidator(source=source).chart_for_journal(
            journal_id=journal_id,
            source=source,
            interval=interval,
            horizon_days=horizon_days,
            target_pct=target_pct,
            loss_pct=loss_pct,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f'{type(exc).__name__}: {exc}')

@app.get('/outcomes/open')
def open_outcomes(limit: int = Query(100, ge=1, le=1000)):
    return SQLiteStore().latest_journal(limit=limit, status='OPEN')

@app.get('/performance')
def performance():
    return SQLiteStore().performance_summary()

@app.get('/backtest/lite')
def backtest_lite():
    return SQLiteStore().backtest_lite()

# =============================
# ARGUS V2 COMPLETE + V3 NEWS/CATALYST EXTENSIONS
# =============================
from argus_core.engine.news_sentiment import CatalystEngine
from argus_core.engine.trade_plan import build_trade_plan
from argus_core.storage.v3_store import V3Store

class TradePlanRequest(BaseModel):
    symbol: str
    entry_price: float
    account_size: float = 10000.0
    risk_pct: float = 1.0
    stop_pct: float = 3.0
    target_pct: float = 6.0
    notes: str = ""

class ClosePaperTradeRequest(BaseModel):
    exit_price: float
    notes: str = ""

V3_HTML = r'''
<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ARGUS V3 Complete</title>
<style>
:root{--bg:#08101f;--panel:#111b31;--line:#263554;--muted:#91a3c8;--text:#eaf0ff;--accent:#7dd3fc;--good:#22c55e;--warn:#f59e0b;--bad:#ef4444}
*{box-sizing:border-box}body{margin:0;font-family:Inter,Segoe UI,Arial,sans-serif;background:linear-gradient(135deg,#050914,#0e1930);color:var(--text)}
header{padding:26px 34px 12px;display:flex;justify-content:space-between;align-items:end;gap:16px}h1{margin:0;font-size:30px}.sub,.small{color:var(--muted);font-size:13px}a{color:var(--accent)}
main{padding:16px 34px 42px}.panel{background:rgba(17,27,49,.92);border:1px solid var(--line);border-radius:22px;padding:18px;margin-bottom:16px;box-shadow:0 12px 35px rgba(0,0,0,.22)}
.controls{display:grid;grid-template-columns:160px 160px 190px 1fr 100px 150px;gap:12px;align-items:end}label{display:block;text-transform:uppercase;letter-spacing:.07em;color:var(--muted);font-size:12px;margin-bottom:6px}input,select{width:100%;padding:12px;border-radius:14px;border:1px solid var(--line);background:#0b1326;color:var(--text)}button{cursor:pointer;border:0;border-radius:14px;padding:12px 16px;font-weight:800;color:#07101d;background:linear-gradient(135deg,#7dd3fc,#a7f3d0)}button.ghost{background:#0b1326;color:var(--text);border:1px solid var(--line)}button.danger{background:#3b0b12;color:#fecaca;border:1px solid #7f1d1d}
.cards{display:grid;grid-template-columns:repeat(5,1fr);gap:12px;margin-bottom:16px}.card{background:#0b1326;border:1px solid var(--line);border-radius:18px;padding:14px}.num{font-size:24px;font-weight:900;color:var(--accent)}.status{min-height:22px;color:var(--muted);margin:12px 0}.tabbar{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:14px}
table{width:100%;border-collapse:separate;border-spacing:0 10px}th{text-align:left;color:var(--muted);font-size:12px;text-transform:uppercase;letter-spacing:.07em;padding:0 10px}td{background:#0b1326;border-top:1px solid var(--line);border-bottom:1px solid var(--line);padding:12px 10px;vertical-align:top}td:first-child{border-left:1px solid var(--line);border-radius:14px 0 0 14px;font-weight:800}td:last-child{border-right:1px solid var(--line);border-radius:0 14px 14px 0}.badge{display:inline-block;border-radius:999px;padding:5px 9px;font-size:12px;font-weight:900}.pos{background:var(--good);color:#052e16}.neu{background:#334155;color:#dbeafe}.neg{background:var(--bad);color:#450a0a}.warn{background:var(--warn);color:#422006}.hidden{display:none}.mono{font-family:Consolas,monospace;white-space:pre-wrap}.grid2{display:grid;grid-template-columns:1fr 1fr;gap:16px}
@media(max-width:1100px){.controls,.cards,.grid2{grid-template-columns:1fr 1fr}}@media(max-width:720px){header{display:block;padding:22px}main{padding:14px}.controls,.cards,.grid2{grid-template-columns:1fr}}
</style></head><body>
<header><div><h1>ARGUS V3 Complete</h1><div class="sub">News/Sentiment · Catalyst Intelligence · Technical Fusion · Trade Plan · Paper Trading</div></div><div class="small"><a href="/">Legacy Scanner</a> · <a href="/docs">API Docs</a></div></header>
<main>
<section class="panel">
 <div class="controls">
  <div><label>Market Source</label><select id="marketSource"><option value="demo">Demo</option><option value="tvscreener">TradingView Live</option></select></div>
  <div><label>News Source</label><select id="newsSource"><option value="demo">Demo News</option><option value="yahoo">Yahoo RSS</option></select></div>
  <div><label>Universe</label><select id="universe"></select></div>
  <div><label>Symbols Override</label><input id="symbols" placeholder="NVDA,AMD,PLTR,AVGO,TSM"></div>
  <div><label>Limit</label><input id="limit" type="number" value="20"></div>
  <button onclick="runV3Scan()">Run V3 Scan</button>
 </div>
 <div class="small">V3 fuses scanner score with news/catalyst score. Use it as a research assistant, not financial advice.</div>
</section>
<div class="status" id="status">Ready.</div>
<div class="cards">
 <div class="card"><div class="small">Rows</div><div class="num" id="rowsCount">0</div></div>
 <div class="card"><div class="small">Bullish Catalysts</div><div class="num" id="bullishCount">0</div></div>
 <div class="card"><div class="small">Bearish Catalysts</div><div class="num" id="bearishCount">0</div></div>
 <div class="card"><div class="small">Avg Composite</div><div class="num" id="avgComposite">0</div></div>
 <div class="card"><div class="small">Top Symbol</div><div class="num" id="topSymbol">-</div></div>
</div>
<div class="tabbar"><button class="ghost" onclick="showTab('fusion')">V3 Fusion Scanner</button><button class="ghost" onclick="showTab('news')">Catalyst Feed</button><button class="ghost" onclick="showTab('plans')">Trade Plans</button><button class="ghost" onclick="showTab('paper')">Paper Trades</button></div>
<section class="panel" id="fusionTab"><h3>V3 Fusion Scanner</h3><table><thead><tr><th>#</th><th>Symbol</th><th>Price</th><th>Tech</th><th>Catalyst</th><th>Composite</th><th>Bias</th><th>Decision</th><th>Top Catalyst</th><th>Action</th></tr></thead><tbody id="fusionRows"><tr><td colspan="10" class="small">No scan yet.</td></tr></tbody></table></section>
<section class="panel hidden" id="newsTab"><h3>Catalyst Feed</h3><table><thead><tr><th>ID</th><th>Symbol</th><th>Sentiment</th><th>Type</th><th>Impact</th><th>Headline</th><th>Source</th></tr></thead><tbody id="newsRows"><tr><td colspan="7" class="small">Run scan first.</td></tr></tbody></table></section>
<section class="panel hidden" id="plansTab"><h3>Trade Plans</h3><button class="ghost" onclick="loadPlans()">Refresh Plans</button><table><thead><tr><th>ID</th><th>Symbol</th><th>Entry</th><th>Stop</th><th>TP</th><th>Shares</th><th>R:R</th><th>Grade</th><th>Status</th><th>Action</th></tr></thead><tbody id="planRows"></tbody></table></section>
<section class="panel hidden" id="paperTab"><h3>Paper Trading</h3><button class="ghost" onclick="loadPaper()">Refresh Paper Trades</button><div class="small mono" id="portfolioSummary"></div><table><thead><tr><th>ID</th><th>Symbol</th><th>Entry</th><th>Shares</th><th>Status</th><th>Exit/P&L</th><th>Action</th></tr></thead><tbody id="paperRows"></tbody></table></section>
</main>
<script>
let lastRows=[];
function fmt(x,d=2){return (x===null||x===undefined||Number.isNaN(Number(x)))?'-':Number(x).toFixed(d)}
function badge(text){let c='neu'; if(String(text).includes('BULL'))c='pos'; if(String(text).includes('BEAR')||String(text).includes('NEG'))c='neg'; if(String(text).includes('MIXED'))c='warn'; return `<span class="badge ${c}">${text||'-'}</span>`}
function showTab(t){for(const id of ['fusion','news','plans','paper'])document.getElementById(id+'Tab').classList.add('hidden');document.getElementById(t+'Tab').classList.remove('hidden'); if(t==='plans')loadPlans(); if(t==='paper')loadPaper();}
async function loadUniverses(){let r=await fetch('/watchlists');let d=await r.json();let s=document.getElementById('universe');s.innerHTML='<option value="">Default</option>';Object.keys(d.watchlists||d).forEach(k=>{s.innerHTML+=`<option value="${k}">${k}</option>`});}
async function runV3Scan(){
 document.getElementById('status').textContent='Running V3 scan...';
 const p=new URLSearchParams({market_source:marketSource.value,news_source:newsSource.value,universe:universe.value,limit:limit.value,symbols:symbols.value});
 try{let r=await fetch('/v3/fusion-scan?'+p.toString());let d=await r.json(); if(!r.ok)throw new Error(d.detail||JSON.stringify(d)); lastRows=d.rows||[]; renderFusion(lastRows); await loadNews(); document.getElementById('status').textContent=`Done. ${lastRows.length} rows.`;}catch(e){document.getElementById('status').textContent='Failed: '+e.message;}
}
function renderFusion(rows){
 document.getElementById('rowsCount').textContent=rows.length; document.getElementById('bullishCount').textContent=rows.filter(x=>String(x.catalyst_bias).includes('BULL')).length; document.getElementById('bearishCount').textContent=rows.filter(x=>String(x.catalyst_bias).includes('BEAR')).length;
 document.getElementById('avgComposite').textContent=rows.length?fmt(rows.reduce((a,b)=>a+(b.composite_score||0),0)/rows.length,1):'0'; document.getElementById('topSymbol').textContent=rows[0]?.symbol||'-';
 let html=rows.map((r,i)=>`<tr><td>${i+1}</td><td>${r.symbol}</td><td>${fmt(r.price)}</td><td>${fmt(r.technical_score,1)}</td><td>${fmt(r.catalyst_score,1)}</td><td><b>${fmt(r.composite_score,1)}</b></td><td>${badge(r.catalyst_bias)}</td><td>${r.decision}</td><td>${r.top_headline||'-'}</td><td><button class="ghost" onclick="createPlan('${r.symbol}',${r.price||0})">Create Plan</button></td></tr>`).join('');
 fusionRows.innerHTML=html||'<tr><td colspan="10" class="small">No results.</td></tr>';
}
async function loadNews(){let r=await fetch('/v3/catalysts/latest?limit=100');let d=await r.json();let rows=d.rows||[];newsRows.innerHTML=rows.map(x=>`<tr><td>${x.id}</td><td>${x.symbol}</td><td>${badge(x.sentiment_label)}</td><td>${x.catalyst_type}</td><td>${fmt(x.impact_score,1)}</td><td>${x.url?`<a target="_blank" href="${x.url}">${x.headline}</a>`:x.headline}</td><td>${x.source||'-'}</td></tr>`).join('')||'<tr><td colspan="7" class="small">No catalyst history.</td></tr>'}
async function createPlan(sym,price){let account=prompt('Account size USD?', '10000'); if(!account)return; let risk=prompt('Risk % per trade?', '1'); if(!risk)return; let r=await fetch('/v2/trade-plans',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({symbol:sym,entry_price:price,account_size:Number(account),risk_pct:Number(risk),stop_pct:3,target_pct:6,notes:'Created from V3 fusion scan'})});let d=await r.json(); if(!r.ok)alert(JSON.stringify(d)); else {alert('Plan created ID '+d.id); loadPlans();}}
async function loadPlans(){let r=await fetch('/v2/trade-plans');let d=await r.json();let rows=d.rows||[];planRows.innerHTML=rows.map(x=>`<tr><td>${x.id}</td><td>${x.symbol}</td><td>${fmt(x.entry_price)}</td><td>${fmt(x.stop_price)}</td><td>${fmt(x.take_profit)}</td><td>${x.shares}</td><td>${fmt(x.rr_ratio)}</td><td>${badge(x.grade)}</td><td>${x.status}</td><td><button class="ghost" onclick="enterPaper(${x.id})">Paper Enter</button> <button class="danger" onclick="deletePlan(${x.id})">Delete</button></td></tr>`).join('')||'<tr><td colspan="10" class="small">No plans.</td></tr>'}
async function enterPaper(id){let r=await fetch('/v2/paper-trades/enter/'+id,{method:'POST'});let d=await r.json(); if(!r.ok)alert(JSON.stringify(d)); else {alert('Paper trade opened ID '+d.id); loadPaper();}}
async function deletePlan(id){if(!confirm('Delete trade plan '+id+'?'))return;await fetch('/v2/trade-plans/'+id,{method:'DELETE'});loadPlans();}
async function loadPaper(){let s=await fetch('/v2/portfolio/summary');let sd=await s.json();portfolioSummary.textContent=JSON.stringify(sd,null,2);let r=await fetch('/v2/paper-trades');let d=await r.json();let rows=d.rows||[];paperRows.innerHTML=rows.map(x=>`<tr><td>${x.id}</td><td>${x.symbol}</td><td>${fmt(x.entry_price)}</td><td>${x.shares}</td><td>${x.status}</td><td>${x.exit_price?fmt(x.exit_price)+' / $'+fmt(x.pnl_usd):'-'}</td><td>${x.status==='OPEN'?`<button class="ghost" onclick="closePaper(${x.id})">Close</button>`:''}</td></tr>`).join('')||'<tr><td colspan="7" class="small">No paper trades.</td></tr>'}
async function closePaper(id){let px=prompt('Exit price?'); if(!px)return;let r=await fetch('/v2/paper-trades/'+id+'/close',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({exit_price:Number(px),notes:'Closed from V3 dashboard'})});let d=await r.json(); if(!r.ok)alert(JSON.stringify(d)); else loadPaper();}
loadUniverses();loadPlans();loadPaper();
</script></body></html>
'''

@app.get('/v3', response_class=HTMLResponse)
def v3_dashboard():
    return V3_HTML

@app.get('/v3/news')
def v3_news(symbols: str = Query('NVDA,AMD,PLTR'), news_source: str = 'demo', limit_per_symbol: int = 5):
    syms = [s.strip().upper().split(':')[-1] for s in symbols.split(',') if s.strip()]
    engine = CatalystEngine(news_source)
    summaries = engine.analyze_symbols(syms, limit_per_symbol=limit_per_symbol)
    all_items = []
    for summary in summaries.values():
        all_items.extend(summary.top_catalysts)
    V3Store().save_catalysts(all_items)
    return {'source': news_source, 'symbols': syms, 'summaries': {k:v.model_dump() for k,v in summaries.items()}}

@app.get('/v3/fusion-scan')
def v3_fusion_scan(market_source: str = 'demo', news_source: str = 'demo', universe: str | None = None,
                   symbols: str | None = None, limit: int = 25):
    try:
        syms = [s.strip().upper().split(':')[-1] for s in (symbols or '').split(',') if s.strip()] or None
        scanner = ArgusScanner(source=market_source)
        scored = scanner.scan_us(limit=limit, symbols=syms, universe=universe or None, use_regime_gate=True)
        scan_symbols = [r.snapshot.symbol for r in scored]
        catalyst_engine = CatalystEngine(news_source)
        summaries = catalyst_engine.analyze_symbols(scan_symbols, limit_per_symbol=5)
        store = V3Store()
        all_cats = []
        rows = []
        for r in scored:
            s = summaries.get(r.snapshot.symbol)
            if s:
                all_cats.extend(s.top_catalysts)
                catalyst_score = s.catalyst_score
                catalyst_bias = s.bias
                top_headline = s.top_catalysts[0].headline if s.top_catalysts else None
            else:
                catalyst_score = 0.0; catalyst_bias = 'NO_NEWS'; top_headline = None
            # Fusion formula: technical leads, catalyst confirms or warns.
            composite = (float(r.score) * 0.72) + ((float(catalyst_score) + 100.0) / 2.0 * 0.28)
            if catalyst_score <= -35:
                composite -= 8
            if r.decision in {'WATCH_ONLY','AVOID'}:
                composite -= 4
            composite = max(0.0, min(100.0, composite))
            rows.append({
                'symbol': r.snapshot.symbol, 'price': r.snapshot.price, 'technical_score': round(float(r.score),2),
                'catalyst_score': round(float(catalyst_score),2), 'composite_score': round(composite,2),
                'catalyst_bias': catalyst_bias, 'decision': r.decision, 'setup_type': r.setup_type,
                'risk_level': r.risk_level, 'top_headline': top_headline,
                'reasons': r.reasons, 'warnings': (r.warnings or []) + (s.warnings if s else []),
            })
        rows.sort(key=lambda x: x['composite_score'], reverse=True)
        store.save_catalysts(all_cats)
        return {'market_source': market_source, 'news_source': news_source, 'rows': rows, 'warning': 'Educational signal research only; validate chart, filings, liquidity and risk before any real trade.'}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f'{type(exc).__name__}: {exc}')

@app.get('/v3/catalysts/latest')
def v3_latest_catalysts(limit: int = 100, symbol: str | None = None):
    return {'rows': V3Store().latest_catalysts(limit=limit, symbol=symbol)}

@app.get('/v3/export/{table}')
def v3_export(table: str):
    try:
        return {'path': V3Store().export_table_csv(table)}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@app.post('/v2/trade-plans')
def v2_create_trade_plan(req: TradePlanRequest):
    plan = build_trade_plan(req.symbol, req.entry_price, req.account_size, req.risk_pct, req.stop_pct, req.target_pct, req.notes)
    plan_id = V3Store().create_trade_plan(plan)
    return {'id': plan_id, 'plan': plan}

@app.get('/v2/trade-plans')
def v2_list_trade_plans(limit: int = 100, status: str | None = None):
    return {'rows': V3Store().list_trade_plans(limit=limit, status=status)}

@app.delete('/v2/trade-plans/{plan_id}')
def v2_delete_trade_plan(plan_id: int):
    try:
        return V3Store().delete_trade_plan(plan_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

@app.post('/v2/paper-trades/enter/{plan_id}')
def v2_enter_paper_trade(plan_id: int):
    try:
        trade_id = V3Store().enter_paper_trade(plan_id)
        return {'id': trade_id, 'status': 'OPEN'}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

@app.get('/v2/paper-trades')
def v2_list_paper_trades(limit: int = 100, status: str | None = None):
    return {'rows': V3Store().list_paper_trades(limit=limit, status=status)}

@app.post('/v2/paper-trades/{trade_id}/close')
def v2_close_paper_trade(trade_id: int, req: ClosePaperTradeRequest):
    try:
        return V3Store().close_paper_trade(trade_id, req.exit_price, notes=req.notes)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

@app.get('/v2/portfolio/summary')
def v2_portfolio_summary():
    return V3Store().portfolio_summary()

V4_DASHBOARD_HTML = r'''
<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ARGUS V4 ML Signal Ranker</title>
<style>
body{margin:0;font-family:Inter,Segoe UI,Arial,sans-serif;background:#08101f;color:#eaf0ff}header{padding:26px 34px 12px;display:flex;justify-content:space-between;align-items:flex-end}h1{margin:0}.sub,.small{color:#91a3c8;font-size:13px}main{padding:16px 34px 42px}.panel{background:#111b31;border:1px solid #263554;border-radius:22px;padding:18px;margin-bottom:16px}.controls{display:grid;grid-template-columns:160px 1fr 90px 170px 150px 150px;gap:12px;align-items:end}label{display:block;text-transform:uppercase;color:#91a3c8;font-size:12px;margin-bottom:6px}input,select{width:100%;padding:12px;border-radius:14px;border:1px solid #263554;background:#0b1326;color:#eaf0ff}button{cursor:pointer;border:0;border-radius:14px;padding:12px 16px;font-weight:800;color:#07101d;background:linear-gradient(135deg,#7dd3fc,#a7f3d0)}button.ghost{background:#0b1326;color:#eaf0ff;border:1px solid #263554}table{width:100%;border-collapse:separate;border-spacing:0 10px}th{text-align:left;color:#91a3c8;font-size:12px;text-transform:uppercase;padding:0 10px}td{background:#0b1326;border-top:1px solid #263554;border-bottom:1px solid #263554;padding:12px 10px}td:first-child{border-left:1px solid #263554;border-radius:14px 0 0 14px;font-weight:800}td:last-child{border-right:1px solid #263554;border-radius:0 14px 14px 0}.badge{display:inline-block;border-radius:999px;padding:5px 9px;font-size:12px;font-weight:900}.a{background:#22c55e;color:#052e16}.b{background:#f59e0b;color:#422006}.c{background:#334155;color:#dbeafe}.d{background:#ef4444;color:#450a0a}.cards{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}.card{background:#0b1326;border:1px solid #263554;border-radius:18px;padding:14px}.num{font-size:24px;font-weight:900;color:#7dd3fc}.mono{font-family:Consolas,monospace;white-space:pre-wrap}.status{min-height:22px;color:#91a3c8;margin:12px 0}@media(max-width:1100px){.controls,.cards{grid-template-columns:1fr 1fr}}@media(max-width:720px){header{display:block;padding:22px}main{padding:14px}.controls,.cards{grid-template-columns:1fr}}
</style></head><body>
<header><div><h1>ARGUS Core V4 — ML Signal Ranker</h1><div class="sub"><a href="/" style="color:#7dd3fc;font-weight:900">Classic Dashboard</a> · <a href="/v3" style="color:#7dd3fc;font-weight:900">V3 Catalyst</a> · Technical + Catalyst + ML ranking</div></div><div class="small" id="health">Checking…</div></header>
<main>
<section class="panel"><div class="controls">
<div><label>Market Source</label><select id="source"><option value="demo">Demo / Offline</option><option value="tvscreener">TradingView Live</option></select></div>
<div><label>Symbols</label><input id="symbols" value="NVDA,AMD,PLTR,AVGO,TSM,MSFT,META,GOOGL,AMZN,TSLA"></div>
<div><label>Limit</label><input id="limit" type="number" value="25"></div>
<div><label>News Source</label><select id="newsSource"><option value="demo">Demo News</option><option value="yahoo_rss">Yahoo RSS</option></select></div>
<button onclick="runV4()">Run V4 Scan</button><button class="ghost" onclick="trainModel()">Train Model</button>
</div><div class="small">V4 ranker is advisory only. Use it to prioritize research, not as an automatic buy signal.</div></section>
<div class="status" id="status">Ready.</div>
<section class="panel"><div class="cards"><div class="card"><div class="small">Model Mode</div><div class="num" id="mode">-</div></div><div class="card"><div class="small">Samples</div><div class="num" id="samples">0</div></div><div class="card"><div class="small">Positive</div><div class="num" id="positive">0</div></div><div class="card"><div class="small">Latest Result</div><div class="num" id="latest">-</div></div></div></section>
<section class="panel"><h3>ML Ranked Opportunities</h3><table><thead><tr><th>#</th><th>Symbol</th><th>Price</th><th>Tech</th><th>Fusion</th><th>ML</th><th>Bucket</th><th>Decision</th><th>Setup</th><th>Reason</th></tr></thead><tbody id="rows"><tr><td colspan="10" class="small">No scan yet.</td></tr></tbody></table></section>
<section class="panel"><h3>Model Info</h3><pre class="small mono" id="modelInfo">Loading…</pre></section>
</main>
<script>
function esc(s){return String(s??'').replace(/[&<>"']/g,m=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));}
function bucketCls(b){if(b==='A_SETUP')return'a'; if(b==='B_WATCH')return'b'; if(b==='D_AVOID')return'd'; return'c';}
async function health(){try{let r=await fetch('/health'),j=await r.json();document.getElementById('health').textContent='Engine '+(j.status||'online');}catch(e){document.getElementById('health').textContent='Engine check failed';}}
async function loadModel(){try{let r=await fetch('/v4/model'),j=await r.json();document.getElementById('mode').textContent=j.mode||'-';document.getElementById('samples').textContent=j.sample_count||0;document.getElementById('positive').textContent=j.positive_count||0;document.getElementById('modelInfo').textContent=JSON.stringify(j,null,2);}catch(e){document.getElementById('modelInfo').textContent=e.message;}}
async function runV4(){document.getElementById('status').textContent='Running V4 ML scan…';let qs=new URLSearchParams({source:document.getElementById('source').value, symbols:document.getElementById('symbols').value, limit:document.getElementById('limit').value, news_source:document.getElementById('newsSource').value});try{let r=await fetch('/v4/rank-scan?'+qs.toString()),j=await r.json();if(!r.ok)throw new Error(j.detail||JSON.stringify(j));document.getElementById('latest').textContent=(j.results||[]).length+' rows';document.getElementById('status').textContent=`V4 complete · ${j.model.mode} · saved ${j.saved_predictions}`;let rows=j.results||[];document.getElementById('rows').innerHTML=rows.length?rows.map((x,i)=>{let s=x.snapshot||{};return `<tr><td>${i+1}</td><td>${esc(s.symbol)}</td><td>${s.price??''}</td><td>${Number(x.score||0).toFixed(1)}</td><td>${Number(x.fusion_score||x.score||0).toFixed(1)}</td><td><b>${Number(x.ml_score||0).toFixed(1)}</b></td><td><span class="badge ${bucketCls(x.rank_bucket)}">${esc(x.rank_bucket)}</span></td><td>${esc(x.decision)}</td><td>${esc(x.setup_type)}</td><td class="small">${esc((x.reasons||[]).slice(0,2).join('; '))}</td></tr>`}).join(''):'<tr><td colspan="10" class="small">No result.</td></tr>';loadModel();}catch(e){document.getElementById('status').textContent='V4 scan failed: '+e.message;}}
async function trainModel(){document.getElementById('status').textContent='Training local model from closed journal outcomes…';try{let r=await fetch('/v4/train',{method:'POST'}),j=await r.json();if(!r.ok)throw new Error(j.detail||JSON.stringify(j));document.getElementById('status').textContent=j.trained?'Training complete.':'Training skipped: '+j.reason;loadModel();}catch(e){document.getElementById('status').textContent='Train failed: '+e.message;}}
health();loadModel();
</script></body></html>
'''

@app.get('/version')
def version():
    return {'version': VERSION, 'name': 'ARGUS Core', 'stage': 'V4_COMPLETE_ML_SIGNAL_RANKER'}

@app.get('/v4', response_class=HTMLResponse)
def v4_dashboard():
    return V4_DASHBOARD_HTML

@app.get('/v4/model')
def v4_model_info():
    return MLSignalRanker().model_info().__dict__

@app.post('/v4/train')
def v4_train():
    return MLTrainer().train()

@app.get('/v4/predictions/latest')
def v4_latest_predictions(limit: int = 100):
    return {'items': MLStore().latest_predictions(limit=limit)}

@app.get('/v4/rank-scan')
def v4_rank_scan(source: str = 'demo', symbols: str | None = None, limit: int = 25, news_source: str = 'demo'):
    sym_list = [s.strip().upper() for s in symbols.split(',') if s.strip()] if symbols else None
    try:
        scanner = ArgusScanner(source=source, persist=True)
        technical = scanner.scan_us(limit=limit, symbols=sym_list, use_regime_gate=True)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f'Market scan failed: {type(exc).__name__}: {exc}')
    rows = [r.model_dump() if hasattr(r, 'model_dump') else dict(r) for r in technical]
    for row in rows:
        row.setdefault('fusion_score', row.get('score', 0))
        row.setdefault('catalyst_score', 0)
    ranked = MLSignalRanker().rank(rows)
    saved = MLStore().save_predictions(ranked)
    return {'source': source, 'news_source': news_source, 'model': MLSignalRanker().model_info().__dict__, 'saved_predictions': saved, 'results': ranked}
