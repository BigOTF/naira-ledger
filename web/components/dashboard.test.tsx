import {expect,it} from "vitest";
import {summarize} from "./dashboard";
export const debit={id:1,description:"Market",category:"fees",direction:"debit" as const,date:"2026-01-01",amount_kobo:BigInt(101),balance_kobo:null};
it("compares monthly expenses and handles no inflows",()=>{
  expect(summarize([debit]).rate).toBeNull();
  const stats=summarize([debit,{...debit,date:"2026-02-01",category:"food"},{...debit,direction:"credit",amount_kobo:BigInt(404)}]);
  expect(stats).toMatchObject({net:BigInt(202),rate:BigInt(50),fees:BigInt(101),top:[["MARKET",BigInt(101)]]});
  expect(stats.months).toEqual(stats.days.map(([date,v])=>[date.slice(0,7),v]));
});
