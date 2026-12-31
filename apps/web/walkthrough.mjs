import { chromium, expect } from "@playwright/test";
const baseURL = "http://127.0.0.1:8014";
const folder = "docs/demo/";
const email = process.env.DEMO_OPERATOR_EMAIL;
const password = process.env.DEMO_OPERATOR_PASSWORD;
if (!email || !password)
	throw new Error(
		"Set DEMO_OPERATOR_EMAIL and DEMO_OPERATOR_PASSWORD for a local demo operator",
	);
delete process.env.DEMO_OPERATOR_PASSWORD;
const browser = await chromium.launch({ channel: "chrome" });
try {
	const auth = await browser.newContext({ baseURL });
	const login = await auth.newPage();
	await login.goto("/");
	await login.getByLabel("Email", { exact: true }).fill(email);
	await login.getByLabel("Password", { exact: true }).fill(password);
	await login.keyboard.press("Enter");
	await login.getByText("Find creators").waitFor({ timeout: 5000 });
	const storageState = await auth.storageState();
	const narrow = await browser.newContext({
		baseURL,
		storageState,
		viewport: { width: 360, height: 800 },
	});
	const phone = await narrow.newPage();
	phone.setDefaultTimeout(5000);
	const width = async () =>
		expect(
			await phone.evaluate(() => document.documentElement.scrollWidth),
		).toBeLessThanOrEqual(360);
	await phone.goto("/");
	const input = phone.getByLabel("Campaign brief");
	await expect(input).toBeFocused();
	await phone.keyboard.type("Python");
	await phone.keyboard.press("Enter");
	const link = phone.getByText("Loop Finch");
	await link.waitFor();
	await width();
	await phone.screenshot({ path: folder + "mobile.png", fullPage: true });
	for (let i = 0; i < 5; i++) await phone.keyboard.press("Tab");
	await expect(link).toBeFocused();
	await phone.keyboard.press("Enter");
	await phone.getByText("PERMITTED EVIDENCE").waitFor();
	await width();
	await phone.keyboard.press("Enter");
	await expect(input).toBeFocused();
	for (const path of ["/jobs", "/evaluation"]) {
		await phone.goto(path);
		await phone.locator("section").first().waitFor();
		await width();
	}
	await narrow.close();
	if (process.argv.includes("--record")) {
		const viewport = { width: 1280, height: 900 };
		const context = await browser.newContext({
			baseURL,
			storageState,
			viewport,
			recordVideo: { dir: ".local/video", size: viewport },
		});
		const page = await context.newPage();
		page.setDefaultTimeout(6000);
		const start = Date.now();
		const at = async (seconds) =>
			page.waitForTimeout(Math.max(0, seconds * 1000 - (Date.now() - start)));
		await page.goto("/");
		await page.getByText("Find creators").waitFor();
		await at(4);
		await page
			.getByLabel("Campaign brief")
			.pressSequentially("Python for beginners", { delay: 120 });
		await at(9);
		await page.getByRole("button", { name: "Search" }).click();
		await page.getByText("Loop Finch").waitFor();
		await page.screenshot({ path: folder + "discovery.png", fullPage: true });
		await at(15);
		await page.mouse.wheel(0, 400);
		await at(21);
		await page.getByText("Loop Finch").click();
		await page.getByText("PERMITTED EVIDENCE").waitFor();
		await page.screenshot({ path: folder + "evidence.png", fullPage: true });
		await at(29);
		await page.mouse.wheel(0, 450);
		await at(36);
		await page.getByText(/Back to discovery/).click();
		await page.getByLabel("Language").selectOption("hi");
		await page.getByLabel("Campaign brief").fill("यात्रा");
		await at(41);
		await page.getByRole("button", { name: "Search" }).click();
		await page.getByText("Map Iris").waitFor();
		await at(46);
		await page.mouse.wheel(0, 400);
		await at(52);
		await page.getByText("Jobs", { exact: true }).click();
		await at(57);
		await page.getByText("Start demo ingestion").click();
		await page.getByText("succeeded", { exact: true }).first().waitFor();
		await at(64);
		await page.mouse.wheel(0, 430);
		await page.screenshot({ path: folder + "jobs.png", fullPage: true });
		await at(76);
		await page.getByText("Evaluation", { exact: true }).first().click();
		await page.getByText("Ranking comparison").waitFor();
		await page.screenshot({ path: folder + "evaluation.png", fullPage: true });
		await at(90);
		await page.mouse.wheel(0, 580);
		await at(103);
		await page.getByText("Discover", { exact: true }).click();
		await page.getByLabel("Campaign brief").fill("Marine biology");
		await page.keyboard.press("Enter");
		await page.getByText(/No matches/).waitFor();
		await at(119.9);
		const video = page.video();
		await context.close();
		await video.saveAs(folder + "walkthrough.webm");
	}
	await login.getByText("Sign out").click();
	await login.getByLabel("Password").waitFor();
	console.log("Browser smoke passed");
} finally {
	await browser.close();
}
