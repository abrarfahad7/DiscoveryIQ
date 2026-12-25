import { useState, useEffect } from "react";
import { api } from "./api";
type Status = { running: boolean; error: boolean };
export function Refresh({ done }: { done: () => void }) {
  const [state, set] = useState<"idle" | "busy" | "ready" | "error">("idle");
  useEffect(() => {
    if (state !== "busy") return;
    let live = true;
    const check = setInterval(
      () =>
        api<Status>("/refresh")
          .then((s) => {
            if (!live || s.running) return;
            if (s.error) set("error");
            else {
              set("ready");
              done();
            }
          })
          .catch(() => {
            if (live) set("error");
          }),
      2000,
    );
    return () => {
      live = false;
      clearInterval(check);
    };
  }, [state, done]);
  return (
    <>
      <button
        disabled={state === "busy"}
        onClick={async () => {
          set("busy");
          try {
            const result = await api<Status>("/refresh", {});
            if (result.error) set("error");
          } catch {
            set("error");
          }
        }}
      >
        {state === "busy" ? "Refreshing…" : "Refresh catalog"}
      </button>
      <span role="status">
        {state === "error"
          ? "Refresh unavailable. Showing stored titles."
          : state === "ready"
            ? "Catalog refreshed."
            : ""}
      </span>
    </>
  );
}
