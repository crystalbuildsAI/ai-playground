"use strict";
const $ = id => document.getElementById(id);
const today = Math.floor(Date.now() / 86400000);
const storageKey = "forecast-duel:" + data.due;
const names = ["You", "GPT-4.1", "Claude 3.7 Sonnet"];
const icons = [
  '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
  '<path d="M12 2 22 8 22 16 12 22 2 16 2 8Z M2 8 12 14 22 8 M12 14V22 M12 2V8"/>',
  '<path d="M12 2V22 M2 12H22 M5 5L19 19 M5 19L19 5"/>'
];
const arrow = '<svg aria-hidden="true" viewBox="0 0 22 20" width="20" height="20"><path d="M1 10h18m-7-7 7 7-7 7" fill="none" stroke="currentColor" stroke-width="2"/></svg>';
const sourceNames = {infer:"INFER", metaculus:"Metaculus", polymarket:"Polymarket", manifold:"Manifold"};
const escapeHTML = text => String(text).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const percent = p => Number((100*p).toFixed(1)) + "%";
const formatDate = date => new Date(date + "T00:00:00Z").toLocaleDateString("en-GB", {day:"numeric",month:"short",year:"numeric",timeZone:"UTC"});
const summaryLink = card => `<a href="${escapeHTML(card.url)}" target="_blank" rel="noopener">${sourceNames[card.source]} →</a>`;
const round = day => ({day, deck:dailyDeck(data.cards, day), guesses:[], revealed:false});
const daily = round(today);
let practice = round(today+1);
let state = daily;

function storageBlocked() { $("local").textContent = "Progress kept in this tab only"; }

try {
  restoreDaily(daily, JSON.parse(localStorage.getItem(storageKey)));
} catch { storageBlocked(); }

function persist() {
  if (state !== daily) return;
  const {day, guesses, revealed} = state;
  try { localStorage.setItem(storageKey, JSON.stringify({day, key:deckKey(daily.deck), guesses, revealed})); }
  catch { storageBlocked(); }
}

function scoreboard(stats, card) {
  $("board").innerHTML = names.map((name, i) => {
    const p = card ? [state.guesses[state.guesses.length-1], ...card.forecasts][i] : null;
    const caption = card ? `<small>${percent(p)} Yes · ${brier(p,card.result).toFixed(3)} loss</small>` : "";
    return `<div class="row"><span class="badge ${["you","gpt","claude"][i]}">
      <svg aria-hidden="true" viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2">${icons[i]}</svg>
      </span><div>${name}${caption}</div><b>${stats ? stats[i].mean.toFixed(3) : "—"}</b></div>`;
  }).join("");
}

function status(card, i) {
  const parts = state.deck.map((_,j) => `<i class="${j < state.guesses.length ? "done" : i===j ? "now" : ""}"></i>`).join("");
  return `<div class="status micro"><span class="topic">${escapeHTML(card.topic)}</span>
    <span class="counter">Question ${i+1} / 5</span><div class="bands" aria-hidden="true">${parts}</div></div>
    <h2 class="question">${escapeHTML(card.title)}</h2>
    <details><summary>What counts as Yes?</summary><p>${escapeHTML(card.rule)}</p></details>
    <div class="clue">
      <svg aria-hidden="true" width="18" height="18" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M3 3v14h14M6 12l4-5 3 2 4-6"/></svg>
      ${sourceNames[card.source]} on 1 May 2025 <strong>${percent(card.market)} Yes</strong>
    </div>`;
}

function question(card, i) {
  $("play").innerHTML = status(card,i) + `<form id="guess" class="form">
    <div class="line"><label for="chance">Your chance of Yes</label><output id="reading" for="chance">50%</output></div>
    <input type="range" min="0" max="100" value="50" id="chance" style="--pos:50%">
    <div class="line ends"><span>0% · No</span><span>100% · Yes</span></div>
    <button class="cta">Lock in &amp; reveal ${arrow}</button>
    </form>`;
  $("chance").oninput = event => {
    const label = event.target.value + "%";
    $("reading").textContent = label;
    event.target.style.setProperty("--pos",label);
  };
  $("guess").onsubmit = e => {
    e.preventDefault();
    if (state.revealed) return;
    state.guesses.push(Number($("chance").value)/100);
    state.revealed = true;
    persist();
    render(true);
  };
}

function reveal(card, i) {
  const p = state.guesses[i];
  $("play").innerHTML = status(card,i) + `<div class="reveal">
    <h2>Resolved ${card.result ? "Yes" : "No"}</h2>
    <p>Archive date · ${formatDate(card.resolved)} · ${summaryLink(card)}</p>
    <p>You gave Yes ${percent(p)}. This question adds (${p.toFixed(2)} − ${card.result})² = <b>${brier(p, card.result).toFixed(4)}</b> to your total loss.</p>
    <button class="cta" id="next">${i===4 ? "View round results" : "Next question"} ${arrow}</button></div>`;
  $("next").onclick = () => { state.revealed = false; persist(); render(true); };
}

function report(stats) {
  const me = stats[0];
  const gap = Math.abs(me.gap) < 1e-9 ? "matched the observed rate" :
    `ran ${(Math.abs(me.gap)*100).toFixed(1)} percentage points ${me.gap > 0 ? "above" : "below"} the observed rate`;
  $("play").innerHTML = `<div class="report"><div class="micro">5 of 5 · Round complete</div>
    <h2>Your Brier score is ${me.mean.toFixed(3)}</h2>
    <p>You forecast ${percent(me.forecast)} Yes on average. ${percent(me.rate)} resolved Yes. Your average ${gap}. Five questions give only a rough calibration check.</p>
    <p><b>Review your calls</b> · Select a question to see the original market.</p>
    ${state.deck.map((c,i) => `<div class="entry"><a href="${escapeHTML(c.url)}" target="_blank" rel="noopener">${escapeHTML(c.title)}</a>
      <span><b>${percent(state.guesses[i])} → ${c.result ? "Yes" : "No"}</b>Loss ${brier(state.guesses[i],c.result).toFixed(3)}</span></div>`).join("")}
    <button class="cta" id="another">Play a practice round ${arrow}</button>
    <button class="subtle" id="save">Download round JSON</button></div>`;
  $("another").onclick = () => {
    if (practice.guesses.length === 5 && !practice.revealed) {
      practice = round(practice.day >= today+4 ? today+1 : practice.day+1);
    }
    state = practice;
    render(true);
  };
  $("save").onclick = () => {
    const output = {source:"ForecastBench · https://forecastbench.org/datasets/",
      attribution:"Selected and adapted from Forecasting Research Institute data © 2024–2025",
      dataLicense:"https://creativecommons.org/licenses/by-sa/4.0/",
      due:data.due, freeze:data.freeze, revision:data.revision,
      models:data.models, stats, questions:state.deck.map((card,i)=>({...card, you:state.guesses[i]}))};
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([JSON.stringify(output,null,2)], {type:"application/json"}));
    link.download = "forecast-duel-round.json";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1500);
  };
}

function render(moveFocus=false) {
  const {guesses, deck, revealed} = state;
  const index = guesses.length - Number(revealed);
  const stats = guesses.length ? score(deck, guesses) : null;
  $("heading").textContent = state === daily ? "The daily five" : "Practice round";
  $("daily").setAttribute("aria-pressed", String(state === daily));
  $("practice").setAttribute("aria-pressed", String(state === practice));
  scoreboard(stats, revealed ? deck[index] : null);
  if (index === deck.length) report(stats);
  else if (revealed) reveal(deck[index], index);
  else question(deck[index], index);
  if (moveFocus) {
    const title = $("play").querySelector(revealed ? ".reveal h2" : "h2");
    title.tabIndex = -1;
    title.focus({preventScroll:true});
    if (window.scrollY > 100) window.scrollTo(0,0);
  }
}

$("help").onclick = () => $("info").showModal();
$("daily").onclick = () => { if (state!==daily) {state=daily;render();} };
$("practice").onclick = () => { if (state!==practice) {state=practice;render();} };
render();
