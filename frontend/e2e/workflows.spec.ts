import { test, expect } from "@playwright/test";

for (const scenario of ["Salaried example", "Business example", "Extraction review"]) {
  test(scenario + " through download", async ({ page }) => {
    const errors: string[] = [];
    page.on("pageerror", error => errors.push(error.message));
    await page.goto("/");
    await expect(page.getByText("Offline demonstration", { exact: true })).toBeVisible();
    await page.getByRole("button", { name: new RegExp(scenario) }).click();
    await page.getByRole("button", { name: "Start preparing return" }).click();
    if (scenario === "Extraction review") {
      await page.getByLabel(/Corrected amount for Gross Salary/).fill("1000000");
      await page.getByRole("button", { name: "Confirm and continue" }).click();
    }
    if (scenario === "Business example") {
      await page.getByRole("button", { name: /Opt in to Section/ }).click();
    }
    await page.getByRole("textbox", { name: /Your answer/ }).waitFor();
    await page.reload();
    await page.getByRole("textbox", { name: /Your answer/ }).fill("10000");
    await page.getByRole("button", { name: "Send", exact: true }).click();
    await expect(page.getByRole("button", { name: "Choose a regime" })).toBeDisabled();
    await page.getByRole("button", { name: "Select", exact: true }).click();
    await page.getByRole("button", { name: /^Confirm .*Regime$/ }).click();
    await expect(page.getByRole("heading", { name: "Your draft computation is ready" })).toBeVisible();
    const expectedBalance = scenario === "Salaried example" ? "₹20,000" :
      scenario === "Extraction review" ? "₹65,800" : "₹0";
    await expect(page.getByText(expectedBalance, { exact: true }).first()).toBeVisible();
    if (scenario === "Salaried example") {
      await expect(page.getByText("Standard deduction (Section 16)", { exact: true })).toBeVisible();
      await expect(page.getByText("(₹75,000)", { exact: true })).toBeVisible();
      await page.getByText("Show slab calculation for AY 2025–26").click();
      await expect(page.getByText("₹2,25,000 at 20%")).toBeVisible();
      await expect(page.getByText("₹45,000", { exact: true }).first()).toBeVisible();
    }
    const download = page.waitForEvent("download");
    await page.getByRole("button", { name: /Computation JSON/ }).click();
    expect((await download).suggestedFilename()).toMatch(/\.json$/);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    expect(errors).toEqual([]);
  });
}

test("expired session offers recovery", async ({ page }) => {
  await page.goto("/processing/expired");
  await expect(page.getByRole("heading", { name: "Processing stopped" })).toBeVisible();
  await page.getByRole("button", { name: "Start a new session" }).click();
  await expect(page.getByRole("heading", { name: "Upload your documents" })).toBeVisible();
});

test("a saved 80G block offers correction and exclusion", async ({ page }) => {
  // Supply a legacy checkpoint snapshot. The API suite exercises the actual replay.
  const root = "**/api/sessions/donation";
  await page.route(root + "/results", route => route.fulfill({ json: {
    session_id: "donation", status: "blocked", can_review_donation: true,
    final_outputs_ready: false, errors: [], audit_trail: [],
    validation_flags: [{ field: "80G", severity: "error", issue: "Review the donation." }],
  } }));
  await page.route(root + "/review-donation", route => route.fulfill({ json: { status: "resumed" } }));
  await page.route(root + "/events", route => route.fulfill({
    contentType: "text/event-stream",
    body: "data: " + JSON.stringify({
      phase: "reconciliation_done", percent: 65, status: "waiting_for_input", audit_trail: [],
      interrupt_id: "review", errors: [],
      interrupt_data: { type: "donation_review", reported_amount: 9000, cash_limit: 2000 },
    }) + "\n\n",
  }));
  await page.route(root + "/resume", route => route.fulfill({ json: { status: "resumed" } }));
  await page.goto("/results/donation");
  await page.getByRole("button", { name: "Review donation" }).click();
  await page.getByLabel("Payment method").selectOption("cash");
  await expect(page.getByRole("alert")).toContainText("₹2,000");
  const claim = page.getByRole("button", { name: "Include in old-regime comparison" });
  await expect(claim).toBeDisabled();
  await expect(page.getByRole("button", { name: "Continue without claiming 80G" })).toBeEnabled();
  await page.getByLabel("Amount donated").fill("1500");
  await page.getByLabel("Schedule 80G category").selectOption("D");
  await page.getByRole("checkbox").check();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  const request = page.waitForRequest("**/sessions/donation/resume");
  await claim.click();
  expect((await request).postDataJSON()).toEqual({
    interrupt_id: "review",
    user_input: { action: "claim", amount: "1500", payment_mode: "cash", category: "D", confirmed: true },
  });
});


test("mismatched documents block both draft downloads", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Tax period").selectOption("FY2024-25");
  await page.locator('input[type="file"]').setInputFiles([
    "public/samples/salaried_form16.pdf", "public/samples/business_profit_loss.pdf",
  ]);
  await page.getByRole("button", { name: "Start preparing return" }).click();
  await page.getByRole("button", { name: /Opt in to Section/ }).click();
  await page.getByRole("textbox", { name: /Your answer/ }).fill("0");
  await page.getByRole("button", { name: "Send", exact: true }).click();
  await page.getByRole("button", { name: "Select", exact: true }).click();
  await page.getByRole("button", { name: /^Confirm .*Regime$/ }).click();
  await expect(page.getByText("Validation blocked the draft", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: /Computation JSON|Summary PDF/ })).toHaveCount(0);
  await expect(page.getByText("Deduction planning estimates")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Start a new session" })).toBeVisible();
});

for (const [key, liability, balance] of [
  ["FY2024-25", 130000, 20000], ["FY2025-26", 97500, -12500], ["TY2026-27", 97500, -12500],
] as const) {
  test(key + " salary, TDS and both downloads", async ({ page }) => {
    await page.goto("/");
    const period = page.getByLabel("Tax period");
    await expect(period).toHaveValue("TY2026-27");
    await period.selectOption(key);
    const year = key.slice(2, 6);
    await page.locator('input[type=file]').setInputFiles([
      "public/samples/salary_" + year + ".pdf", "public/samples/credits_" + year + ".pdf",
    ]);
    await page.getByRole("button", { name: "Start preparing return" }).click();
    await page.getByRole("textbox", { name: /Your answer/ }).fill("0");
    await page.getByRole("button", { name: "Send", exact: true }).click();
    await page.getByRole("button", { name: "Select", exact: true }).click();
    await page.getByRole("button", { name: "Confirm New Regime", exact: true }).click();
    await expect(page.getByText(balance > 0 ? "₹20,000" : "₹12,500", { exact: true }).first()).toBeVisible();
    await page.getByText(/Show slab calculation/).click();
    await expect(page.getByText(balance > 0 ? "₹2,25,000 at 20%" : "₹2,25,000 at 15%")).toBeVisible();
    for (const title of ["Computation JSON", "Summary PDF"]) {
      const event = page.waitForEvent("download");
      await page.getByRole("button", { name: new RegExp(title) }).click();
      const download = await event;
      const stream = await download.createReadStream();
      const chunks = [];
      for await (const chunk of stream) chunks.push(chunk);
      const bytes = Buffer.concat(chunks);
      if (title.endsWith("PDF")) {
        expect(bytes.subarray(0, 5).toString()).toBe("%PDF-");
      } else {
        const draft = JSON.parse(bytes.toString());
        expect(draft.TaxPolicy.tax_period).toBe(key);
        expect(draft.TaxComputation.TotalTaxLiability).toBe(liability);
        expect(draft.Comparison.new_regime.net_payable_or_refund).toBe(balance);
        expect(draft.Comparison.old_regime.total_tax_liability).toBe(209851.2);
      }
    }
    await page.reload();
    await expect(page.getByText(balance > 0 ? "₹20,000" : "₹12,500", { exact: true }).first()).toBeVisible();
  });
}

test("mixed income periods block before the interview", async ({page}) => {
  await page.goto("/");
  await expect(page.getByLabel("Tax period")).toHaveValue("TY2026-27");
  await page.locator("input[type=file]").setInputFiles(["public/samples/salary_2026.pdf","public/samples/credits_2025.pdf"]);
  await page.getByRole("button", {name:"Start preparing return"}).click();
  await expect(page.getByText(/conflicts with TY 2026-27/)).toBeVisible();
  await expect(page.getByRole("button",{name:/Computation JSON|Summary PDF/})).toHaveCount(0);
});
