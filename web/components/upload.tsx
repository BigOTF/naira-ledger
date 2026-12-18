"use client";

import React, { useRef, useState } from "react";
import { ArrowRight, ArrowUpFromLine, FileCheck2, FileText, LockKeyhole, ShieldCheck, LoaderCircle, Play } from "lucide-react";
import Folder from "./folder";
import {sampleStatement} from "../lib/demo";
import {downloadReport} from "../lib/statements";
import Review from "./review";
import Chat from "./chat";
import { PdfPasswordError, privacy, uploadStatement, type Receipt } from "../lib/statements";

export default function Upload({initial}:{initial?:Receipt & {first:string;last:string}}={}) {
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState("");
  const [locked, setLocked] = useState(false);
  const password = useRef<HTMLInputElement>(null);
  const [receipt, setReceipt] = useState<Receipt | null>(initial??null);

  const [notice,setNotice]=useState("");
  async function retain(days:number){
    if(!receipt || busy) return;
    if(days<0 && !window.confirm("Permanently delete this statement and its chat from this server?")) return;
    setBusy(true);
    try{
      await privacy(receipt.statement_id,days<0?"delete":"schedule",Math.max(0,days));
      if(days<0){setReceipt(null);setFile(null);}
      else setNotice(days?"Deletion scheduled in "+days+" day(s) on next access.":"Automatic deletion cancelled.");
    }catch{setNotice("Could not update privacy settings. Please retry.");}
    finally{setBusy(false);}
  }

  function choose(files: FileList | null) {
    if (busy || !files?.length) return;
    setFile(null);
    setLocked(false);
    setReceipt(null);
    const selected = files[0];
    if (files.length !== 1 || !/\.(csv|pdf)$/i.test(selected.name)) {
      setError("Choose one CSV or PDF file.");
    } else if (!selected.size || selected.size > 2 * 1024 * 1024) {
      setError("Choose a non-empty file up to 2 MiB.");
    } else {
      setError("");
      setFile(selected);
    }
  }

  async function submit(selected: File) {
    if (busy) return;
    setFile(selected);
    setBusy(true);
    setError("");
    try {
      const request = uploadStatement(selected, password.current?.value);
      if (password.current) password.current.value = "";
      const result = await request;
      setLocked(false);
      setReceipt(result);
      setNotice("");
    } catch (problem) {
      if (problem instanceof PdfPasswordError) setLocked(true);
      setError(problem instanceof Error && !(problem instanceof TypeError)
        ? problem.message : "Could not reach the server. Check your connection and retry.");
    } finally {
      setBusy(false);
    }
  }


  if (receipt) {
    return <section className="workspace">
      <div className="workspace-title">
        <div>
          <h1>{file?.name??(initial?.first+" – "+initial?.last)}</h1>
          <p>{receipt.transaction_count} {receipt.transaction_count === 1 ? "transaction" : "transactions"} processed.</p>
        </div>
        <button className="secondary" onClick={() => { setReceipt(null); setFile(null); }}>
          <ArrowUpFromLine/>Upload another statement
        </button>
      </div>
      <div className="toolbar" style={{justifyContent:"flex-start",gap:10}}>
        {(["pdf","xlsx"] as const).map(kind=><button disabled={busy} key={kind} onClick={async()=>{
          setError("");setBusy(true);
          try{await downloadReport(receipt.statement_id,kind);}
          catch{setError("Could not download this report. Please try again.");}
          finally{setBusy(false);}
        }}>{kind==="pdf"?"Download PDF summary":"Export Excel workbook"}</button>)}
        {error&&<p role="alert">{error}</p>}
      </div>
      <details className="surface">
        <summary>Privacy &amp; deletion</summary>
        <p>Statements stay on this server until deleted. Expired statements are removed on the next statement request.</p>
        <div className="toolbar" style={{flexWrap:"wrap"}}>
          {[1,7,30,0,-1].map(d=><button key={d} disabled={busy} onClick={()=>retain(d)}>
            {d<0?"Delete now":d===0?"Cancel expiry":"Delete in "+d+(d===1?" day":" days")}
          </button>)}
        </div>
        {notice && <p role="status">{notice}</p>}
      </details>
      <Review key={receipt.statement_id} id={receipt.statement_id} />
      <Chat id={receipt.statement_id} />
    </section>;
  }

  return <section className="landing">
    {process.env.NEXT_PUBLIC_BUNDLED==="1" && <p className="note">Temporary demo · Use the sample or synthetic data only. Saved data may expire.</p>}
    <h1>Your money, <em>in focus.</em></h1>
    <p className="intro">See where your money goes, spot unusual payments<br className="wide"/> and ask questions about your bank statement.</p>
    <form className="upload" onSubmit={event => {event.preventDefault(); if(file) submit(file);}}>
      <label className={dragging ? "drop active" : "drop"}
        onDragOver={event => { event.preventDefault(); setDragging(true); }}
        onDragLeave={() => setDragging(false)}
        onDrop={event => { event.preventDefault(); setDragging(false); choose(event.dataTransfer.files); }}>
        <input aria-label="Choose CSV or PDF file" disabled={busy} type="file" accept=".csv,text/csv,.pdf,application/pdf"
          onChange={event => { choose(event.target.files); event.target.value = ""; }} />
        {!file ? <Folder/> : <span className="chosen">{locked ? <LockKeyhole/> : <FileCheck2/>}</span>}
        <strong>{file?.name ?? "Drop your CSV or PDF here"}</strong>
        <span className="metadata">{file ? Math.ceil(file.size / 1024) + " KB" : "Bank statements up to 2 MiB"}</span>
        {file ? <span className="change">Change file</span> :
          <span className="primary"><ArrowUpFromLine/>Choose file</span>}
      </label>
      {locked && <label className="password">PDF password
        <input ref={password} type="password" required disabled={busy} autoComplete="off" />
        <small>Used only to open this PDF. It won’t be saved.</small>
      </label>}
      {error && <p role="alert">{error}</p>}
      {file && <button className="primary submit" disabled={busy}>
        {busy ? <><LoaderCircle className="spin"/>Analysing…</> : <>{locked ? "Unlock and analyse" : "Analyse statement"}<ArrowRight/></>}
      </button>}
      <p className="note"><ShieldCheck/>Your file is processed without sending it to AI.</p>
    </form>
    {!file && <button className="sample" onClick={() => submit(sampleStatement())}><Play/>Try a sample statement</button>}
    <p className="tip"><FileText/>Text-based PDFs only. Locked files are supported.</p>
  </section>;
}
