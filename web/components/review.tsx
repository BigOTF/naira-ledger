"use client";

import React, { useEffect, useState } from "react";
import { loadReview, money } from "../lib/statements";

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

  if (failed) return <div role="alert">Could not load this statement.
    <button onClick={() => {setFailed(false); retry(attempt + 1);}}>Retry</button></div>;
  return data ? <Ledger {...data}/> : <p role="status">Loading transactions…</p>;
}

function Ledger({rows, flags}:Data) {
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [flagged, setFlagged] = useState(false);
  const [page, setPage] = useState(0);
  const reasons = new Map<number, string[]>();
  for (const flag of flags) {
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

  return <>
    <div className="summary">
      <div>Money in<strong>{total("credit")}</strong></div>
      <div>Money out<strong>{total("debit")}</strong></div>
      <div>Flagged transactions<strong>{reasons.size}</strong></div>
    </div>
    <section className="ledger">
      <h2>Transactions</h2>
      <div className="toolbar filters">
        <input aria-label="Search descriptions" placeholder="Search descriptions" value={search}
          onChange={e => {setSearch(e.target.value); setPage(0);}}/>
        <select aria-label="Category" value={category} onChange={e => {setCategory(e.target.value); setPage(0);}}>
          <option value="">All categories</option>
          {categories.map(c => <option key={c} value={c}>{c.replaceAll("_"," ")}</option>)}
        </select>
        <button aria-pressed={flagged} onClick={() => {setFlagged(!flagged); setPage(0);}}>Flagged only</button>
      </div>
      {!visible.length ? <p role="status">No matching transactions.</p> :
        <div className="scroll"><table>
          <thead><tr><th>Date</th><th>Description</th><th>Category</th><th>Amount</th><th>Balance</th></tr></thead>
          <tbody>{visible.slice(page*size,(page+1)*size).map(row =>
            <tr key={row.id}>
              <td>{row.date.slice(0,10).split("-").reverse().join("/")}</td>
              <td>{row.description}{reasons.get(row.id)?.map(reason =>
                <small key={reason}>{reason}</small>)}</td>
              <td><span>{row.category.replaceAll("_"," ")}</span></td>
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
