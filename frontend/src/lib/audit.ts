import { db, schema } from "@/db";
import type { User } from "@/db/schema";

export async function logAudit(opts: {
  actor: User | null;
  viaAi?: boolean;
  action: string;
  entity: string;
  entityId?: string | null;
  detail?: unknown;
}) {
  try {
    await db.insert(schema.auditLog).values({
      actorId: opts.actor?.id ?? null,
      actorName: opts.actor?.name ?? (opts.viaAi ? "AI (approved)" : "System"),
      viaAi: !!opts.viaAi,
      action: opts.action,
      entity: opts.entity,
      entityId: opts.entityId ?? null,
      detail: opts.detail ?? null,
    });
  } catch (e) {
    console.error("audit log failed", e);
  }
}
