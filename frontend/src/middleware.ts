import NextAuth from "next-auth";
import { authConfig } from "@/auth.config";

// Edge-safe instance: decodes the session cookie, no DB access.
export const { auth: middleware } = NextAuth(authConfig);

export default middleware;

export const config = {
  matcher: ["/((?!api/auth|_next/static|_next/image|favicon.ico|.*\\.png$).*)"],
};
