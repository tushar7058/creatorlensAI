import { useEffect, useRef, useState } from "react";
import { api, ApiError } from "./api";

type Results = {
	observed_at: string;
	items: {
		video_id: string;
		video_url: string;
		title: string;
		channel_url: string;
		channel_title: string;
		published_at: string;
	}[];
};
export function YouTube({ available }: { available: boolean }) {
	const current = useRef<AbortController | null>(null);
	const [results, set] = useState<Results>();
	const [message, show] = useState("");
	useEffect(() => () => current.current?.abort(), []);
	async function search(query: string) {
		current.current?.abort();
		const controller = new AbortController();
		current.current = controller;
		set(undefined);
		if (!query) {
			show("Enter keywords.");
			return;
		}
		show("Searching YouTube…");
		try {
			const result = await api<Results>(
				"discovery/youtube",
				{ query },
				controller.signal,
			);
			if (controller.signal.aborted) return;
			set(result);
			show(
				result.items.length
					? ""
					: "No YouTube videos found. Try different keywords.",
			);
		} catch (error) {
			if (controller.signal.aborted) return;
			show(
				error instanceof ApiError && error.status === 429
					? "Search limit reached. Try again later."
					: "YouTube search is unavailable. Try again later.",
			);
		}
	}
	return (
		<div className="youtube">
			<section>
				<a href="https://www.youtube.com/" rel="noreferrer">
					<img src="/assets/youtube.svg" width="38" height="27" alt="YouTube" />
				</a>
				<h1>Find creators on YouTube</h1>
				{available ? (
					<>
						<p id="disclosure">
							Searching sends your keywords to Google through YouTube API
							Services. CreatorLens does not save this search or send results to
							AI.
						</p>
						<form
							onSubmit={(e) => {
								e.preventDefault();
								void search(
									String(new FormData(e.currentTarget).get("query")).trim(),
								);
							}}
						>
							<label>
								YouTube keywords
								<input
									required
									name="query"
									maxLength={200}
									autoComplete="off"
									aria-describedby="disclosure"
									placeholder="Python tutorials in Hindi"
								/>
							</label>
							<button type="submit">Search videos</button>
						</form>
						<p>
							By searching you agree to the{" "}
							<a href="https://www.youtube.com/t/terms" rel="noreferrer">
								YouTube Terms of Service
							</a>
							. See{" "}
							<a href="https://policies.google.com/privacy" rel="noreferrer">
								Google’s Privacy Policy
							</a>
							.
						</p>
					</>
				) : (
					<p>YouTube search is not configured. Local discovery is available.</p>
				)}
				<div role="status">{message}</div>
			</section>
			{results?.items.length ? (
				<>
					<p>
						From YouTube · Retrieved{" "}
						{new Date(results.observed_at).toLocaleString()}
					</p>
					{results.items.map((video) => (
						<article key={video.video_id}>
							<h2>
								<a href={video.video_url} rel="noreferrer">
									{video.title}
								</a>
							</h2>
							<a href={video.channel_url} rel="noreferrer">
								{video.channel_title}
							</a>{" "}
							· Published{" "}
							<time dateTime={video.published_at}>
								{new Date(video.published_at).toLocaleDateString()}
							</time>
						</article>
					))}
				</>
			) : null}
		</div>
	);
}
