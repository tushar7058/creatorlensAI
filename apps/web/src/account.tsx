import { useState } from "react";
import { api, ApiError } from "./api";
export type Session = { mode?: string; role: "viewer" | "operator" | "admin" };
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
			show("Account update failed. Check the email and your permissions.");
		}
	}
	const [register, choose] = useState(false);
	const [busy, wait] = useState(false);
	if (session)
		return (
			<details>
				<summary>Account</summary>
				<p>Signed in as {session.role}</p>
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
	const action = register ? "Create account" : "Sign in";
	return (
		<section className="login">
			<small>CREATORLENS</small>
			<h1>{action}</h1>
			<form
				aria-busy={busy}
				onSubmit={async (e) => {
					e.preventDefault();
					if (busy) return;
					const data = new FormData(e.currentTarget);
					show("");
					wait(true);
					try {
						const result = await api<Session>(
							register ? "auth/register" : "auth/password",
							{
								email: String(data.get("email")).trim(),
								password: data.get("password"),
							},
						);
						choose(false);
						set(result);
					} catch (error) {
						const status = error instanceof ApiError ? error.status : 0;
						show(
							status === 401
								? "Incorrect email or password."
								: status === 409
									? "An account already exists. Sign in with your password."
									: status === 429
										? "Too many attempts. Wait a minute and try again."
										: status === 422
											? "Check the email and password length."
											: status === 403
												? "Sign-in blocked. Check the dashboard address."
												: register
													? "Registration could not be confirmed. Try signing in before registering again."
													: "Cannot sign in right now. Try again shortly.",
						);
					} finally {
						wait(false);
					}
				}}
			>
				<label className="wide">
					Email
					<input type="email" autoComplete="username" name="email" required />
				</label>
				<label className="wide">
					Password
					<input
						type="password"
						autoComplete={register ? "new-password" : "current-password"}
						name="password"
						minLength={12}
						maxLength={256}
						required
						aria-describedby={register ? "password-help" : undefined}
					/>
				</label>
				{register && (
					<span id="password-help">
						Use 12–256 characters. Keep your password safe. Recovery requires
						administrator assistance.
					</span>
				)}
				<button className="wide" type="submit" disabled={busy}>
					{busy ? "Please wait…" : action}
				</button>
			</form>
			{message && <p role="alert">{message}</p>}
			<p>
				{register ? "Already registered?" : "New to CreatorLens?"}{" "}
				<button
					type="button"
					className="link"
					disabled={busy}
					onClick={() => {
						show("");
						choose(!register);
					}}
				>
					{register ? "Sign in" : "Create account"}
				</button>
			</p>
		</section>
	);
}
