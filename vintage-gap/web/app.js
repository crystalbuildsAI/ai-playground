"use strict";
const $ = id => document.getElementById(id);
const {rows, meta} = JSON.parse($("data").textContent);
const names = "January February March April May June July August September October November December".split(" ");
const records = new Map(rows.map(r => [r.month, r]));
const last = rows[rows.length-1].month;
const label = m => names[+m.slice(-2)-1] + " " + m.slice(0,4);
const short = m => names[+m.slice(-2)-1].slice(0,3) + " " + m.slice(0,4);
const pretty = n => n == null ? "N/A" : (n>0 ? "+" : n<0 ? "−" : "") + Math.abs(n).toLocaleString("en-US") + "k";
const asPct = n => (100*n).toFixed(1)+"%";
let threshold = 0, selected = "2025-06", flips=[], table=[], useBaseline=true;
const direction = r => r.first <= threshold && r.third > threshold ? "up" :
                        r.first > threshold && r.third <= threshold ? "down" : "";
const desc = r => `${label(r.month)} · ${pretty(r.first)} → ${pretty(r.third)}`;
$("period").textContent = rows[0].month.slice(0,4) + " – " + last.slice(0,4);
$("updated").textContent = "BLS • Source updated " + meta.modified + " · Through " + short(last);

function download(name, grid) {
  const a = document.createElement("a");
  const csv = grid.map(row=>row.join(",")).join("\r\n") + "\r\n";
  a.href = URL.createObjectURL(new Blob([csv], {type:"text/csv;charset=utf-8"}));
  a.download = name + ".csv";
  a.click();
  setTimeout(()=> URL.revokeObjectURL(a.href),1500);
}
$("pairs").onclick = () => download("payrolls-"+threshold, [
  ["month","first_k","second_k","third_k","threshold_k","outcome_1","outcome_3","changed"],
  ...rows.map(r=>[r.month,r.first,r.second,r.third,threshold,+ (r.first>threshold),+ (r.third>threshold),+!!direction(r)])]);

// The two selected case studies link to the original publication for each dot.
const archives = {
  "2025-06":["07032025","08012025","09052025"],
  "2023-09":["10062023","11032023","12082023"]
};
function plot(r) {
  const values = [r.first, r.second, r.third];
  const scale = values.filter(n=>n!=null).concat([threshold]);
  const low = Math.min(...scale), high = Math.max(...scale);
  const y = n => high===low ? 86 : 123 - (n-low)/(high-low)*85;
  const x = i => 68 + i*192;
  const coords = values.map((v,i)=> v==null ? "" : x(i)+","+y(v)).join(" ");
  const text = (x,y,txt,size,fill) => `<text x="${x}" y="${y}" font-size="${size}" text-anchor="middle" fill="${fill}">${txt}</text>`;
  let svg = `<svg viewBox="0 0 520 185" role="img" aria-label="${desc(r)}. Second estimate ${pretty(r.second)}.">
    <path d="M0 ${y(threshold)}H520" stroke="#aaaec0" stroke-width="1.3" stroke-dasharray="4 4"/>
    <polyline points="${coords}" fill="none" stroke="#1b2439" stroke-width="2.7" ${r.second==null ? 'stroke-dasharray="4 6"' : ""}/>`;
  values.forEach((v,i)=>{
    if (v!=null) {
      const color = v>threshold ? "#2d50c3" : "#bd4c1b";
      const labelY = y(v) + (v<=threshold && y(v)<107 ? 29 : -15);
      svg += `<circle cx="${x(i)}" cy="${y(v)}" r="7" fill="${color}" stroke="white" stroke-width="2.5"/>`;
      svg += text(x(i),labelY,pretty(v),20,color);
    } else svg += text(x(i),60,"N/A",18,"#566077");
    svg += text(x(i),171,["First","Second","Third"][i],16,"#505972");
  });
  $("plot").innerHTML=svg+"</svg>";
  const archived = archives[r.month];
  if (archived) {
    $("sources").innerHTML=archived.map(d => {
      const date = names[+d.slice(0,2)-1].slice(0,3) + " " + Number(d.slice(2,4)) + ", " + d.slice(4);
      return `<a href="https://www.bls.gov/news.release/archives/empsit_${d}.htm" target="_blank" rel="noreferrer">${date} →</a>`;
    }).join("");
  } else {
    $("sources").innerHTML=`<span>${r.third>threshold ? "Yes" : "No"} on third release · ${pretty(r.third-r.first)} net revision</span><a target="_blank" rel="noreferrer" href="${meta.url}#${r.month.slice(0,4)}">BLS table →</a>`;
  }
}
function select(m, moveFocus=false) {
  const prior = $("m"+selected);
  if (prior) {prior.setAttribute("aria-pressed","false"); prior.tabIndex=-1;}
  selected=m;
  const current=$("m"+m);
  current.tabIndex=0;
  current.setAttribute("aria-pressed","true");
  if (moveFocus) current.focus({preventScroll:true});
  const r=records.get(m);
  $("month").textContent=label(m)+"  ·  "+(r.first>threshold?"Yes":"No")+" → "+(r.third>threshold?"Yes":"No");
  $("focus").textContent=desc(r);
  plot(r);
}
function step(dir) {
  const choices = dir===1 ? flips : flips.slice().reverse();
  const found = choices.find(r=>dir===1 ? r.month>selected : r.month<selected);
  if(choices.length) select((found || choices[0]).month);
}
$("previous").onclick=()=>step(-1);
$("following").onclick=()=>step(1);

function matrix() {
  const firstYear=+rows[0].month.slice(0,4);
  const lastYear=+last.slice(0,4);
  const capacity=innerWidth<530?16:innerWidth<840?24:48;
  const years=lastYear-firstYear+1;
  const chunk=Math.ceil(years/Math.ceil(years/capacity));
  const container=$("matrix");
  container.replaceChildren();
  for (let start=firstYear; start<=lastYear; start+=chunk) {
    const span=Math.min(chunk,lastYear-start+1);
    const panel=document.createElement("div");
    panel.className="grid";
    panel.style.setProperty("--columns",span);
    names.forEach((name,i)=>{
      const title=document.createElement("label");
      title.textContent=name.slice(0,3);
      panel.append(title);
      for (let y=start;y<start+span;y++) {
        const m=y+"-"+String(i+1).padStart(2,"0");
        const r=records.get(m);
        const b=document.createElement(r?"button":"i");
        b.className="cell "+(r?direction(r):"void");
        if (r) {
          b.id="m"+m;
          b.title=desc(r);
          b.tabIndex=-1;
          b.setAttribute("aria-label",b.title);
          b.setAttribute("aria-pressed","false");
          b.onclick=()=>select(m);
          b.onmouseenter=()=>{$("focus").textContent=b.title;};
          b.onmouseleave=()=>{$("focus").textContent=desc(records.get(selected));};
          b.onkeydown=e=>{
            const jump={ArrowRight:12,ArrowLeft:-12,ArrowDown:1,ArrowUp:-1}[e.key];
            if (!jump) return;
            e.preventDefault();
            let next=stepMonth(m,jump);
            while(next>=rows[0].month && next<=last && !records.has(next)) next=stepMonth(next,jump);
            if(records.has(next)) select(next,true);
          };
        }
        panel.append(b);
      }
    });
    panel.append(document.createElement("span"));
    for(let j=0;j<span;j++){
      const year=document.createElement("span");
      year.className="year";
      if((j%(capacity===48?6:4)===0 && j<span-3) || j===span-1)
        year.textContent=start+j;
      if(j===span-1) year.style.justifySelf="end";
      panel.append(year);
    }
    container.append(panel);
  }
  select(selected);
}

function baseline() {
  $("input").value=baselineCSV(rows,threshold);
  useBaseline=true;
  evaluate();
}
function clearScores() {
  table=[];
  $("result").textContent="Run the audit to score the current data.";
  $("impact").replaceChildren();
  $("description").textContent="Supply month,threshold_k,p in a plain CSV. Each month must match a published pair. Nothing is uploaded.";
  $("results").hidden=true;
}
function evaluate() {
  clearScores();
  try {
    const result=scoreForecasts(records,threshold,$("input").value);
    table=result.table;
    const {n,a,b}=result;
    const changed=table.filter(t=>t.changed).sort((a,b)=>Math.abs(b.delta)-Math.abs(a.delta));
    $("result").innerHTML=`<div class="row"><div>First estimate<b>${a.toFixed(4)}</b></div><div>Third estimate<b>${b.toFixed(4)}</b></div></div><p>${changed.length} of ${n} outcomes changed. ${Math.abs(a-b)<0.00005 ? "The absolute score difference is below 0.00005." : "The same forecasts scored "+Math.abs(a-b).toFixed(4)+" points "+(b>a?"higher":"lower")+" on the third release."}</p>`;
    if(changed.length) $("impact").innerHTML=`<h2>Largest changes in squared error</h2>
      <table><thead><tr><th>Month</th><th>Probability</th><th>First</th><th>Third</th><th>Change</th></tr></thead><tbody>${changed.slice(0,8).map(t=>`<tr><td>${t.date}</td><td>${asPct(t.p)}</td><td>${t.a.toFixed(4)}</td><td>${t.b.toFixed(4)}</td><td class="${t.delta>0?"orange":"blue"}">${t.delta>0?"+":""}${t.delta.toFixed(4)}</td></tr>`).join("")}</tbody></table>`;
    $("results").hidden=false;
    if(useBaseline) $("description").textContent="The baseline uses the share of Yes outcomes in the previous 36 comparable first estimates. A three-month lag keeps the target and its two immediate predecessors out of the sample.";
  } catch (e) { $("result").textContent=e.message; }
}
$("results").onclick=()=>download("scores-"+threshold,[
  ["month","threshold_k","p","first_loss","third_loss","delta"],
  ...table.map(t=>[t.date,threshold,t.p,t.a,t.b,t.delta])]);
$("run").onclick=evaluate;
$("input").oninput=()=>{useBaseline=false; clearScores();};
$("pick").onchange=async e=>{
  const file=e.target.files[0];
  if(!file)return;
  useBaseline=false; clearScores(); $("input").value="";
  if (file.size>200000) { $("result").textContent="Use a CSV under 200 KB.";return; }
  try {
    $("input").value=await file.text();
    evaluate();
  } catch {
    $("result").textContent="Could not read the file. Choose a plain CSV file.";
  } finally {
    e.target.value="";
  }
};
$("reset").onclick=baseline;

function update(level) {
  threshold=level;
  document.querySelectorAll("[data-level]").forEach(b=>b.setAttribute("aria-pressed",+b.dataset.level===threshold));
  $("title").textContent=level?`Did payrolls rise by over ${level}k?`:"Did payrolls grow?";
  flips=rows.filter(r=>direction(r));
  const up=flips.filter(r=>direction(r)==="up").length;
  $("lead").textContent=`${flips.length} answers changed.`;
  $("message").textContent=`For ${asPct(flips.length/rows.length)} of ${rows.length} months, the answer depends on which release you use to score a forecast.`;
  $("up").textContent=up;
  $("down").textContent=flips.length-up;
  $("still").textContent=rows.length-flips.length;
  selected=threshold===0&&records.has("2025-06")?"2025-06":(flips[flips.length-1] || rows[0]).month;
  matrix();
  if(useBaseline)baseline();else clearScores();
}
function route() {
  const scoring=location.hash==="#score";
  $("overview").setAttribute("aria-pressed",!scoring);
  $("scoring").setAttribute("aria-pressed",scoring);
  $("map").hidden=scoring;
  $("audit").hidden=!scoring;
  if(!scoring) matrix();
}
$("overview").onclick=()=>{location.hash="map";};
$("scoring").onclick=()=>{location.hash="score";};
document.querySelectorAll("[data-level]").forEach(b=>b.onclick=()=>update(+b.dataset.level));
window.addEventListener("hashchange",route);
let frame;
window.addEventListener("resize",()=>{cancelAnimationFrame(frame);frame=requestAnimationFrame(matrix);});
update(0);
route();
