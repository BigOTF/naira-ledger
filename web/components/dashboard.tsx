import React, {useState} from "react";
import {money, type Transaction} from "../lib/statements";

export function summarize(rows: Transaction[]) {
  let incoming = BigInt(0), spent = BigInt(0), fees = BigInt(0);
  const payees = new Map<string,bigint>(), days = new Map<string,bigint>(), months = new Map<string,bigint>();
  function add(map: Map<string,bigint>, key:string, amount:bigint) {
    map.set(key,(map.get(key) ?? BigInt(0))+amount);
  }
  let largest: Transaction | undefined;
  for (const row of rows) {
    const amount = row.amount_kobo;
    add(months,row.date.slice(0,7),row.direction==="debit" ? amount : BigInt(0));
    if(row.direction==="credit"){ incoming+=amount; continue; }
    spent+=amount;
    if(row.category==="fees") fees+=amount;
    if(!largest || largest.amount_kobo<amount) largest=row;
    add(days,row.date.slice(0,10),amount);
    const name=row.description.toUpperCase().split(/\bOUTWARD\s+(?:TRANSFER\s+)?TO\s+.+?\s+-\s+/).pop()!.replace(/\d{6,}/g,"").replace(/\s+/g," ").trim();
    if(name && row.category!=="fees") add(payees,name,amount);
  }
  const net=incoming-spent;
  return {net,rate:incoming ? net*BigInt(100)/incoming : null,fees,largest,
    days:[...days].sort(),months:[...months].sort(),
    top:[...payees].sort((a,b)=>a[1]===b[1]?0:a[1]>b[1]?-1:1).slice(0,3)};
}

export function Bars({points}:{points:[string,bigint][]}) {
  const [selected,select]=useState("");
  const peak=points.reduce((max,[,v])=>v>max?v:max,BigInt(1));
  const [offset,setOffset]=useState(0);
  const end=offset<points.length?points.length-offset:points.length;
  const visible=points.slice(Math.max(0,end-31),end);
  const active=visible.find(([label])=>label===selected) ?? visible.at(-1);
  if(!active) return null;
  return <div className="trend">
    <output>{active[0]} · {money(active[1])}</output>
    <div>{visible.map(([label,v])=><button key={label} aria-label={label+" "+money(v)}
      aria-pressed={label===active[0]} onFocus={()=>select(label)} onClick={()=>select(label)}
      onMouseEnter={()=>select(label)} style={{height:Number(v*BigInt(100)/peak)+"%"}}/>)}</div>
    <small>{visible[0][0]} — {visible.at(-1)![0]}</small>
    {points.length>31 && <nav>
      <button disabled={end<=31} onClick={()=>setOffset(points.length-end+31)}>Previous</button>
      <button disabled={end===points.length} onClick={()=>setOffset(Math.max(0,points.length-end-31))}>Next</button>
    </nav>}
  </div>;
}

export function recurring(rows:Transaction[]) {
  const groups=new Map<string,Transaction[]>();
  for(const row of rows){
    const salary=row.direction==="credit" && row.category==="salary";
    if(!salary && row.direction!=="debit") continue;
    const label=row.description.toUpperCase().replace(/\b\d{5,}\b/g,"")
      .replace(/\b(?:JAN(?:UARY)?|FEB(?:RUARY)?|MAR(?:CH)?|APR(?:IL)?|MAY|JUN[E]?|JUL[Y]?|AUG(?:UST)?|SEP(?:TEMBER)?|OCT(?:OBER)?|NOV(?:EMBER)?|DEC(?:EMBER)?)\b/g,"")
      .replace(/\s+/g," ").trim();
    if(!label || /^(NIP|TRF|POS|WEB|TRANSFER)$/.test(label)) continue;
    const key=salary?"salary:"+label:String(row.amount_kobo)+":"+label;
    const group=groups.get(key) ?? [];
    group.push(row);
    groups.set(key,group);
  }
  return [...groups].flatMap(([key,group])=>{
    if(group.length<2) return [];
    group.sort((a,b)=>a.date.localeCompare(b.date));
    const dates=group.map(row=>Date.parse(row.date.slice(0,10)));
    const gaps=dates.slice(1).map((d,i)=>(d-dates[i])/86400000);
    const cadence=gaps.every(n=>n>=26 && n<=35) ? "Monthly" :
      gaps.length>=2 && gaps.every(n=>n>=6 && n<=8) ? "Weekly" : "";
    return cadence ? [{key,cadence,label:key.slice(key.indexOf(":")+1),
      salary:key.startsWith("salary:"),count:group.length,amount:group.at(-1)!.amount_kobo}] : [];
  });
}

export function insights(rows:Transaction[],stats=summarize(rows)):string[] {
  if(!stats.days.length) return [];
  const totals=new Map<string,bigint>();
  let spent=BigInt(0);
  for(const r of rows) if(r.direction==="debit"){
    spent+=r.amount_kobo;
    totals.set(r.category,(totals.get(r.category)??BigInt(0))+r.amount_kobo);
  }
  const biggest=(a:[string,bigint],b:[string,bigint])=>a[1]>=b[1]?a:b;
  const [category,value]=[...totals].reduce(biggest);
  const [date,amount]=stats.days.reduce(biggest);
  const share=String(value*BigInt(100)/spent);
  const notes=[category==="unknown" ? share+"% of outflows are uncategorised. Edit their categories below for a clearer breakdown." :
    "Your largest spending category was "+category.replaceAll("_"," ")+", about "+share+"% of outflows ("+money(value)+")."];
  if(stats.days.length>1) notes.push("Outflows peaked on "+date+" at "+money(amount)+".");
  if(stats.net<0) notes.push("Money out exceeded money in by "+money(-stats.net)+" during this period.");
  if(stats.fees>0 && stats.fees<spent) notes.push("Fees accounted for about "+String(stats.fees*BigInt(100)/spent)+"% of outflows.");
  return notes;
}

export default function Dashboard({rows}:{rows:Transaction[]}) {
  const stats=summarize(rows);
  const notes=insights(rows,stats);
  const patterns=recurring(rows);
  const [monthly,setMonthly]=useState(false);
  return <section className="surface finances">
    <div><h2>Cash flow</h2>
      <p>Net flow · {money(stats.net)}</p>
      <p>Share of inflows retained · {stats.rate===null?"N/A":String(stats.rate)+"%"}</p>
      <p>Bank charges · {money(stats.fees)}</p>
      {stats.largest && <p>Largest debit · {money(stats.largest.amount_kobo)} <time>{stats.largest.date.slice(0,10)}</time></p>}
    </div>
    {!!stats.days.length && <div><h2>Spending trend</h2>
      {stats.months.length>1 && <button onClick={()=>setMonthly(!monthly)}>{monthly?"Show active days":"Compare months"}</button>}
      <Bars key={String(monthly)} points={monthly?stats.months:stats.days}/>
    </div>}
    {!!stats.top.length && <div><h2>Top outgoing payments</h2>
      {stats.top.map(([name,v])=><p className="payee" key={name}>{name}<strong>{money(v)}</strong></p>)}</div>}
    {!!patterns.length && <div><h2>Likely recurring</h2>
      {patterns.map(p=><p key={p.key}><b>{p.salary?"Salary received":"Payment"} · {p.label}</b><br/>
        {p.cadence} · {p.count} occurrences · latest {money(p.amount)}</p>)}
    </div>}
    {!!notes.length && <div style={{gridColumn:"1/-1",borderTop:"1px solid var(--line)",paddingTop:16}}>
      <h2>Statement insights</h2>
      {notes.map(note=><p key={note}>{note}</p>)}
    </div>}
  </section>;
}
