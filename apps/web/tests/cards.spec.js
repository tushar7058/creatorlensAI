import { test, expect } from "@playwright/test";
const video = {
	video_id: "abcdefghijk",
	title: "Intro to loops",
	video_url: "https://www.youtube.com/watch?v=abcdefghijk",
	channel_title: "Loop Finch",
	channel_url: "https://www.youtube.com/channel/UCaaaaaaaaaaaaaaaaaaaaaa",
	published_at: "2025-01-01T00:00:00Z",
	thumbnail_url: "https://i.ytimg.com/image.jpg",
	channel_avatar_url: "https://yt3.ggpht.com/avatar.jpg",
	view_count: "0",
	duration_seconds: 65,
	embeddable: true,
};
async function start(page) {
	await page.route("**/session/options", (r) =>
		r.fulfill({ json: { youtube: true, production: false } }),
	);
	await page.route("**/api/v1/session", (r) =>
		r.fulfill({ json: { role: "viewer" } }),
	);
	await page.route("**/discovery/youtube", async (r) => {
		await expect(page.locator(".yt-skeleton").first()).toBeVisible();
		await r.fulfill({
			json: {
				observed_at: video.published_at,
				items: Array.from({ length: 10 }, (_, i) =>
					i
						? {
								...video,
								video_id: String(i).repeat(11),
								title: "Other " + i,
								embeddable: i === 1,
								view_count: null,
								thumbnail_url: null,
							}
						: video,
				),
			},
		});
	});
	await page.goto("/");
	await page
		.getByRole("button", { name: "YouTube", exact: true })
		.press("Enter");
	const input = page.getByLabel("YouTube keywords");
	await input.fill("loops");
	await input.press("Enter");
	await expect(page.getByRole("article")).toHaveCount(10);
}
for (const [width, columns] of [
	[375, 1],
	[800, 2],
	[1280, 3],
]) {
	test("cards at " + width, async ({ page }) => {
		await page.setViewportSize({ width, height: 900 });
		await page.emulateMedia({ reducedMotion: "reduce" });
		await page.route("https://i.ytimg.com/**", (r) => r.abort());
		await page.route("https://yt3.ggpht.com/**", (r) => r.abort());
		await start(page);
		const cards = page.getByRole("article");
		expect(
			await cards.evaluateAll(
				(nodes) => new Set(nodes.map((n) => n.offsetLeft)).size,
			),
		).toBe(columns);
		await expect(cards.first()).toHaveCSS("transition-duration", "0s");
		await expect(cards.first().locator("img")).toHaveCount(0);
		await expect(cards.first()).toContainText("0 views");
		await expect(cards.first()).toContainText("1:05");
		await expect(cards.nth(1)).not.toContainText("views");
		await expect(
			cards.first().getByRole("link", { name: video.title }),
		).toHaveAttribute("href", video.video_url);
		await expect(
			cards.first().getByRole("link", { name: video.channel_title }),
		).toHaveAttribute("href", video.channel_url);
		expect(
			await page.evaluate(() => document.documentElement.scrollWidth),
		).toBeLessThanOrEqual(width);
	});
}

test("preview waits for activation and restores focus", async ({ page }) => {
	await page.route("https://i.ytimg.com/**", (r) => r.abort());
	await page.route("https://yt3.ggpht.com/**", (r) => r.abort());
	let requests = 0;
	await page.route("https://www.youtube-nocookie.com/**", (r) => {
		requests++;
		return r.abort();
	});
	await start(page);
	const preview = page.getByRole("button", { name: "Preview" }).first();
	await expect(page.getByRole("button", { name: "Preview" })).toHaveCount(2);
	expect(requests).toBe(0);
	await preview.press("Enter");
	await expect.poll(() => requests).toBe(1);
	await expect(page.getByRole("dialog").getByRole("link")).toHaveAttribute(
		"href",
		video.video_url,
	);
	await page.keyboard.press("Escape");
	await expect(page.locator("iframe")).toHaveCount(0);
	await expect(preview).toBeFocused();
	await preview.click();
	await page.getByRole("dialog").getByRole("button", { name: "Close" }).click();
	await expect(page.locator("iframe")).toHaveCount(0);
	await page.setViewportSize({ width: 230, height: 500 });
	await expect(preview).toBeHidden();
});

test("built dashboard media policy", async ({ page, baseURL }) => {
	test.skip(process.env.TEST_BUILT !== "1", "requires FastAPI");
	const images = [],
		frames = [],
		blocked = [];
	await page.route("https://untrusted.invalid/**", (r) => {
		blocked.push(r.request().url());
		return r.abort();
	});
	await page.route(/^https:\/\/(i.ytimg.com|yt3.ggpht.com)\//, (r) => {
		images.push(r.request());
		return r.fulfill({
			contentType: "image/svg+xml",
			body: '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"/>',
		});
	});
	await page.route("https://www.youtube-nocookie.com/**", (r) => {
		frames.push(r.request());
		return r.fulfill({ contentType: "text/html", body: "player" });
	});
	await start(page);
	await expect.poll(() => new Set(images.map((i) => i.url())).size).toBe(2);
	expect(images.every((i) => !i.headers().referer)).toBeTruthy();
	expect(frames).toHaveLength(0);
	await page.evaluate(
		() =>
			new Promise((resolve) => {
				const img = new Image();
				img.onerror = () => resolve(true);
				img.src = "https://untrusted.invalid/test";
			}),
	);
	expect(blocked).toHaveLength(0);
	await page.getByRole("button", { name: "Preview" }).first().click();
	await expect.poll(() => frames.length).toBe(1);
	expect(frames[0].headers().referer).toBe(baseURL + "/");
	expect(frames[0].url()).toBe(
		"https://www.youtube-nocookie.com/embed/abcdefghijk",
	);
});
