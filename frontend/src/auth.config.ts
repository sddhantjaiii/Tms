import type { NextAuthConfig } from "next-auth";

/**
 * Edge-safe base config (no DB imports) — shared by middleware and the full
 * server instance in src/auth.ts. Providers live in src/auth.ts; the
 * middleware instance only needs to decode the session cookie.
 */
export const GRAPH_SCOPES =
  "openid profile email offline_access User.Read Calendars.Read OnlineMeetings.Read OnlineMeetingTranscript.Read.All";

/** Microsoft Entra ID sign-in is optional — enabled when env vars are set. */
export const entraEnabled = () => !!process.env.AUTH_MICROSOFT_ENTRA_ID_ID;

export const authConfig: NextAuthConfig = {
  providers: [],
  session: { strategy: "jwt" },
  pages: { signIn: "/login" },
  callbacks: {
    authorized({ auth, request }) {
      const { pathname } = request.nextUrl;
      if (pathname.startsWith("/login")) return true;
      return !!auth?.user;
    },
  },
};
