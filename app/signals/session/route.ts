import { NextResponse } from "next/server";
import { COOKIE, same, sessionFor } from "@/lib/session";

// The sign-in form posts here. The right password sets the session cookie that proxy.ts looks for.
// ponytail: no limit on tries. Fine for a long random password; put a rate limit in front if people choose their own.
export async function POST(request: Request) {
  const password = process.env.SIGNALS_PASSWORD;
  const form = await request.formData().catch(() => null);
  if (password && !same(String(form?.get("password") ?? ""), password)) {
    return NextResponse.redirect(new URL("/signals/login#wrong", request.url), 303);
  }
  const response = NextResponse.redirect(new URL("/signals", request.url), 303);
  if (password) {
    response.cookies.set(COOKIE, sessionFor(password), {
      httpOnly: true,
      secure: new URL(request.url).protocol === "https:",
      sameSite: "lax",
      path: "/signals",
      maxAge: 60 * 60 * 24 * 30,
    });
  }
  return response;
}
