import { useEffect, useState } from "react";
import { ApiError, api } from "./api";

const modes = ["lexical", "vector", "hybrid"] as const;
type Report = Record<(typeof modes)[number], Record<string, number>> & {
	completed_at: string;
	pipeline: string;
	articles: number;
	briefs: number;
	commit: string;
	dirty: boolean;
	corpus_hash: string;
	timings: {
		concurrency: number;
		http_p95_ms: number;
		retrieval_p95_ms: number;
		samples: number;
	}[];
	leakage: number;
};
export function Evaluation() {
	const [data, set] = useState<Report>();
	const [message, status] = useState("Loading report…");
	useEffect(() => {
		const controller = new AbortController();
		api<Report>("admin/evaluations/latest", undefined, controller.signal)
			.then(set)
			.catch((e) =>
				status(
					e instanceof ApiError && e.code === "NOT_EVALUATED"
						? "Not evaluated"
						: "Report unavailable",
				),
			);
		return () => controller.abort();
	}, []);
	return (
		<>
			<small>FIXTURE RETRIEVAL LAB</small>
			<h1>Evaluation</h1>
			{!data ? (
				<p role="status">{message}</p>
			) : (
				<>
					<p>
						{new Date(data.completed_at).toLocaleString()} · {data.articles}{" "}
						articles · {data.briefs} briefs
					</p>
					<section>
						<h2>Ranking comparison</h2>
						<table>
							<thead>
								<tr>
									<th>Metric</th>
									{modes.map((m) => (
										<th key={m}>{m}</th>
									))}
								</tr>
							</thead>
							<tbody>
								{Object.entries({
									precision5: "Precision@5",
									recall5: "Recall@5",
									mrr: "MRR",
									ndcg10: "nDCG@10",
									verified_citations: "Verified citations",
									no_match: "No-match briefs",
									false_positives: "False positives",
								}).map(([k, label]) => (
									<tr key={k}>
										<th scope="row">{label}</th>
										{modes.map((m) => (
											<td key={m}>{Number(data[m][k].toFixed(3))}</td>
										))}
									</tr>
								))}
							</tbody>
						</table>
						<p>
							Policy leaks observed: {data.leakage}. Only eligible relevant
							creators count toward recall. Precision uses five slots.
						</p>
					</section>
					<section>
						<h2>Local latency</h2>
						{data.timings.map((t) => (
							<p key={t.concurrency}>
								{t.concurrency} concurrent · {t.samples} requests · p95 HTTP{" "}
								{t.http_p95_ms.toFixed(1)} ms · retrieval{" "}
								{t.retrieval_p95_ms.toFixed(1)} ms
							</p>
						))}
					</section>
					<h2>Run context</h2>
					<p>
						Small synthetic corpus with token-hash vectors and shared lexical
						evidence checks. These scores do not measure live model quality.
						Live costs and extraction telemetry are unavailable.
					</p>
					<code>
						{data.pipeline}
						<br />
						Corpus {data.corpus_hash}
						<br />
						Revision {data.commit}
						{data.dirty ? " + local edits" : ""}
					</code>
				</>
			)}
		</>
	);
}
