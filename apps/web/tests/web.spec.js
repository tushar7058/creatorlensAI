import { test, expect } from "@playwright/test";
const result = {
	creator_id: "abc",
	display_name: "Loop Finch",
	rank: 1,
	evidence: [
		{
			evidence_id: "one",
			excerpt: "Python",
			source_uri: "https://example.invalid/demo",
			observed_at: "2026-01-01T00:00:00Z",
		},
	],
};
test.beforeEach(async ({ page }) => {
	await page.route("**/session/options", (r) =>
		r.fulfill({ json: { production: false } }),
	);
	await page.route("**/api/v1/session", (r) =>
		r.fulfill({ json: { role: "operator" } }),
	);
});
test("search states and revocation", async ({ page }) => {
	let step = 0;
	await page.route("**/search", (r) => {
		step++;
		return step === 1
			? r.fulfill({ status: 503, json: {} })
			: r.fulfill({
					json: {
						results: step === 2 ? [] : [result],
						notices: ["Lexical-only retrieval"],
					},
				});
	});
	await page.route("**/creators/*", (r) =>
		r.fulfill({ status: 404, json: {} }),
	);
	await page.goto("/");
	await page.getByLabel("Campaign brief").fill("Python");
	const submit = page.getByRole("button", { name: "Search" });
	await submit.click();
	await page.getByText("Retry", { exact: true }).click();
	await expect(page.getByText(/No matches/)).toBeVisible();
	await submit.click();
	await expect(page.getByText("Lexical-only retrieval")).toBeVisible();
	await page.getByText("Loop Finch").click();
	await expect(page.getByText(/no longer available/)).toBeVisible();
	await expect(page.getByText("Loop Finch")).toHaveCount(0);
});
test("superseded search and expiry", async ({ page }) => {
	let n = 0;
	await page.route("**/search", async (r) => {
		if (++n === 1) {
			await new Promise((resolve) => setTimeout(resolve, 500));
			return r.fulfill({ json: { results: [result], notices: [] } });
		}
		if (n === 3) return r.fulfill({ status: 401, json: {} });
		return r.fulfill({ json: { results: [], notices: [] } });
	});
	await page.goto("/");
	const input = page.getByLabel("Campaign brief");
	await input.fill("old");
	await input.press("Enter");
	await expect(page.getByText("Searching…")).toBeVisible();
	await input.fill("new");
	await input.press("Enter");
	await expect(page.getByText(/No matches/)).toBeVisible();
	await page.waitForTimeout(600);
	await expect(page.getByText("Loop Finch")).toHaveCount(0);
	await input.press("Enter");
	await expect(page.getByLabel("Password")).toBeVisible();
});
test("retry same job and stop polling", async ({ page }) => {
	const keys = [];
	let polls = 0;
	const job = {
		job_id: "abc",
		status: "partial_success",
		counters: { seen: 60 },
		enrichment: { pending: 1 },
	};
	await page.route("**/ingestions", (r) => {
		keys.push(r.request().headers()["idempotency-key"]);
		return keys.length === 1 ? r.abort() : r.fulfill({ json: job });
	});
	await page.route("**/ingestions/abc", (r) => {
		polls++;
		return r.fulfill({
			json: { ...job, enrichment: polls > 1 ? null : job.enrichment },
		});
	});
	await page.goto("/jobs");
	await page.getByText("Start demo ingestion").click();
	await page.getByText("Retry submission").click();
	expect(keys[0]).toBe(keys[1]);
	await expect(page.getByText("partial_success")).toBeVisible();
	await expect.poll(() => polls).toBe(1);
	await page.getByText("Pause").click();
	await page.getByText("Resume").click();
	await expect(page.getByText("Enrichment unavailable")).toBeVisible();
	await page.getByText("Discover", { exact: true }).click();
	await page.waitForTimeout(1100);
	expect(polls).toBe(2);
});
test("no benchmark versus report corruption", async ({ page }) => {
	let n = 0;
	await page.route("**/latest", (r) =>
		r.fulfill({
			status: ++n === 1 ? 404 : 503,
			json: {
				error: { code: n === 1 ? "NOT_EVALUATED" : "REPORT_UNAVAILABLE" },
			},
		}),
	);
	await page.goto("/evaluation");
	await expect(page.getByText("Not evaluated")).toBeVisible();
	await page.reload();
	await expect(page.getByText("Report unavailable")).toBeVisible();
});
for (const production of [false, true]) {
	test(`register once and return (production=${production})`, async ({
		page,
	}) => {
		await page.route("**/session/options", (r) =>
			r.fulfill({ json: { production } }),
		);
		await page.route("**/api/v1/session", (r) =>
			r.fulfill({ status: 401, json: {} }),
		);
		let created = 0,
			attempts = 0;
		await page.route("**/auth/register", (r) => {
			created++;
			expect(Object.keys(r.request().postDataJSON()).sort()).toEqual([
				"email",
				"password",
			]);
			return r.fulfill({ status: 201, json: { role: "viewer" } });
		});
		await page.route("**/session/logout", (r) =>
			r.fulfill({ json: { ok: true } }),
		);
		await page.route("**/auth/password", (r) =>
			++attempts === 1
				? r.fulfill({
						status: 401,
						json: { error: { code: "INVALID_CREDENTIALS" } },
					})
				: r.fulfill({ json: { role: "admin" } }),
		);
		await page.goto("/");
		await expect(page.getByText(/Google|one-time code/i)).toHaveCount(0);
		await page.getByRole("button", { name: "Create account" }).click();
		async function submit() {
			await page.getByLabel("Email", { exact: true }).fill("a@example.com");
			await page
				.getByLabel("Password", { exact: true })
				.fill("a long test password");
			await page.getByLabel("Password", { exact: true }).press("Enter");
		}
		await submit();
		await page.getByRole("button", { name: "Sign out" }).click();
		await submit();
		await expect(page.getByRole("alert")).toContainText(
			"Incorrect email or password",
		);
		await submit();
		await expect(page.getByText("Account", { exact: true })).toBeVisible();
		expect(created).toBe(1);
	});
}
test("YouTube discovery keeps briefs private and handles failures", async ({
	page,
}) => {
	await page.setViewportSize({ width: 375, height: 800 });
	await page.route("**/session/options", (r) =>
		r.fulfill({ json: { youtube: true, production: false } }),
	);
	let count = 0;
	await page.route("**/discovery/youtube", (r) => {
		expect(r.request().postDataJSON()).toEqual({ query: "tutorial" });
		const status = [429, 502, 200, 200][count++];
		return r.fulfill({
			status,
			json: {
				observed_at: "2026-01-01T00:00:00Z",
				items:
					count === 4
						? [
								{
									video_id: "a",
									title: "Example video",
									channel_title: "Sample creator",
									video_url: "https://www.youtube.com/watch?v=abcdefghijk",
									channel_url: "https://www.youtube.com/channel/example",
									published_at: "2024-01-01T00:00:00Z",
								},
							]
						: [],
			},
		});
	});
	await page.goto("/");
	await page.getByLabel("Campaign brief").fill("private");
	await page
		.getByRole("button", { name: "YouTube", exact: true })
		.press("Enter");
	await expect(page.getByText(/keywords to Google/)).toBeVisible();
	const field = page.getByLabel("YouTube keywords");
	await expect(field).toHaveValue("");
	await field.fill("tutorial");
	expect(count).toBe(0);
	for (const text of [
		/search limit/i,
		/unavailable/i,
		/no YouTube videos/i,
		/Sample creator/,
	]) {
		await field.press("Enter");
		await expect(page.getByText(text)).toBeVisible();
	}
	await expect(
		page.getByRole("link", { name: "Example video" }),
	).toHaveAttribute("href", "https://www.youtube.com/watch?v=abcdefghijk");
	expect(
		await page.evaluate(() => document.documentElement.scrollWidth),
	).toBeLessThanOrEqual(375);
	await page.route("**/session/logout", (r) =>
		r.fulfill({ json: { ok: true } }),
	);
	await page.getByText("Sign out").click();
	await expect(page.getByText("Sample creator")).toHaveCount(0);
});
test("YouTube switch cancels stale results", async ({ page }) => {
	await page.route("**/session/options", (r) =>
		r.fulfill({ json: { youtube: true, production: false } }),
	);
	await page.route("**/discovery/youtube", async (r) => {
		await page.getByRole("button", { name: "Local", exact: true }).click();
		await r.fulfill({ json: { items: [] } });
	});
	await page.goto("/");
	await page.getByRole("button", { name: "YouTube", exact: true }).click();
	await page.getByLabel("YouTube keywords").fill("topic");
	await page.getByLabel("YouTube keywords").press("Enter");
	await expect(page.getByLabel("Campaign brief")).toBeVisible();
	await expect(page.getByText(/no YouTube videos/i)).toHaveCount(0);
});
test("disabled YouTube service", async ({ page }) => {
	await page.goto("/");
	await page.getByRole("button", { name: "YouTube", exact: true }).click();
	await expect(page.getByText(/not configured/i)).toBeVisible();
});
