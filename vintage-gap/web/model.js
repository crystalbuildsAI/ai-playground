"use strict";

const stepMonth = (m,n) => {
  const x = Number(m.slice(0,4))*12 + Number(m.slice(-2))-1+n;
  return Math.floor(x/12)+"-"+String(x%12+1).padStart(2,"0");
};

function baselineCSV(rows, threshold) {
  // Use records known well before the target month, with no imputation.
  const history = [];
  let cursor=0;
  const example=["month,threshold_k,p"];
  for(const r of rows){
    const cutoff=stepMonth(r.month,-3);
    while (cursor<rows.length && rows[cursor].month<=cutoff) {
      history.push(+(rows[cursor++].first>threshold));
      if(history.length>36) history.shift();
    }
    if(history.length===36) example.push([r.month,threshold,(history.reduce((a,b)=>a+b)/36).toFixed(6)].join(","));
  }
  return example.join("\n");
}

function scoreForecasts(records, threshold, text) {
  // Month, threshold and probability cannot contain commas or line breaks.
  const fieldsOf = line => line.split(",").map(s => {
    const value=s.trim();
    return /^"[^"]*"$/.test(value) ? value.slice(1,-1).trim() : value;
  });
  const lines=text.trim().split(/\r\n?|\n/);
  if (fieldsOf(lines.shift()).join(",")!=="month,threshold_k,p" || !lines.length) throw Error("Start with month,threshold_k,p and include at least one forecast.");
  const seen=new Set();
  const table=lines.map((line,i)=>{
    const fields=fieldsOf(line);
    const [date,t,value]=fields;
    const r=records.get(date), p=Number(value);
    if (!r||seen.has(date)) throw Error(`Row ${i+2} has an unknown or duplicate month.`);
    if (t!==String(threshold)) throw Error(`Row ${i+2} uses a different threshold. Select the matching event first.`);
    if (fields.length!==3 || !/^(?:\d+(?:\.\d*)?|\.\d+)(?:e[-+]?\d+)?$/i.test(value) || !(p>=0 && p<=1))
      throw Error(`Row ${i+2} needs a probability from 0 to 1.`);
    seen.add(date);
    const a=(p-(r.first>threshold))**2, b=(p-(r.third>threshold))**2;
    return {date,p,a,b,delta:b-a,changed:(r.first>threshold)!==(r.third>threshold)};
  });
  const n=table.length;
  const average=field=>table.reduce((sum,row)=>sum+row[field],0)/n;
  const a=average("a"), b=average("b");
  return {table,n,a,b};
}

if (typeof module !== "undefined") module.exports={baselineCSV,scoreForecasts};
