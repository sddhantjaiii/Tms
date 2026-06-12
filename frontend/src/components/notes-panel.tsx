import { Lock, Share2, Trash2 } from "lucide-react";
import { createNote, deleteNote } from "@/app/ai-actions";
import { dateLabel } from "@/lib/utils";
import type { ApiNote } from "@/lib/types";

export function NotesPanel({ subjectId, subjectName, notes }: {
  subjectId: string; subjectName: string; notes: ApiNote[];
}) {
  return (
    <div>
      <div className="mb-3 flex items-center gap-2">
        <Lock className="h-3.5 w-3.5 text-neutral-400" />
        <h3 className="section-title">Private notes</h3>
        <span className="text-[11px] text-neutral-400">— only you can see these; {subjectName} never can</span>
      </div>
      <form action={createNote} className="mb-3 space-y-2">
        <input type="hidden" name="subjectId" value={subjectId} />
        <textarea name="body" rows={2} required placeholder={`A private observation about ${subjectName}…`}
          className="input text-sm" />
        <div className="flex items-center justify-between">
          <label className="flex items-center gap-1.5 text-xs text-neutral-500">
            <input type="checkbox" name="sharedWithManager" className="h-3.5 w-3.5" />
            Share with my manager
          </label>
          <button className="btn-primary px-3 py-1.5 text-xs">Save note</button>
        </div>
      </form>
      {notes.length === 0 ? (
        <p className="text-xs text-neutral-400">No notes yet.</p>
      ) : (
        <ul className="space-y-2">
          {notes.map((n) => (
            <li key={n.id} className="rounded-xl border border-line/70 p-3">
              <div className="mb-1 flex items-center gap-2 text-[11px] text-neutral-400">
                {dateLabel(n.noteDate)} · {n.authorName}
                {n.sharedWithManager ? <span className="inline-flex items-center gap-1 text-brand-600"><Share2 className="h-3 w-3" /> shared</span> : null}
                {n.createdVia === "chat" ? <span className="rounded bg-brand-50 px-1.5 py-0.5 text-brand-600">via chat</span> : null}
              </div>
              <p className="text-sm text-neutral-700">{n.body}</p>
              <form action={deleteNote} className="mt-1.5">
                <input type="hidden" name="noteId" value={n.id} />
                <input type="hidden" name="subjectId" value={subjectId} />
                <button className="text-[11px] text-rose-500 hover:underline inline-flex items-center gap-1"><Trash2 className="h-3 w-3" /> delete</button>
              </form>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
