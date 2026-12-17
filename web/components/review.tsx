"use client";

import React, { useEffect, useState } from "react";
import { ArrowDownLeft, ArrowUpRight, Flag, Search } from "lucide-react";
import Picker,{ScrollMeter} from "./picker";
import Dashboard from "./dashboard";
import { correctCategory, loadReview, money } from "../lib/statements";

type Data = Awaited<ReturnType<typeof loadReview>>;
const size = 20;

export default function Review({id}: {id:string}) {
  const [data, setData] = useState<Data>();
  const [failed, setFailed] = useState(false);
  const [attempt, retry] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    loadReview(id, controller.signal).then(result => {
      if (!controller.signal.aborted) setData(result);
    }).catch(() => { if (!controller.signal.aborted) setFailed(true); });
    return () => controller.abort();
  }, [id, attempt]);

  const [saving,setSaving]=useState(false);
  const [error,setError]=useState("");
  async function change(transaction:number,value:string){
    setSaving(true);
    setError("");
    try {
      await correctCategory(id,transaction,value);
      retry(v=>v+1);
    } catch {setError("Could not save this category. Please try again.");}
    finally {setSaving(false);}
  }

  if (failed) return <div role="alert">Could not load this statement.
    <button onClick={() => {setFailed(false); retry(attempt + 1);}}>Retry</button></div>;
  return data ? <>{error && <p role="alert">{error}</p>}<Ledger {...data} saving={saving} change={change}/></> : <p role="status">Loading transactions…</p>;
}

const choices="airtime_data education fees food health refund rent salary shopping subscription transfer transport unknown utilities withdrawal".split(" ");
export function Ledger({rows, flags,saving,change,sources}:Data & {saving?:boolean;change?:(id:number,value:string)=>void;sources?:Map<number,string>}) {
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [flagged, setFlagged] = useState(false);
  const [page, setPage] = useState(0);
  const [editing,setEditing]=useState(false);
  const [dismissed,setDismissed]=useState<number[]>([]);
  const reasons = new Map<number, string[]>();
  for (const flag of flags) {
    if(dismissed.includes(flag.transaction_id)) continue;
    const list = reasons.get(flag.transaction_id) ?? [];
    list.push(flag.kind.replaceAll("_"," ") + " · " + flag.reason);
    reasons.set(flag.transaction_id, list);
  }
  const categories = Array.from(new Set(rows.map(row => row.category))).sort();
  const visible = rows.filter(row => (!flagged || reasons.has(row.id)) &&
    (!category || row.category === category) &&
    row.description.toLowerCase().includes(search.trim().toLowerCase()));
  const total = (direction: string) => money(rows.reduce((sum, row) =>
    row.direction === direction ? sum + row.amount_kobo : sum, BigInt(0)));

  const amounts = new Map<string, bigint>();
  let spent = BigInt(0);
  for (const row of rows) {
    if (row.direction !== "debit") continue;
    spent += row.amount_kobo;
    amounts.set(row.category, (amounts.get(row.category) ?? BigInt(0)) + row.amount_kobo);
  }
  const breakdown = Array.from(amounts).sort((a,b) => a[1] === b[1] ? 0 : a[1] > b[1] ? -1 : 1);
  const colors = ["#3053ec","#17a992","#f7ad53","#9973ea","#f37991","#5db7ee","#68728b","#ad6391","#3d8276"];
  return <>
    <ScrollMeter/>
    <div className="summary">
      <div><ArrowDownLeft/>Money in<strong>{total("credit")}</strong></div>
      <div><ArrowUpRight/>Money out<strong>{total("debit")}</strong></div>
      <div><Flag/>Flagged transactions<strong>{reasons.size}</strong></div>
    </div>
    <Dashboard rows={rows}/>
    {breakdown.length > 0 && <section className="breakdown surface">
      <h2>Spending by category</h2>
      <div className="segments" aria-hidden="true">{breakdown.map(([key,value],i) =>
        <span key={key} style={{flexGrow:Number(value * BigInt(10000) / spent),background:colors[i % colors.length]}} />)}
      </div>
      <div className="legend">{breakdown.map(([key,value],i) =>
        <button key={key} aria-pressed={category===key} onClick={() => {
          setCategory(category===key ? "" : key); setPage(0);
        }}>
          <i style={{background:colors[i % colors.length]}}/>{key.replaceAll("_"," ")} <b>{money(value)}</b>
        </button>)}
      </div>
    </section>}
    <section className="ledger surface">
      <h2>Transactions <span>{visible.length}</span></h2>
      <div className="toolbar filters">
        <label className="search"><Search/><input aria-label="Search descriptions" placeholder="Search descriptions" value={search}
          onChange={e => {setSearch(e.target.value); setPage(0);}}/></label>
        <Picker label="Category" value={category} options={["",...categories]}
          onChange={c=>{setCategory(c);setPage(0);}}/>
        {!!dismissed.length && <button onClick={()=>{setDismissed([]);setPage(0);}}>Restore flags ({dismissed.length})</button>}
        {change && <button disabled={saving} onClick={()=>setEditing(!editing)}>{editing?"Finish editing":"Edit categories"}</button>}
        <button aria-pressed={flagged} onClick={() => {setFlagged(!flagged); setPage(0);}}><Flag/>Flagged only</button>
      </div>
      {editing && <p className="edit-note">Changes save immediately to this statement. Choose Finish editing to lock the labels again.</p>}
      {!visible.length ? <p role="status">No matching transactions.</p> :
        <div className="scroll"><table>
          <thead><tr><th>Date</th><th>Description</th><th>Category</th><th>Amount</th><th>Balance</th></tr></thead>
          <tbody>{visible.slice(page*size,(page+1)*size).map(row =>
            <tr key={row.id}>
              <td>{row.date.slice(0,10).split("-").reverse().join("/")}</td>
              <td>{sources && <small>{sources.get(row.id)}</small>}{row.description}{reasons.get(row.id)?.map(reason =>
                <small key={reason}>{reason}</small>)}
                {reasons.has(row.id)&&<button className="tag" onClick={()=>{setDismissed([...dismissed,row.id]);setPage(0);}}>Dismiss for this view</button>}</td>
              <td>{change && editing?<Picker label={"Edit category for transaction "+row.id} options={choices}
                disabled={saving} value={row.category} onChange={c=>{setPage(0);change(row.id,c);}}/>:<span className="tag">{row.category.replaceAll("_"," ")}</span>}</td>
              <td className={row.direction}>{money(row.direction==="debit" ? -row.amount_kobo : row.amount_kobo)}</td>
              <td>{row.balance_kobo === null ? "—" : money(row.balance_kobo)}</td>
            </tr>)}</tbody>
        </table></div>}
      {visible.length>size && <div className="toolbar">
        <button disabled={!page} onClick={() => setPage(page-1)}>Previous</button>
        Page {page+1} of {Math.ceil(visible.length/size)}
        <button disabled={(page+1)*size>=visible.length} onClick={() => setPage(page+1)}>Next</button>
      </div>}
    </section>
  </>;
}
