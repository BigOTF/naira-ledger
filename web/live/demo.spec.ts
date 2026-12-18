import {expect,test} from "@playwright/test";

for (const width of [1280,390]) {
  test("public guest demo at "+width,async({page})=>{
    await page.setViewportSize({width,height:900});
    const errors:string[]=[];
    page.on("pageerror",error=>errors.push(error.name));
    // Static HTML appears before React attaches the upload handlers.
    const session=page.waitForResponse(r=>new URL(r.url()).pathname==="/session",{timeout:120000});
    await page.goto("/",{waitUntil:"domcontentloaded"});
    expect((await session).status()).toBe(200);
    await expect(page.getByText(/Temporary demo/)).toBeVisible();
    const upload=page.waitForResponse(r=>new URL(r.url()).pathname==="/upload" && r.request().method()==="POST",{timeout:60000});
    await page.getByRole("button",{name:"Try a sample statement"}).click();
    const response=await upload;
    expect(response.status()).toBe(201);
    const receipt=await response.json();
    const guest=(await response.request().allHeaders()).authorization;
    expect(receipt.transaction_count).toBe(12);
    expect(guest.startsWith("Bearer guest-")).toBeTruthy();
    try{
      await expect(page.locator("tbody tr")).toHaveCount(12);
      expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
      await page.getByRole("button",{name:"Ask your statement"}).click();
      const dialog=page.getByRole("dialog");
      for(const [question,expected] of [
        ["How much did I spend on transport?","₦17,600.00"],
        ["How much did I pay in fees?","₦250.00"],
        ["What was my largest debit?","₦120,000.00"],
        ["Chart my spending by category","₦17,600.00"]
      ]){
        await dialog.getByRole("button",{name:question,exact:true}).click();
        await dialog.getByRole("button",{name:"Ask",exact:true}).click();
        const latest=dialog.locator("article").last();
        await expect(latest.locator("strong")).toHaveText(question);
        await expect(latest).toContainText(expected);
      }
      await expect(dialog.locator(".trend")).toBeVisible();
      await dialog.getByLabel("Close chat").click();
      for(const [label,ext] of [["Download PDF summary",".pdf"],["Export Excel workbook",".xlsx"]]){
        const download=page.waitForEvent("download");
        await page.getByText(label,{exact:true}).click();
        const file=await download;
        expect(file.suggestedFilename().endsWith(ext)).toBeTruthy();
        expect(await file.failure()).toBeNull();
      }
      expect(errors).toEqual([]);
    }finally{
      const cleanup=await page.request.post("/privacy",{headers:{Authorization:guest,"X-Ledger":"1"},
        data:{statement_id:receipt.statement_id,action:"delete"}});
      expect(cleanup.ok()).toBe(true);
    }
  });
}
