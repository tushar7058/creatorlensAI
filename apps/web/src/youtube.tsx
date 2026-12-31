import { useEffect, useRef, useState } from "react";
import { api, ApiError } from "./api";

type Results = {
	observed_at: string;
	items: {
		video_id: string;
		thumbnail_url?: string | null;
		channel_avatar_url?: string | null;
		view_count?: string | null;
		like_count?: string | null;
		subscriber_count?: string | null;
		duration_seconds?: number | null;
		embeddable?: boolean | null;
		video_url: string;
		title: string;
		channel_url: string;
		channel_title: string;
		published_at: string;
	}[];
};
type Video = Results["items"][number];
function Picture({
	url,
	avatar = false,
}: {
	url?: string | null;
	avatar?: boolean;
}) {
	const [broken, fail] = useState(false);
	return (
		<span className={avatar ? "yt-avatar" : "yt-thumb"}>
			{url && !broken ? (
				<img
					alt=""
					referrerPolicy="no-referrer"
					loading="lazy"
					src={url}
					onError={() => fail(true)}
				/>
			) : (
				<span aria-hidden="true">{avatar ? "◉" : "YouTube"}</span>
			)}
		</span>
	);
}
function duration(seconds: number) {
	const minutes = Math.floor(seconds / 60);
	const pad = (n: number) => String(n).padStart(2, "0");
	return (
		(minutes >= 60
			? `${Math.floor(minutes / 60)}:${pad(minutes % 60)}`
			: minutes) +
		":" +
		pad(seconds % 60)
	);
}
function metric(value: string | null | undefined, label: string) {
	if (!value || !/^\d{1,20}$/.test(value)) return null;
	return `${BigInt(value).toLocaleString()} ${label}${value === "1" ? "" : "s"}`;
}
function Preview({ video }: { video: Video }) {
	const modal = useRef<HTMLDialogElement>(null);
	const trigger = useRef<HTMLButtonElement>(null);
	const [active, setActive] = useState(false);
	useEffect(() => {
		const screen = window.matchMedia(
			"(min-width: 280px) and (min-height: 360px)",
		);
		const resize = () => {
			if (!screen.matches) modal.current?.close();
		};
		screen.addEventListener("change", resize);
		return () => screen.removeEventListener("change", resize);
	}, []);
	return (
		<>
			<button
				ref={trigger}
				className="yt-preview"
				type="button"
				aria-haspopup="dialog"
				onClick={() => {
					modal.current?.showModal();
					setActive(true);
				}}
			>
				Preview
			</button>
			<dialog
				ref={modal}
				aria-label={video.title}
				onClose={() => {
					setActive(false);
					trigger.current?.focus();
				}}
			>
				<div className="yt-toolbar">
					<a href={video.video_url} rel="noreferrer">
						Watch on YouTube
					</a>
					<button type="button" onClick={() => modal.current?.close()}>
						Close
					</button>
				</div>
				{active && (
					<iframe
						title={video.title}
						src={`https://www.youtube-nocookie.com/embed/${video.video_id}`}
						referrerPolicy="strict-origin-when-cross-origin"
						allowFullScreen
					/>
				)}
			</dialog>
		</>
	);
}
function Card({ video }: { video: Video }) {
	const subs = metric(video.subscriber_count, "subscriber");
	const stats = [
		metric(video.view_count, "view"),
		metric(video.like_count, "like"),
	].filter(Boolean);
	return (
		<article>
			<a className="yt-video" href={video.video_url} rel="noreferrer">
				<Picture url={video.thumbnail_url} />
				<h2>{video.title}</h2>
			</a>
			<div className="yt-info">
				<a className="yt-channel" href={video.channel_url} rel="noreferrer">
					<Picture avatar url={video.channel_avatar_url} />
					<span>
						{video.channel_title}
						{subs && <span className="yt-sub">Approx. {subs}</span>}
					</span>
				</a>
				<div className="yt-meta">
					{video.duration_seconds
						? `${duration(video.duration_seconds)} · `
						: null}
					Published{" "}
					<time dateTime={video.published_at}>
						{new Date(video.published_at).toLocaleDateString()}
					</time>
				</div>
				{stats.length > 0 && <div className="yt-meta">{stats.join(" · ")}</div>}
				{video.embeddable === true &&
					/^[a-zA-Z0-9_-]{11}$/.test(video.video_id) && (
						<Preview video={video} />
					)}
			</div>
		</article>
	);
}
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
							Services. Result images load from Google. Preview connects to the
							YouTube player only when selected. CreatorLens does not save this
							search or send results to AI.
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
			{message === "Searching YouTube…" && (
				<div aria-hidden="true" className="yt-grid">
					{[1, 2, 3].map((n) => (
						<div key={n} className="yt-skeleton" />
					))}
				</div>
			)}
			{results?.items.length ? (
				<>
					<p>
						From YouTube · Retrieved{" "}
						{new Date(results.observed_at).toLocaleString()}
					</p>
					<div className="yt-grid">
						{results.items.map((video) => (
							<Card key={video.video_id} video={video} />
						))}
					</div>
				</>
			) : null}
		</div>
	);
}
