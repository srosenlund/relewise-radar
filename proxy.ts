import { createHash, timingSafeEqual } from "node:crypto";
import { NextResponse, type NextRequest } from "next/server";

// Locks /signals with HTTP Basic Auth when SIGNALS_PASSWORD is set. Any user name is accepted; the password decides.
// Without the variable the page is open, and lib/signals.ts then only has sample data to show.
const sha = (s: string) => createHash("sha256").update(s).digest();

export function proxy(request: NextRequest) {
  const password = process.env.SIGNALS_PASSWORD;
  if (!password) return NextResponse.next();
  const [scheme, encoded] = (request.headers.get("authorization") ?? "").split(" ");
  const given = scheme === "Basic" && encoded ? Buffer.from(encoded, "base64").toString().split(":").slice(1).join(":") : "";
  if (timingSafeEqual(sha(given), sha(password))) return NextResponse.next();
  return new NextResponse("Sign in to see Signals.", {
    status: 401,
    headers: { "WWW-Authenticate": 'Basic realm="Relewise Radar Signals"' },
  });
}

export const config = { matcher: "/signals(.*)" };
