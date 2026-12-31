import { useEffect, useRef, useState } from "react";
import { ApiError, api } from "./api";

type Job = {
	providers?: string[];
	fallback_count?: number;
	job_id: string;
	status: string;
	error_code?: string;
	counters: Record<string, number>;
	enrichment: Record<string, number | string> | null;
};
function Counts({ data }: { data: Record<string, number | string> }) {
	return (
		<dl>
			{Object.entries(data).map(([k, v]) => (
				<div key={k}>
					<dt>{k.replaceAll("_", " ")}</dt>
					<dd>{v}</dd>
				</div>
			))}
		</dl>
	);
}
export function Jobs() {
	const [id, select] = useState("");
	const [job, set] = useState<Job>();
	const [paused, pause] = useState(false);
	const [error, fail] = useState("");
	const [busy, wait] = useState(false);
	const key = useRef("");
	const sending = useRef<AbortController | null>(null);
	useEffect(() => () => sending.current?.abort(), []);
	const active =
		job?.status !== "failed" &&
		job?.status !== "cancelled" &&
		(!["succeeded", "partial_success"].includes(job?.status ?? "") ||
			Boolean(job?.enrichment?.pending));
	useEffect(() => {
		if (!id || paused || !active) return;
		const controller = new AbortController();
		const start = Date.now();
		let delay = 1000;
		let timer: number;
		async function read() {
			try {
				const j = await api<Job>(
					`ingestions/${encodeURIComponent(id)}`,
					undefined,
					controller.signal,
				);
				if (controller.signal.aborted) return;
				set(j);
				fail("");
				if (Date.now() - start >= 300000) {
					pause(true);
					return;
				}
				timer = window.setTimeout(read, delay);
				delay = Math.min(15000, delay * 2);
			} catch (e) {
				if (!controller.signal.aborted) {
					pause(true);
					fail(e instanceof ApiError ? e.code : "Lookup failed");
				}
			}
		}
		read();
		return () => {
			controller.abort();
			clearTimeout(timer);
		};
	}, [id, paused, active]);
	async function start() {
		if (busy) return;
		wait(true);
		fail("");
		set(undefined);
		select("");
		pause(false);
		key.current ||= crypto.randomUUID();
		sending.current = new AbortController();
		try {
			const j = await api<Job>(
				"ingestions",
				{ source: "fixture", dataset: "demo", mode: "incremental" },
				sending.current.signal,
				{ "Idempotency-Key": key.current },
			);
			key.current = "";
			set(j);
			select(j.job_id);
		} catch {
			fail("Submission unconfirmed. Retry to check the same request.");
		} finally {
			wait(false);
		}
	}
	return (
		<>
			<small>OPERATIONS</small>
			<h1>Ingestion jobs</h1>
			<section>
				<button type="button" disabled={busy} onClick={start}>
					{busy
						? "Submitting…"
						: key.current
							? "Retry submission"
							: "Start demo ingestion"}
				</button>
				<form
					onSubmit={(e) => {
						e.preventDefault();
						set(undefined);
						select(String(new FormData(e.currentTarget).get("job")).trim());
						pause(false);
						fail("");
					}}
				>
					<label>
						Look up job ID
						<input name="job" required maxLength={36} />
					</label>
					<button type="submit" disabled={busy}>
						Look up
					</button>
				</form>
			</section>
			<p role="status">{error}</p>
			{id && active && (
				<button type="button" onClick={() => pause(!paused)}>
					{paused ? "Resume" : "Pause"}
				</button>
			)}
			{job && (
				<article>
					<small>INGESTION</small>
					<h2 aria-live="polite">{job.status}</h2>
					<code>{job.job_id}</code>
					<p>{job.error_code}</p>
					<Counts data={job.counters} />
					<h2>Enrichment</h2>
					<p>
						{job.providers?.join(", ")} · Fallbacks{" "}
						{job.fallback_count ?? "unknown"}
					</p>
					{job.enrichment ? (
						<Counts data={job.enrichment} />
					) : (
						<p>Enrichment unavailable</p>
					)}
				</article>
			)}
		</>
	);
}
