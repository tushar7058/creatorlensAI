import { defineConfig } from "@playwright/test";
const built = process.env.TEST_BUILT === "1";
const baseURL = built ? "http://127.0.0.1:8014" : "http://127.0.0.1:5173";
export default defineConfig({
	testDir: "./tests",
	use: { channel: "chrome", baseURL },
	webServer: {
		command: built
			? "cd ../.. && .venv/bin/python -m uvicorn creatorlens.api.main:app --port 8014 --no-access-log"
			: "npm run dev",
		url: baseURL,
	},
});
