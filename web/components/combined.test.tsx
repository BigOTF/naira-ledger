import {it,expect} from "vitest";
import {combine} from "./combined";
it("preserves within-file repeats, matches across sources once and remaps flags",()=>{
  const row={id:1,date:"2026-01-01",description:"TRF",category:"transfer",direction:"debit" as const,amount_kobo:BigInt("9007199254740993"),balance_kobo:null};
  const data=combine([{source:"a",rows:[row,{...row,id:2}],flags:[]},
    {source:"b",rows:[row,{...row,id:2,direction:"credit"}],flags:[{transaction_id:2,kind:"test",reason:"review"}]}]);
  expect([...data.overlaps]).toEqual([3]);
  expect(data.pairs).toEqual(new Set([1,4]));
  expect(data.flags[0].transaction_id).toBe(4);
  expect(data.sources.get(4)).toBe("b");
});
