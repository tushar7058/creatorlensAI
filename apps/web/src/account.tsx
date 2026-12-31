import { useState } from "react";
import { api } from "./api";
export type Session = { mode?: string; role: "viewer" | "operator" | "admin" };
const fragment = location.hash.slice(1);
let token = new URLSearchParams(fragment).get("token");
let linking = fragment === "confirm-link";
if (token || linking) history.replaceState(null, "", location.pathname);
export function Account({
	session,
	set,
}: {
	session: Session | null;
	set: (s: Session | null) => void;
}) {
	const [message, show] = useState("");
	async function run(action: () => Promise<void>) {
		try {
			show("");
			await action();
		} catch {
			show("Request failed. Check your details or request a new link.");
		}
	}
	function google() {
		run(async () => {
			location.assign(
				(
					await api<{ url: string }>(
						session ? "auth/google/start?link=true" : "auth/google/start",
						{},
					)
				).url,
			);
		});
	}
	if (session && !token)
		return (
			<details open={linking}>
				<summary>Account</summary>
				{linking ? (
					<button
						type="button"
						onClick={() =>
							run(async () => {
								await api("auth/google/confirm", {});
								linking = false;
								show("Google linked.");
							})
						}
					>
						Confirm Google link
					</button>
				) : (
					<button type="button" onClick={google}>
						Link Google
					</button>
				)}
				{session.role === "admin" && (
					<form
						onSubmit={(e) => {
							e.preventDefault();
							const data = new FormData(e.currentTarget);
							run(async () => {
								await api("auth/role", {
									email: data.get("email"),
									role: data.get("role"),
									disabled: data.has("disabled"),
								});
								show("Account updated. Existing sessions revoked.");
							});
						}}
					>
						<label>
							Account email
							<input type="email" name="email" required />
						</label>
						<label>
							Role
							<select name="role">
								{["viewer", "operator", "admin"].map((r) => (
									<option key={r}>{r}</option>
								))}
							</select>
						</label>
						<label>
							<input type="checkbox" name="disabled" />
							Disabled
						</label>
						<button type="submit">Update access</button>
					</form>
				)}
				<p role="status">{message}</p>
			</details>
		);
	return (
		<section className="login">
			<h1>{token ? "Choose a password" : "Sign in"}</h1>
			<form
				onSubmit={(e) => {
					e.preventDefault();
					const form = e.currentTarget;
					const data = new FormData(form);
					const email = data.get("email"),
						password = data.get("password");
					const action = (
						(e.nativeEvent as SubmitEvent).submitter as HTMLButtonElement
					)?.value;
					run(async () => {
						if (token) {
							await api("auth/complete", { token, password });
							token = null;
							form.reset();
							set(null);
							show("Password saved. Sign in to continue.");
						} else if (action === "verify" || action === "reset") {
							await api(`auth/request/${action}`, { email });
							show("If eligible, check your inbox for a link.");
						} else
							set(await api<Session>("auth/password", { email, password }));
					});
				}}
			>
				{!token && (
					<label>
						Email
						<input type="email" required name="email" autoComplete="email" />
					</label>
				)}
				<label>
					Password
					<input
						name="password"
						type="password"
						minLength={12}
						maxLength={256}
						required
						autoComplete={token ? "new-password" : "current-password"}
					/>
				</label>
				<button type="submit">{token ? "Set password" : "Sign in"}</button>
				{!token && (
					<>
						<button type="submit" value="verify" formNoValidate>
							Create account
						</button>
						<button type="submit" value="reset" formNoValidate>
							Forgot password
						</button>
						<button type="button" onClick={google}>
							Continue with Google
						</button>
					</>
				)}
			</form>
			<p role="status">{message}</p>
		</section>
	);
}
