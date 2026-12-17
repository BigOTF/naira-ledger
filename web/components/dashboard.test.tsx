import {expect,it} from "vitest";
import {summarize,recurring} from "./dashboard";
export const debit={id:1,description:"Market",category:"fees",direction:"debit" as const,date:"2026-01-01",amount_kobo:BigInt(101),balance_kobo:null};
it("distinguishes monthly payroll and weekly bills from duplicates",()=>{
  const salary={...debit,direction:"credit" as const,category:"salary",description:"JAN SALARY",date:"2026-01-31"};
  expect(recurring([salary,{...salary,description:"FEB SALARY",amount_kobo:BigInt(90),date:"2026-02-28"}]))
    .toMatchObject([{salary:true,cadence:"Monthly",amount:BigInt(90)}]);
  expect(recurring([debit,debit])).toEqual([]);
  expect(recurring([debit,{...debit,date:"2026-02-19"}])).toEqual([]);
  expect(recurring([debit,{...debit,date:"2026-01-08"},{...debit,date:"2026-01-15"}])[0].cadence).toBe("Weekly");
});

it("compares monthly expenses and handles no inflows",()=>{
  expect(summarize([debit]).rate).toBeNull();
  const stats=summarize([debit,{...debit,date:"2026-02-01",category:"food"},{...debit,direction:"credit",amount_kobo:BigInt(404)}]);
  expect(stats).toMatchObject({net:BigInt(202),rate:BigInt(50),fees:BigInt(101),top:[["MARKET",BigInt(101)]]});
  expect(stats.months).toEqual(stats.days.map(([date,v])=>[date.slice(0,7),v]));
});
