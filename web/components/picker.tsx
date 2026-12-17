"use client";

import React, {useState} from "react";
import * as Select from "@radix-ui/react-select";
import {ChevronDown,Check} from "lucide-react";
import {motion,useReducedMotion,useScroll} from "framer-motion";

export function ScrollMeter(){
  const {scrollYProgress}=useScroll();
  const reduced=useReducedMotion();
  return reduced ? null : <motion.div aria-hidden className="scroll-meter" style={{scaleX:scrollYProgress}}/>;
}

type Props={label:string;value:string;options:string[];disabled?:boolean;onChange:(value:string)=>void};

export default function Picker({label,value,options,onChange,disabled}:Props){
  const [open,setOpen]=useState(false);
  const reduced=useReducedMotion();
  const transition={duration:reduced?0:0.16};
  return <Select.Root value={value||"all"} disabled={disabled} open={open}
    onOpenChange={setOpen} onValueChange={v=>onChange(v==="all"?"":v)}>
    <Select.Trigger className="tag" aria-label={label}>
      <Select.Value/>
      <motion.span transition={transition} animate={{rotate:open?180:0}}><ChevronDown size={14}/></motion.span>
    </Select.Trigger>
    <Select.Portal>
      <Select.Content position="popper" sideOffset={6} collisionPadding={12} asChild>
        <motion.div className="pick-menu" transition={transition}
          initial={reduced?false:{opacity:0,scale:.96,y:-5}} animate={{opacity:1,scale:1,y:0}}>
          <Select.Viewport>
            {options.map(c=><Select.Item key={c} value={c||"all"}>
              <Select.ItemText>{c?c.replaceAll("_"," "):"All categories"}</Select.ItemText>
              <Select.ItemIndicator><Check size={15}/></Select.ItemIndicator>
            </Select.Item>)}
          </Select.Viewport>
        </motion.div>
      </Select.Content>
    </Select.Portal>
  </Select.Root>;
}
