import NextAuth from "next-auth";
import Credentials from "next-auth/providers/credentials";
import MicrosoftEntraID from "next-auth/providers/microsoft-entra-id";
import bcrypt from "bcryptjs";
import { eq } from "drizzle-orm";
import { db, schema } from "@/db";
import { authConfig, entraEnabled, GRAPH_SCOPES } from "@/auth.config";

declare module "next-auth" {
  interface Session {
    user: {
      id: string;
      name?: string | null;
      email?: string | null;
      image?: string | null;
      isAdmin: boolean;
      roleTitle: string;
    };
    accessToken?: string;
    authError?: "RefreshTokenError" | "Deactivated" | "NotProvisioned";
  }
}

function tenantTokenEndpoint() {
  // issuer looks like https://login.microsoftonline.com/<tenant>/v2.0
  const issuer = process.env.AUTH_MICROSOFT_ENTRA_ID_ISSUER ?? "";
  return issuer.replace(/\/v2\.0\/?$/, "") + "/oauth2/v2.0/token";
}

async function refreshAccessToken(token: Record<string, unknown>) {
  try {
    const res = await fetch(tenantTokenEndpoint(), {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({
        client_id: process.env.AUTH_MICROSOFT_ENTRA_ID_ID ?? "",
        client_secret: process.env.AUTH_MICROSOFT_ENTRA_ID_SECRET ?? "",
        grant_type: "refresh_token",
        refresh_token: String(token.refreshToken ?? ""),
      }),
    });
    const data = await res.json();
    if (!res.ok) throw data;
    return {
      ...token,
      accessToken: data.access_token,
      expiresAt: Math.floor(Date.now() / 1000) + Number(data.expires_in ?? 3600),
      refreshToken: data.refresh_token ?? token.refreshToken,
      error: undefined,
    };
  } catch {
    return { ...token, error: "RefreshTokenError" };
  }
}

const providers = [
  Credentials({
    credentials: { email: { label: "Email" }, password: { label: "Password", type: "password" } },
    async authorize(creds) {
      const email = String(creds?.email ?? "").toLowerCase().trim();
      const password = String(creds?.password ?? "");
      if (!email || !password) return null;
      const user = await db.query.users.findFirst({ where: eq(schema.users.email, email) });
      if (!user?.passwordHash || !user.active) return null;
      const ok = await bcrypt.compare(password, user.passwordHash);
      if (!ok) return null;
      return { id: user.id, email: user.email, name: user.name, image: user.image };
    },
  }),
  ...(entraEnabled()
    ? [
        MicrosoftEntraID({
          clientId: process.env.AUTH_MICROSOFT_ENTRA_ID_ID,
          clientSecret: process.env.AUTH_MICROSOFT_ENTRA_ID_SECRET,
          issuer: process.env.AUTH_MICROSOFT_ENTRA_ID_ISSUER,
          authorization: { params: { scope: GRAPH_SCOPES } },
        }),
      ]
    : []),
];

export const { handlers, auth, signIn, signOut } = NextAuth({
  ...authConfig,
  providers,
  callbacks: {
    ...authConfig.callbacks,
    async jwt({ token, account, profile }) {
      // Initial sign-in: link the DB user (and capture Graph tokens for OAuth).
      if (account) {
        if (account.provider !== "credentials") {
          token.accessToken = account.access_token;
          token.refreshToken = account.refresh_token;
          token.expiresAt = account.expires_at;
        }

        const email = (token.email ?? profile?.email ?? "").toString().toLowerCase();
        if (email) {
          const existing = await db.query.users.findFirst({
            where: eq(schema.users.email, email),
          });
          if (existing) {
            token.dbId = existing.id;
            token.isAdmin = existing.isAdmin;
            token.roleTitle = existing.roleTitle;
            token.active = existing.active;
          } else if (account.provider !== "credentials") {
            const domain = (process.env.AUTO_PROVISION_DOMAIN ?? "").toLowerCase();
            if (domain && email.endsWith("@" + domain)) {
              const [created] = await db
                .insert(schema.users)
                .values({
                  name: token.name ?? email.split("@")[0],
                  email,
                  image: typeof token.picture === "string" ? token.picture : null,
                })
                .returning();
              token.dbId = created.id;
              token.isAdmin = created.isAdmin;
              token.roleTitle = created.roleTitle;
              token.active = created.active;
            } else {
              token.error = "NotProvisioned";
            }
          }
        }
        return token;
      }

      // Refresh the Graph access token when expired (OAuth sessions only).
      const expiresAt = Number(token.expiresAt ?? 0);
      if (token.refreshToken && expiresAt && Date.now() / 1000 > expiresAt - 60) {
        return refreshAccessToken(token as Record<string, unknown>);
      }
      return token;
    },
    async session({ session, token }) {
      session.user.id = String(token.dbId ?? "");
      session.user.isAdmin = Boolean(token.isAdmin);
      session.user.roleTitle = String(token.roleTitle ?? "Team Member");
      session.accessToken = typeof token.accessToken === "string" ? token.accessToken : undefined;
      if (token.error === "RefreshTokenError") session.authError = "RefreshTokenError";
      if (token.error === "NotProvisioned") session.authError = "NotProvisioned";
      if (token.active === false) session.authError = "Deactivated";
      return session;
    },
  },
});
