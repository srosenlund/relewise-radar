import { NextResponse, type NextRequest } from "next/server";
import { COOKIE, same, sessionFor } from "@/lib/session";

// Locks /signals when SIGNALS_PASSWORD is set: without the session cookie the visitor is sent to the sign-in page.
// Without the variable the page is open, and lib/signals.ts then only has sample data to show.
const OPEN = ["/signals/login", "/signals/session"]; // the sign-in form and the address it posts to

export function proxy(request: NextRequest) {
  const password = process.env.SIGNALS_PASSWORD;
  if (!password || OPEN.includes(request.nextUrl.pathname)) return NextResponse.next();
  if (same(request.cookies.get(COOKIE)?.value ?? "", sessionFor(password))) return NextResponse.next();
  return NextResponse.redirect(new URL("/signals/login", request.url));
}

export const config = { matcher: "/signals(.*)" };
