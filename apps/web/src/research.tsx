import { useEffect, useRef, useState } from "react";
import { ApiError, api } from "./api";

type Evidence = {
	provider?: string;
	model?: string;
	fallback?: boolean;
	evidence_id: string;
	excerpt: string;
	source_uri: string;
	observed_at: string;
};
type Creator = {
	creator_id: string;
	display_name: string;
	rank: number;
	evidence: Evidence[];
};
type Detail = Creator & {
	topics: string[];
	languages: string[];
	formats: string[];
	unknowns: string[];
};
type Results = { results: Creator[]; notices: string[] };
function Quote({ item }: { item: Evidence }) {
	return (
		<blockquote>
			<q>{item.excerpt}</q>
			<footer>
				{item.provider} {item.model} {item.fallback ? "(fallback)" : ""}
				<br />
				{item.source_uri} · Observed {item.observed_at.slice(0, 10)} UTC
			</footer>
		</blockquote>
	);
}
export function Research({
	live,
	path,
	navigate,
}: {
	live: boolean;
	path: string;
	navigate: (path: string) => void;
}) {
	const detail = path.startsWith("/creator/");
	const [query, setQuery] = useState("");
	const [topic, setTopic] = useState("");
	const [language, setLanguage] = useState("");
	const [kind, setKind] = useState("");
	const [brief, submit] = useState<object>();
	const [hits, show] = useState<Results>();
	const [creator, open] = useState<Detail>();
	const [message, status] = useState("");
	const retry = useRef<(() => void) | null>(null);
	const input = useRef<HTMLInputElement>(null);
	const back = useRef<HTMLButtonElement>(null);
	useEffect(() => {
		let active: AbortController | undefined;
		async function run() {
			active?.abort();
			const ctrl = new AbortController();
			active = ctrl;
			show(undefined);
			open(undefined);
			if (!detail && !brief) {
				status("");
				return;
			}
			status(detail ? "Loading evidence…" : "Searching…");
			try {
				if (detail) {
					const data = await api<Detail>(
						`creators/${encodeURIComponent(path.slice(9))}`,
						undefined,
						ctrl.signal,
					);
					if (!ctrl.signal.aborted) open(data);
				} else {
					const data = await api<Results>(
						"discovery/search",
						brief,
						ctrl.signal,
					);
					if (!ctrl.signal.aborted) show(data);
				}
				if (!ctrl.signal.aborted) status("");
			} catch (e) {
				if (!ctrl.signal.aborted)
					status(
						e instanceof ApiError && e.status === 404
							? "Evidence is no longer available."
							: e instanceof ApiError && e.status === 429
								? "Request limit reached. Retry in a minute."
								: "Unable to load data.",
					);
			}
		}
		retry.current = run;
		run();
		const timer = setInterval(() => {
			if (!document.hidden) run();
		}, 60000);
		window.addEventListener("focus", run);
		return () => {
			active?.abort();
			clearInterval(timer);
			window.removeEventListener("focus", run);
		};
	}, [path, detail, brief]);
	useEffect(() => {
		if (detail) back.current?.focus();
		else input.current?.focus();
	}, [detail]);
	return (
		<>
			{detail ? (
				<button
					type="button"
					ref={back}
					className="quiet"
					onClick={() => navigate("/")}
				>
					← Back to discovery
				</button>
			) : (
				<>
					<small>DISCOVERY</small>
					<h1>Find creators</h1>
					<p>
						Search synthetic articles and inspect the passages behind each
						match.
					</p>
					<form
						className="search"
						onSubmit={(e) => {
							e.preventDefault();
							submit({
								allow_google_embedding: new FormData(e.currentTarget).has(
									"consent",
								),
								query,
								filters: {
									languages_any: language ? [language] : undefined,
									topics_any: topic.trim() ? [topic.trim()] : undefined,
									content_types: kind ? [kind] : undefined,
								},
								top_k: 10,
							});
						}}
					>
						<label className="wide">
							Campaign brief
							<input
								ref={input}
								required
								maxLength={500}
								value={query}
								onChange={(e) => setQuery(e.target.value)}
								placeholder="Try Python or travel photography"
							/>
						</label>
						<label>
							Exact topic
							<input
								maxLength={100}
								placeholder="Any topic"
								value={topic}
								onChange={(e) => setTopic(e.target.value)}
							/>
						</label>
						<label>
							Language
							<select
								value={language}
								onChange={(e) => setLanguage(e.target.value)}
							>
								<option value="">Any language</option>
								<option value="en">English</option>
								<option value="hi">Hindi</option>
							</select>
						</label>
						<label>
							Content type
							<select value={kind} onChange={(e) => setKind(e.target.value)}>
								<option value="">All types</option>
								<option value="article">Article</option>
							</select>
						</label>
						{live && (
							<label>
								<input type="checkbox" name="consent" />
								Send this brief to Google for embedding
							</label>
						)}
						<button type="submit">Search</button>
					</form>
				</>
			)}
			<p role="status">{message}</p>
			{message.endsWith(".") && (
				<button type="button" onClick={() => retry.current?.()}>
					Retry
				</button>
			)}
			{!detail && hits && (
				<>
					<h2 aria-live="polite">
						{hits.results.length
							? hits.results.length === 1
								? "1 match"
								: `${hits.results.length} matches`
							: "No matches. Try a broader brief."}
					</h2>
					{hits.notices.map((n) => (
						<p key={n}>{n}</p>
					))}
					{hits.results.map((c) => (
						<article key={c.creator_id}>
							<small>RANK {c.rank}</small>
							<h2>
								<button
									type="button"
									className="link"
									onClick={() => navigate(`/creator/${c.creator_id}`)}
								>
									{c.display_name}
								</button>{" "}
								↗
							</h2>
							<Quote item={c.evidence[0]} />
						</article>
					))}
				</>
			)}
			{detail && creator && (
				<article>
					<small>PERMITTED EVIDENCE</small>
					<h1>{creator.display_name}</h1>
					{(["topics", "languages", "formats", "unknowns"] as const).map(
						(k) => (
							<p key={k}>
								<strong>{k.toUpperCase()}</strong> ·{" "}
								{creator[k].join(", ") || "Unknown"}
							</p>
						),
					)}
					{creator.evidence.map((item) => (
						<Quote key={item.evidence_id} item={item} />
					))}
				</article>
			)}
		</>
	);
}
