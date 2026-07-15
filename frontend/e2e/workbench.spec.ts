import { expect, test } from "@playwright/test";

const resetUrl = "http://127.0.0.1:8000/api/system/reset";

test.afterEach(async ({ request }) => {
  await request.post(resetUrl);
});

test("analysis, human decision, audit, and operations journey", async ({ page, request }) => {
  const reset = await request.post(resetUrl);
  expect(reset.ok()).toBeTruthy();

  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Exception workbench" })).toBeVisible();
  await expect(page.getByText("PO-1114", { exact: true }).first()).toBeVisible();
  await expect(
    page.getByRole("heading", { level: 1, name: "Unverified supplier bank-account change" }),
  ).toBeVisible();

  await page.getByRole("button", { name: "Run agentic analysis" }).click();
  await expect(page.getByRole("heading", { name: "Block" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Unverified payment account" })).toBeVisible();
  await expect(page.getByText("SEC-2.4", { exact: true })).toBeVisible();
  await expect(page.getByText("Generate Governed Explanation")).toBeVisible();
  await expect(page.getByRole("button", { name: "Approve" })).toBeDisabled();
  await expect(page.getByText(/Approval is disabled by the critical control/)).toBeVisible();

  await page
    .getByPlaceholder("Document the control basis for your decision…")
    .fill("Bank details require independent supplier verification before payment release.");
  await page.getByRole("button", { name: "Escalate" }).click();
  await expect(page.getByRole("heading", { name: "Decision recorded: Escalated" })).toBeVisible();
  await expect(page.getByText("Human Decision", { exact: true })).toBeVisible();

  await page.getByRole("button", { name: "Operations" }).click();
  await expect(page.getByRole("heading", { name: "Operations & governance" })).toBeVisible();
  await expect(page.locator(".stat-card").filter({ hasText: "Human decisions" })).toContainText("1");
  await expect(page.getByText("PO-1114", { exact: true })).toBeVisible();

  await page.getByRole("button", { name: "Run evaluation suite" }).click();
  await expect(page.getByText("100%", { exact: true })).toBeVisible();
  await expect(page.getByText(/6\/6 cases passed/)).toBeVisible();
});
