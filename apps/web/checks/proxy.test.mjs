import assert from "node:assert/strict";
import { createServer } from "node:http";
import { once } from "node:events";
import test from "node:test";
import { createServer as createVite } from "vite";
import config from "../vite.config.js";

test("local login proxy preserves browser Host and Origin", async (t) => {
	const backend = createServer((req, res) =>
		res.end(
			JSON.stringify({ host: req.headers.host, origin: req.headers.origin }),
		),
	);
	backend.listen(0, "127.0.0.1");
	await once(backend, "listening");
	t.after(() => backend.close());
	const proxy = config.server.proxy["/api"];
	const target = `http://127.0.0.1:${backend.address().port}`;
	const vite = await createVite({
		configFile: false,
		server: {
			host: "127.0.0.1",
			port: 0,
			hmr: false,
			proxy: {
				"/api": typeof proxy === "string" ? target : { ...proxy, target },
			},
		},
	});
	t.after(() => vite.close());
	await vite.listen();
	const host = `127.0.0.1:${vite.httpServer.address().port}`;
	for (const origin of [`http://${host}`, "https://other.invalid"]) {
		const response = await fetch(`http://${host}/api/v1/session`, {
			method: "POST",
			headers: { origin, "X-Dashboard": "1" },
		});
		assert.deepEqual(await response.json(), { host, origin });
	}
});
