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
