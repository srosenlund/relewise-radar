import type { Metadata } from "next";
import Link from "next/link";
import { card, label } from "../../ui";

export const metadata: Metadata = { title: "Sign in · Relewise Radar" };

// A plain HTML form: it works without JavaScript. A wrong password comes back to #wrong, which shows the message.
export default function Page() {
  return (
    <main className="mx-auto flex min-h-[calc(100vh-3.5rem)] max-w-[1440px] flex-col items-center justify-center rounded-2xl bg-white px-6 py-16 shadow-xl">
      <Link href="/" className="text-[22px] font-extrabold tracking-tight text-blue [font-stretch:120%]">
        Relewise Radar
      </Link>
      <form method="post" action="/signals/session" className={`${card} mt-8 w-full max-w-sm p-8`}>
        <h1 className="text-3xl">
          Signals<span className="text-blue">.</span>
        </h1>
        <p className="mt-2 text-[15px] text-muted">Private. Sign in with the password you were given.</p>
        <label htmlFor="password" className={`mt-6 block ${label}`}>
          Password
        </label>
        <input
          id="password"
          name="password"
          type="password"
          autoComplete="current-password"
          required
          autoFocus
          aria-describedby="wrong"
          className="mt-2 h-[45px] w-full rounded-full border-2 border-ice-dark px-5 text-[15px] outline-none transition-colors focus:border-blue"
        />
        <p id="wrong" role="alert" className={`mt-3 hidden rounded-2xl bg-yellow-light px-4 py-2 target:block ${label}`}>
          That password is not right. Try again.
        </p>
        <button className="mt-6 h-[45px] w-full rounded-full bg-blue text-[15px] font-bold text-white transition-colors hover:bg-blue-dark">
          Sign in
        </button>
      </form>
      <Link href="/" className={`mt-6 text-muted transition-colors hover:text-blue ${label}`}>
        Back to the radar
      </Link>
    </main>
  );
}
