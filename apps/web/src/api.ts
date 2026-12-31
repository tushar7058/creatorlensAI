export class ApiError extends Error {
	constructor(
		public status: number,
		public code: string,
		public requestId: string,
	) {
		super(code);
	}
}
export async function api<T>(
	path: string,
	body?: unknown,
	signal?: AbortSignal,
	headers: Record<string, string> = {},
): Promise<T> {
	const response = await fetch(`/api/v1/${path}`, {
		method: body === undefined ? "GET" : "POST",
		signal,
		cache: "no-store",
		headers: {
			"Content-Type": "application/json",
			"X-Dashboard": "1",
			...headers,
		},
		body: JSON.stringify(body),
	});
	const data = await response.json().catch(() => null);
	if (!response.ok || !data) {
		if (response.status === 401 && path !== "session")
			window.dispatchEvent(new Event("expired"));
		throw new ApiError(
			response.status,
			data?.error?.code ?? "UNAVAILABLE",
			data?.error?.request_id ?? "",
		);
	}
	return data;
}
