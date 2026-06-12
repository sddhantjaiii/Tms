"use client";

import {
  createContext,
  useContext,
  useEffect,
  useRef,
  useState,
  useTransition,
} from "react";
import { Check, LoaderCircle, TriangleAlert } from "lucide-react";

export type SaveResult = { ok: true; message?: string } | { ok: false; error: string };

const StatusContext = createContext<{ pending: boolean; result: SaveResult | null }>({
  pending: false,
  result: null,
});

// Coalesces bursts like arrow-key browsing through a <select> into one save.
const SAVE_DEBOUNCE_MS = 400;

type Field = HTMLInputElement | HTMLSelectElement;

function revertToServerValue(el: Field) {
  if (el instanceof HTMLSelectElement) {
    for (const opt of Array.from(el.options)) opt.selected = opt.defaultSelected;
  } else if (el.type === "checkbox") {
    el.checked = el.defaultChecked;
  } else {
    el.value = el.defaultValue;
  }
}

/**
 * Form whose fields save themselves: selects/checkboxes shortly after a
 * change, text inputs on blur or Enter. Each save sends ONLY the changed
 * field (plus the hidden userId), so half-edited siblings are never
 * persisted and a completing save never resets the rest of the row.
 * Failed saves revert the field to the last server value. Place
 * <AutoSaveStatus /> anywhere inside for feedback.
 */
export function AutoSaveForm({
  action,
  className,
  children,
}: {
  action: (formData: FormData) => Promise<SaveResult>;
  className?: string;
  children: React.ReactNode;
}) {
  const formRef = useRef<HTMLFormElement>(null);
  const actionRef = useRef(action);
  const timersRef = useRef(new Map<string, ReturnType<typeof setTimeout>>());
  const queueRef = useRef<Promise<unknown>>(Promise.resolve());
  const [pending, startTransition] = useTransition();
  const [result, setResult] = useState<SaveResult | null>(null);

  useEffect(() => {
    actionRef.current = action;
  }, [action]);

  useEffect(() => {
    const form = formRef.current;
    if (!form) return;
    const timers = timersRef.current;

    const save = (el: Field) => {
      if (!el.checkValidity()) {
        el.reportValidity(); // show why this field won't save instead of failing silently
        return;
      }
      const userId = (form.elements.namedItem("userId") as HTMLInputElement | null)?.value;
      if (!userId) return;
      const data = new FormData();
      data.set("userId", userId);
      data.set(
        el.name,
        el instanceof HTMLInputElement && el.type === "checkbox"
          ? el.checked
            ? "on"
            : "off"
          : el.value
      );
      startTransition(async () => {
        // Chain saves so two quick edits can't reach the DB out of order.
        const run = queueRef.current.then(() => actionRef.current(data));
        queueRef.current = run.catch(() => {});
        const res = await run.catch(
          (): SaveResult => ({ ok: false, error: "Couldn't save — please try again" })
        );
        setResult(res);
        if (!res.ok) revertToServerValue(el);
        else if (el instanceof HTMLInputElement && el.type === "password") el.value = "";
      });
    };

    const onChange = (e: Event) => {
      const el = e.target as Field;
      if (!el?.name || el.name === "userId") return;
      clearTimeout(timers.get(el.name));
      timers.set(el.name, setTimeout(() => save(el), SAVE_DEBOUNCE_MS));
    };

    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Enter" && e.target instanceof HTMLInputElement) {
        e.preventDefault();
        e.target.blur(); // commit the field -> fires change -> saves
      }
    };

    form.addEventListener("change", onChange);
    form.addEventListener("keydown", onKeyDown);
    return () => {
      form.removeEventListener("change", onChange);
      form.removeEventListener("keydown", onKeyDown);
      timers.forEach((t) => clearTimeout(t));
      timers.clear();
    };
  }, []);

  return (
    <StatusContext.Provider value={{ pending, result }}>
      <form ref={formRef} className={className} onSubmit={(e) => e.preventDefault()}>
        {children}
      </form>
    </StatusContext.Provider>
  );
}

export function AutoSaveStatus() {
  const { pending, result } = useContext(StatusContext);
  const [showSaved, setShowSaved] = useState(false);

  useEffect(() => {
    if (result?.ok) {
      setShowSaved(true);
      const t = setTimeout(() => setShowSaved(false), 2500);
      return () => clearTimeout(t);
    }
  }, [result]);

  let content: React.ReactNode;
  if (pending) {
    content = (
      <span className="flex items-center gap-1.5 text-xs text-neutral-400">
        <LoaderCircle className="h-3.5 w-3.5 animate-spin" /> Saving…
      </span>
    );
  } else if (result && !result.ok) {
    content = (
      <span className="flex items-center gap-1.5 text-xs text-rose-500">
        <TriangleAlert className="h-3.5 w-3.5" /> {result.error}
      </span>
    );
  } else if (showSaved) {
    content = (
      <span className="flex items-center gap-1.5 text-xs text-emerald-600">
        <Check className="h-3.5 w-3.5" /> {(result?.ok && result.message) || "Saved"}
      </span>
    );
  } else {
    content = <span className="text-[10px] text-neutral-300">Changes save automatically</span>;
  }

  return (
    <span role="status" aria-live="polite">
      {content}
    </span>
  );
}
