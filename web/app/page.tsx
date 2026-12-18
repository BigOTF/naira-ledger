"use client";

import { useRef,useState } from "react";
import { motion, useReducedMotion, useScroll } from "framer-motion";
import Combined from "../components/combined";
import Account from "../components/account";
import type {Saved} from "../lib/statements";
import { CircleHelp, X, FileUp, ChartPie, MessagesSquare, UserRound } from "lucide-react";
import Upload from "../components/upload";

function Banknote() {
  return <svg className="banknote" viewBox="0 0 1440 580" preserveAspectRatio="none" aria-hidden="true">
    {Array.from({length: 72}, (_, i) => (
      <path key={i} d={`M-20 ${70 + i*6} C 240 ${-40 + i*10}, 350 ${600 - i*5}, 690 ${415 + i*3} S 1180 ${-80 + i*9}, 1460 ${160 + i*4}`}/>
    ))}
    {Array.from({length: 40}, (_, i) => (
      <path key={i} d={`M-10 ${365 + i*4} Q 200 ${85 + i*3}, 520 ${430+i*5} T 1070 ${395+i*4} T 1450 ${305+i*6}`}/>
    ))}
  </svg>;
}

export default function Home() {
  const [view,setView]=useState<{key:number;item?:Saved;ids?:string[]}>({key:0});
  const guide = useRef<HTMLDialogElement>(null);
  const guideBody = useRef<HTMLElement>(null);
  const {scrollYProgress} = useScroll({container:guideBody});
  const reducedMotion = useReducedMotion();

  function openGuide(){
    guide.current?.showModal();
    guideBody.current?.scrollTo(0,0);
  }
  return (
    <>
      <header>
        <div className="brand">
          <svg viewBox="0 0 40 40" width="38" height="38" aria-hidden="true">
            <rect width="40" height="40" rx="11" fill="#294df3"/>
            <path fill="white" d="M8 30V12l7-4v18zm9-4V8l7 6v18zm9 6V14l7-4v18z"/>
          </svg>
          Naira Ledger
        </div>
        <div className="nav">
          <button className="help" onClick={openGuide}><CircleHelp/>How it works</button>
          <Account open={item=>setView(old=>({key:old.key+1,item}))} compare={ids=>setView(old=>({key:old.key+1,ids}))}/>
        </div>
      </header>
      <main>
        <Banknote/>
        {view.ids ? <Combined key={view.key} ids={view.ids} close={()=>setView({key:view.key+1})}/> : <Upload key={view.key} initial={view.item}/>}
      </main>
      <dialog className="guide" ref={guide} aria-labelledby="guide-title"
        onClick={event=>{
          const dialog=event.currentTarget;
          if(event.target!==dialog) return;
          const {left,right,top,bottom}=dialog.getBoundingClientRect();
          const {clientX:x,clientY:y}=event;
          if(x<left || x>=right || y<top || y>=bottom) dialog.close();
        }}>
        <button className="close" aria-label="Close guide" onClick={() => guide.current?.close()}><X/></button>
        <h2 id="guide-title">How it works</h2>
        {!reducedMotion && <motion.span aria-hidden="true" className="guide-progress" style={{scaleX:scrollYProgress}}/>}
        <section className="guide-body" ref={guideBody} tabIndex={0} aria-label="Statement guide">
        <div><UserRound/><p><b>Sign in to save and compare</b>Sign up or sign in before uploading to reopen statements on another device and compare months in History. For a one-time review, continue as a guest.</p></div>
        <div><FileUp/><p><b>Choose a bank statement</b>Use a CSV or a PDF with selectable text and column headings on each page. For a locked file, enter the opening password when prompted.</p></div>
        <div><ChartPie/><p><b>Review your transactions</b>Check totals against your statement. Flagged payments are suggestions for review, not proof of fraud.</p></div>
        <div><MessagesSquare/><p><b>Ask a question</b>Questions go to the configured AI provider. Leave out sensitive details and verify the answer against the table.</p></div>
        <small>Guest history is only accessible in this tab. Signing in won’t move guest uploads into your account. Delete a statement or set an expiry to control how long it’s stored.</small>
        </section>
      </dialog>
    </>
  );
}
