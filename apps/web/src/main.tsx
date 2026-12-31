import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { api, ApiError } from "./api";
import { Evaluation } from "./evaluation";
import { Jobs } from "./jobs";
import { Research } from "./research";
import "./style.css";

import { Account, type Session } from "./account";
import { YouTube } from "./youtube";
function App() {
	const [session, set] = useState<Session | null | undefined>();
	const [available, enable] = useState(false);
	const [youtube, select] = useState(false);
	const [prod, configure] = useState<boolean>();
	const [error, fail] = useState("");
	const [path, go] = useState(location.pathname);
	useEffect(() => {
		const clear = () => {
			set(null);
			select(false);
		};
		const pop = () => go(location.pathname);
		const check = () => api<Session>("session").then(set).catch(clear);
		api<{ production: boolean; youtube: boolean }>("session/options")
			.then((v) => {
				configure(v.production);
				enable(v.youtube);
			})
			.catch(() => fail("Cannot load sign-in options. Reload to retry."));
		check();
		const timer = setInterval(check, 30000);
		window.addEventListener("expired", clear);
		window.addEventListener("popstate", pop);
		return () => {
			clearInterval(timer);
			window.removeEventListener("expired", clear);
			window.removeEventListener("popstate", pop);
		};
	}, []);
	function navigate(url: string) {
		select(false);
		history.pushState(null, "", url);
		go(url);
		window.scrollTo(0, 0);
	}
	const operator = session?.role === "operator" || session?.role === "admin";
	return (
		<>
			<header>
				<strong>
					<b>◉</b> CreatorLens
				</strong>
				{!(youtube && path === "/" && session) && (
					<span className="badge">
						Synthetic · {session?.mode === "live" ? "Live AI" : "Fixture"}
					</span>
				)}
				{session && (
					<>
						<nav>
							{(operator
								? ["Discover", "Jobs", "Evaluation"]
								: ["Discover"]
							).map((label, i) => (
								<button
									key={label}
									type="button"
									aria-current={
										(
											i === 0
												? path === "/" || path.startsWith("/creator")
												: path === `/${label.toLowerCase()}`
										)
											? "page"
											: undefined
									}
									onClick={() => navigate(i ? `/${label.toLowerCase()}` : "/")}
								>
									{label}
								</button>
							))}
						</nav>
						<button
							className="quiet"
							type="button"
							onClick={async () => {
								set(null);
								try {
									await api("session/logout", {});
									navigate("/");
								} catch {
									fail("Logout failed. Close this browser and retry.");
								}
							}}
						>
							Sign out
						</button>
					</>
				)}
			</header>
			<main>
				{prod && session && <Account session={session} set={set} />}
				{prod === undefined ? (
					error || "Loading…"
				) : session === undefined ? (
					"Checking session…"
				) : !session && prod ? (
					<Account session={null} set={set} />
				) : !session ? (
					<section className="login">
						<small>RESEARCH WORKSPACE</small>
						<h1>Sign in</h1>
						<p>Generate a local access code in your terminal.</p>
						<code>uv run --no-sync python -m creatorlens.login viewer</code>
						<form
							onSubmit={async (e) => {
								e.preventDefault();
								const code = String(
									new FormData(e.currentTarget).get("code"),
								).trim();
								e.currentTarget.reset();
								try {
									set(
										await api<Session>("session", {}, undefined, {
											"X-Login-Code": code,
										}),
									);
									fail("");
								} catch (err) {
									if (err instanceof ApiError && err.code === "INVALID_CODE") {
										fail(
											"This code is invalid, expired or already used. Generate a new code and enter it within two minutes.",
										);
									} else if (err instanceof ApiError && err.status === 429) {
										fail(
											"Too many attempts. Wait a minute before trying again.",
										);
									} else if (err instanceof ApiError && err.status === 403) {
										fail(
											"Sign-in was blocked. Check the dashboard address and restart the development server.",
										);
									} else {
										fail(
											"Sign-in is unavailable. Check that the API and Redis are running.",
										);
									}
								}
							}}
						>
							<label>
								One-time code
								<input
									required
									type="password"
									autoComplete="off"
									name="code"
								/>
							</label>
							<button type="submit">Sign in</button>
						</form>
						<p role="alert">{error}</p>
					</section>
				) : operator && path === "/evaluation" ? (
					<Evaluation />
				) : operator && path === "/jobs" ? (
					<Jobs />
				) : (
					<>
						{path === "/" && (
							<fieldset className="sources" aria-label="Discovery source">
								<button
									type="button"
									aria-pressed={!youtube}
									onClick={() => select(false)}
								>
									Local
								</button>
								<button
									type="button"
									aria-pressed={youtube}
									onClick={() => select(true)}
								>
									YouTube
								</button>
							</fieldset>
						)}
						{youtube && path === "/" ? (
							<YouTube available={available} />
						) : (
							<Research
								live={session.mode === "live"}
								path={path}
								navigate={navigate}
							/>
						)}
					</>
				)}
			</main>
		</>
	);
}
const root = document.getElementById("root");
if (root) createRoot(root).render(<App />);
