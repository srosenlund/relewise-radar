import { createHmac, timingSafeEqual } from "node:crypto";

// The Signals page is locked with one shared password, SIGNALS_PASSWORD. Signing in sets a cookie that holds a
// keyed hash of the password: the cookie never holds the password itself, and it stops working when the password changes.
export const COOKIE = "signals_session";

const mac = (key: string, text: string) => createHmac("sha256", key).update(text).digest();

export const sessionFor = (password: string) => mac(password, "signals-session").toString("hex");

// Compares two strings without showing, through timing, where they differ.
export const same = (a: string, b: string) => timingSafeEqual(mac("compare", a), mac("compare", b));
