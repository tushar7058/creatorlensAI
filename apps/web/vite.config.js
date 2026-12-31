export default {
	server: {
		host: "127.0.0.1",
		strictPort: true,
		proxy: {
			// FastAPI checks the browser's Origin against the original Host on POST.
			"/api": { target: "http://127.0.0.1:8000", changeOrigin: false },
		},
	},
};
