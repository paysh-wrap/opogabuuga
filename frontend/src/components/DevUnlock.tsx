import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, ApiError } from "../lib/api";

/** D195: developer password lock for the AnkhReflect option (hidden until unlocked; lock again in one click). */
export default function DevUnlock() {
  const qc = useQueryClient();
  const [pw, setPw] = useState("");
  const [err, setErr] = useState("");
  const st = useQuery({ queryKey: ["dev-ankh"], queryFn: () => api<{ unlocked: boolean }>("/api/dev/ankhreflect") });
  const done = () => { setPw(""); setErr(""); void qc.invalidateQueries({ queryKey: ["dev-ankh"] }); void qc.invalidateQueries({ queryKey: ["connections"] }); };
  const unlock = useMutation({
    mutationFn: (password: string) => api("/api/dev/ankhreflect/unlock", { method: "POST", body: JSON.stringify({ password }) }),
    onSuccess: done,
    onError: (e) => setErr(e instanceof ApiError ? e.message : "unlock failed"),
  });
  const lock = useMutation({ mutationFn: () => api("/api/dev/ankhreflect/lock", { method: "POST" }), onSuccess: done });
  const submit = (e: FormEvent) => { e.preventDefault(); if (pw) unlock.mutate(pw); };
  if (!st.data) return null;
  return (
    <section className="rounded-xl border border-blue bg-card p-3 text-sm" data-testid="dev-unlock">
      <h2 className="font-semibold text-gold">Developer options · AnkhReflect</h2>
      {st.data.unlocked ? (
        <p className="mt-1">Unlocked — the AnkhReflect card is shown below.{" "}
          <button type="button" className="rounded-md border border-blue px-2 py-0.5 text-blue" onClick={() => lock.mutate()}>Lock</button>
        </p>
      ) : (
        <form className="mt-1 flex flex-wrap items-center gap-2" onSubmit={submit}>
          <input type="password" aria-label="Developer password" autoComplete="off" value={pw} onChange={(e) => setPw(e.target.value)}
            className="rounded-md border border-blue bg-transparent px-2 py-1" placeholder="Developer password" />
          <button type="submit" disabled={!pw || unlock.isPending} className="rounded-md border border-blue px-3 py-1 font-semibold text-blue disabled:opacity-50">Unlock</button>
          {err && <span className="text-goldLight">{err}</span>}
        </form>
      )}
    </section>
  );
}
