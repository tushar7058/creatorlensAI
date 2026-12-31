import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { api } from "./api";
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

	const [error, fail] = useState("");
	const [path, go] = useState(location.pathname);
	useEffect(() => {
		const clear = () => {
			set(null);
			select(false);
		};
		const pop = () => go(location.pathname);
		const check = () => api<Session>("session").then(set).catch(clear);
		api<{ youtube: boolean }>("session/options")
			.then((v) => {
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
								try {
									await api("session/logout", {});
									set(null);
									fail("");
									navigate("/");
								} catch {
									fail("Sign out failed. Please retry.");
								}
							}}
						>
							Sign out
						</button>
					</>
				)}
			</header>
			<main>
				{error && <p role="alert">{error}</p>}
				{session !== undefined && (
					<Account
						session={session}
						set={(value) => {
							fail("");
							set(value);
						}}
					/>
				)}
				{session === undefined ? (
					"Checking session…"
				) : !session ? null : operator && path === "/evaluation" ? (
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
