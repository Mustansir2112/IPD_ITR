// Local Ollama integration test. Run against the isolated loopback API and Vite.
const { chromium } = require("../frontend/node_modules/playwright");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const dir = ".pytest_cache/period-local";
const periods = [["TY2026-27", 97500, -12500], ["FY2025-26", 97500, -12500], ["FY2024-25", 130000, 20000]];
async function check(browser, [period, tax, net]) {
  const page = await browser.newPage();
  const year = period.slice(2, 6);
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  await page.goto("http://127.0.0.1:5187/");
  await page.getByLabel("Tax period").selectOption(period);
  await page.locator("input[type=file]").setInputFiles(["salary","credits"].map(k => "frontend/public/samples/"+k+"_"+year+".pdf"));
  await page.getByRole("button", {name:"Start preparing return"}).click();
  await page.waitForURL("**/processing/*");
  console.log(period, "submitted");
  const sid = page.url().split("/").at(-1);
  const endpoint = "http://127.0.0.1:8027/sessions/"+sid+"/results";
  let prior;
  for (let i=0; i<225; i++) {
    await page.waitForTimeout(2000);
    const data = await (await page.request.get(endpoint)).json();
    const phase = data.status + " " + (data.audit_trail.at(-1) || "").split(":")[0];
    if (phase !== prior) console.log(period, phase);
    prior = phase;
    if (["error","blocked"].includes(data.status)) throw Error(JSON.stringify(data.validation_flags));
    if (data.status === "complete") break;
    if (data.status !== "waiting_for_input") continue;
    const answer = page.getByRole("textbox",{name:/Your answer/});
    const select = page.getByRole("button",{name:"Select",exact:true});
    if (await answer.isVisible()) {
      await answer.fill("done");
      await page.getByRole("button",{name:"Send",exact:true}).click();
    } else if (await select.isVisible()) {
      await select.click();
      await page.getByRole("button",{name:/^Confirm .*Regime$/}).click();
    } else if (await page.getByRole("button",{name:"Confirm and continue"}).isVisible()) {
      throw Error("Unexpected extraction review: "+(await page.locator("main").innerText()).slice(-490));
    }
  }
  await page.waitForURL("**/results/*");
  const result = await (await page.request.get(endpoint)).json();
  assert.equal(result.status,"complete");
  assert.equal(result.policy.tax_period,period);
  assert.equal(result.recommended_regime,"new");
  assert.equal(result.final_tax_breakdown.total_tax_liability,tax);
  assert.equal(result.final_tax_breakdown.net_payable_or_refund,net);
  assert.equal(result.final_tax_breakdown.standard_deduction,75000);
  assert.equal(result.old_regime.total_tax_liability,209851.2);
  assert.ok(result.evidence.some(e=>e.field==="gross_salary" && e.page===1 && e.value===1500000));
  await page.getByText(/Show slab calculation/).click();
  await page.getByText(net<0?"₹12,500":"₹20,000",{exact:true}).first().waitFor();
  for (const [title,ext] of [["Summary PDF","pdf"],["Computation JSON","json"]]) {
    const download = page.waitForEvent("download");
    await page.getByRole("button",{name:new RegExp(title)}).click();
    await (await download).saveAs(dir+"/"+year+"."+ext);
  }
  const json = JSON.parse(fs.readFileSync(dir+"/"+year+".json","utf8"));
  assert.deepEqual(json.Comparison.new_regime,result.new_regime);
  assert.deepEqual(json.Comparison.old_regime,result.old_regime);
  assert.equal(json.TaxPolicy.tax_period,period);
  assert.deepEqual(errors,[]);
  console.log(period,"verified",tax,net);
  await page.close();
}
(async()=>{
  fs.mkdirSync(dir,{recursive:true});
  const browser = await chromium.launch({channel:"chrome",headless:true});
  try {
    for(const row of periods) {
      if(process.argv.length>2&&!process.argv.slice(2).includes(row[0])) continue;
      try {await check(browser,row)} catch(e){console.error(row[0],e.message.slice(0,560));process.exitCode=1}
    }
  } finally {await browser.close()}
})().catch(e=>{console.error(e.message);process.exitCode=1});
