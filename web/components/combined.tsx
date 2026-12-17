"use client";
import React,{useEffect,useState} from "react";
import {loadReview,type Transaction} from "../lib/statements";
import {Ledger} from "./review";

type Group=Awaited<ReturnType<typeof loadReview>> & {source:string};
export function combine(groups:Group[]){
  const rows:Transaction[]=[],flags:Group["flags"]=[];
  const sources=new Map<number,string>(),overlaps=new Set<number>(),pairs=new Set<number>();
  const seen=new Map<string,number>(),pending=new Map<string,Transaction[]>();
  for(const group of groups){
    const counts=new Map<string,number>(),ids=new Map<number,number>();
    for(const original of group.rows){
      const row={...original,id:rows.length+1};
      rows.push(row);
      sources.set(row.id,group.source);
      ids.set(original.id,row.id);
      const key=JSON.stringify([row.date,row.description.trim().toLowerCase(),row.direction,String(row.amount_kobo),String(row.balance_kobo)]);
      const count=(counts.get(key)??0)+1;
      counts.set(key,count);
      if((seen.get(key)??0)>=count){overlaps.add(row.id);continue;}
      if(row.category!=="transfer") continue;
      const match=row.date.slice(0,10)+":"+row.amount_kobo;
      const pool=pending.get(match)??[];
      const index=pool.findIndex(r=>r.direction!==row.direction && sources.get(r.id)!==group.source);
      if(index>=0){pairs.add(row.id);pairs.add(pool.splice(index,1)[0].id);}
      else pool.push(row);
      pending.set(match,pool);
    }
    for(const [key,count] of counts) seen.set(key,Math.max(count,seen.get(key)??0));
    for(const flag of group.flags) flags.push({...flag,transaction_id:ids.get(flag.transaction_id)!});
  }
  rows.sort((a,b)=>b.date.localeCompare(a.date));
  return {rows,flags,sources,overlaps,pairs};
}

export default function Combined({ids,close}:{ids:string[];close:()=>void}){
  const [data,setData]=useState<ReturnType<typeof combine>>();
  const [failed,fail]=useState(false);
  const [dedup,setDedup]=useState(false),[internal,setInternal]=useState(false);
  useEffect(()=>{
    const controller=new AbortController();
    Promise.all(ids.map(async source=>({...await loadReview(source,controller.signal),source})))
      .then(groups=>setData(combine(groups))).catch(()=>{if(!controller.signal.aborted) fail(true);});
    return ()=>controller.abort();
  },[ids]);
  const keep=(id:number)=>!(dedup&&data?.overlaps.has(id))&&!(internal&&data?.pairs.has(id));
  return <section className="workspace">
    <div className="workspace-title"><h1>{ids.length} statements</h1><button className="secondary" onClick={close}>Back to upload</button></div>
    {data ? <>
      <section className="surface">
        <h2>Combined review</h2>
        <p>Check matches before excluding them. Open an individual statement to edit, export or chat.</p>
        <div className="toolbar">
          <label><input type="checkbox" checked={dedup} onChange={e=>{setDedup(e.target.checked);setInternal(false);}}/> Exclude {data.overlaps.size} potential overlaps</label>
          <label><input type="checkbox" disabled={!!data.overlaps.size&&!dedup} checked={internal} onChange={e=>setInternal(e.target.checked)}/> Exclude {data.pairs.size/2} possible internal transfers (same day and amount)</label>
        </div>
      </section>
      <Ledger key={String(dedup)+internal} rows={data.rows.filter(r=>keep(r.id))} flags={data.flags.filter(f=>keep(f.transaction_id))}
        sources={new Map(data.rows.map(({id})=>[id,data.sources.get(id)!.slice(0,6)+(data.overlaps.has(id)?" · Possible overlap":data.pairs.has(id)?" · Possible internal transfer":"")]))}/>
    </>:<p role="status">{failed?"A statement is unavailable. Select again in History.":"Combining statements…"}</p>}
  </section>;
}
