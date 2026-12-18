"use client";

import React, {useEffect,useRef,useState} from "react";
import {accountRequest, type Saved} from "../lib/statements";
import {UserRound} from "lucide-react";
import Recovery from "./recovery";

export default function Account({open,compare}:{open:(receipt?:Saved)=>void;compare:(ids:string[])=>void}){
  const [ids,setIds]=useState<string[]>([]);
  const dialog=useRef<HTMLDialogElement>(null);
  const [items,setItems]=useState<Saved[]>([]);
  const [name,setName]=useState("");
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [register,setRegister]=useState(false);
  const [reset,setReset]=useState(false);
  const [code,setCode]=useState("");
  const [history,setHistory]=useState(false);

  useEffect(()=>{
    sessionStorage.removeItem("ledger-token");
    sessionStorage.removeItem("ledger-name");
    let active=true;
    accountRequest("/session").then(user=>{if(active)setName(user.username||"");}).catch(()=>{});
    return ()=>{active=false;};
  },[]);

  function show(mode:"history"|"login"|"signup"){
    setReset(false);
    setCode("");
    setRegister(mode==="signup");
    setHistory(mode==="history");
    setError("");
    dialog.current?.showModal();
    if(mode==="history") void refresh();
  }

  async function refresh(){
    setBusy(true);
    setError("");
    setItems([]);
    setIds([]);
    try {setItems(await accountRequest("/history"));}
    catch {setError("History unavailable. If your session expired, sign out and sign in again.");}
    finally {setBusy(false);}
  }
  async function submit(event:React.FormEvent<HTMLFormElement>){
    event.preventDefault();
    const form=event.currentTarget;
    const data=new FormData(form);
    setBusy(true);
    setError("");
    try{
      const result=await accountRequest(reset?"/account/reset":register?"/account/register":"/account/login",Object.fromEntries(data));
      setName(result.username);
      setCode(result.recovery_code||"");
      form.reset();
      open();
      setHistory(true);
      await refresh();
    }catch(err){setError(err instanceof Error && err.message.startsWith("Too many")?err.message:"Check your username, password or recovery code.");}
    finally{setBusy(false);}
  }
  async function logout(){
    setBusy(true);
    try {await accountRequest("/logout",{});}
    catch {setHistory(true);setError("Could not sign out. Check the connection and retry.");dialog.current?.showModal();return;}
    finally {setBusy(false);}
    setItems([]);
    setCode("");
    setName("");
    setRegister(false);
    setError("");
    open();
    dialog.current?.close();
  }
  return <>
    <button disabled={busy} onClick={()=>show("history")}>History</button>
    {name ? <>
      <span className="identity"><UserRound/>{name}</span>
      <button className="secondary" disabled={busy} onClick={logout}>Sign out</button>
    </> : <>
      <button disabled={busy} onClick={()=>show("login")}>Sign in</button>
      <button disabled={busy} className="primary" onClick={()=>show("signup")}>Sign up</button>
    </>}
    <dialog className="account" ref={dialog} aria-label="Account and history"
      onClose={()=>{setCode("");dialog.current?.querySelector("form")?.reset();}}>
      <button className="close" aria-label="Close account" onClick={()=>dialog.current?.close()}>×</button>
      <h2>{history ? (name?"Signed in as "+name:"Guest history") : reset?"Reset password":register?"Create account":"Sign in"}</h2>
      {code&&<p>Save this recovery code in a password manager now. If you forget your password, use it once to reset it. We only show it once.<br/><code>{code}</code></p>}
      {history && name && <Recovery key={name} signedIn onVerified={()=>setCode("")}/>}
      {history ? (name && <button disabled={busy} className="secondary" onClick={logout}>Sign out</button>) :
        <>
          {!reset&&<p>{register?"Create an account":"Sign in"} before uploading to save statements, reopen them on any device and compare months in History. Guest uploads stay separate in this tab.</p>}
          {reset&&<Recovery signedIn={false} onVerified={()=>{}}/>}
          <form key={reset?"reset":register?"register":"login"} onSubmit={submit}>
            <label>Username<input name="username" required pattern="[a-zA-Z0-9_\-]{3,32}" autoComplete="username"
              placeholder="3–32 letters, numbers, _ or -"/></label>
            {reset&&<label>Email or saved recovery code<input name="code" type="password" required autoComplete="one-time-code"/></label>}
            <label>{reset?"New password":"Password"}<input type="password" name="password" required minLength={10} maxLength={128}
              autoComplete={register||reset?"new-password":"current-password"} placeholder="10–128 characters"/></label>
            <button className="primary" disabled={busy}>{reset?"Reset password":register?"Register":"Sign in"}</button>
          </form>
          {!reset&&<button disabled={busy} onClick={()=>{setRegister(!register);setError("");}}>{register?"Use existing account":"Create account"}</button>}
          {!register&&<button disabled={busy} onClick={()=>{setReset(!reset);setError("");}}>{reset?"Back to sign in":"Forgot password?"}</button>}
        </>}
      {error && <p role="alert">{error}</p>}
      {history && <>
      {name ? <h3>Saved statements</h3> : <p>Guest uploads stay separate. Sign in before uploading to keep access across visits.</p>}
      {busy?"Please wait…":!items.length?"No statements here yet.":items.map(item=>
        <section key={item.statement_id} style={{display:"flex",gap:12}}>
        {items.length>1 && <input style={{width:18,flexShrink:0}} type="checkbox" aria-label={"Include "+item.statement_id.slice(0,6)}
          checked={ids.includes(item.statement_id)} onChange={e=>setIds(e.target.checked?[...ids,item.statement_id]:ids.filter(id=>id!==item.statement_id))}/>}
        <button className="secondary" onClick={()=>{open(item);dialog.current?.close();}}>
          {item.first} – {item.last} · {item.transaction_count} transactions · {item.statement_id.slice(0,6)}
          {item.expires && " · expires "+new Date(item.expires*1000).toLocaleDateString()}
        </button></section>)}
      {items.length>1 && <button className="primary" disabled={ids.length<2} onClick={()=>{compare(ids);dialog.current?.close();}}>Combine selected ({ids.length})</button>}
      </>}
    </dialog>
  </>;
}
