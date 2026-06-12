import { neon } from "@neondatabase/serverless";
import { drizzle } from "drizzle-orm/neon-http";
import * as schema from "./schema";

// Lazy init so `next build` succeeds without DATABASE_URL.
const url =
  process.env.DATABASE_URL ??
  "postgres://placeholder:placeholder@placeholder.neon.tech/pulse";

const sql = neon(url);
export const db = drizzle(sql, { schema });
export { schema };
