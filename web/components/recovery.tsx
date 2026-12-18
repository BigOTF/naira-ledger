"use client";

import React, {useEffect, useState} from "react";
import {accountRequest} from "../lib/statements";

export default function Recovery({signedIn, onVerified}:{signedIn:boolean; onVerified:()=>void}) {
  const [status,setStatus]=useState<{enabled:boolean;verified:boolean}>();
  const [sent,setSent]=useState(false);
  const [busy,setBusy]=useState(false);
  const [notice,setNotice]=useState("");
  useEffect(()=>{
    accountRequest("/account/email").then(setStatus).catch(()=>{});
  },[signedIn]);
  if(!status?.enabled) return null;

  async function submit(event:React.FormEvent<HTMLFormElement>){
    event.preventDefault();
    const form=event.currentTarget;
    const action=!signedIn?"forgot":sent?"confirm":"start";
    setBusy(true);
    try {
      await accountRequest("/account/email/"+action,Object.fromEntries(new FormData(form)));
      form.reset();
      if(action==="confirm"){
        setStatus({enabled:true,verified:true});
        setSent(false);
        onVerified();
        setNotice("Email verified. Your previous recovery code is no longer valid.");
      } else {
        setSent(true);
        setNotice(signedIn?"Enter the code from your email within 15 minutes.":"If you linked an email, check your inbox. Enter the code below within 15 minutes.");
      }
    } catch {
      setNotice("Could not complete this request. Check your details or try again later.");
    } finally {setBusy(false);}
  }
  return <section>
    {signedIn && <p>{status.verified?"Recovery email verified.":"Add a recovery email to reset your password by email. Verification replaces your saved recovery code."}</p>}
    <details open={!signedIn || sent || undefined}>
      <summary>{signedIn?(status.verified?"Change recovery email":"Add recovery email"):"Get a reset code by email"}</summary>
      <form key={String(sent)} onSubmit={submit}>
        {!signedIn?<label>Account username<input name="username" autoComplete="username" required/></label>:
          sent?<label>Email verification code<input name="code" autoComplete="one-time-code" required/></label>:
          <><label>Recovery email<input type="email" name="email" autoComplete="email" required/></label>
          <label>Current password<input type="password" name="password" autoComplete="current-password" required/></label></>}
        <button disabled={busy} className="secondary">{sent&&signedIn?"Verify email":"Email me a code"}</button>
        {sent&&signedIn&&<button type="button" onClick={()=>{setSent(false);setNotice("");}}>Start over</button>}
      </form>
    </details>
    <p role="status">{notice}</p>
  </section>;
}
