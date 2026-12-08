import {
  httpError,
  ProductError,
  CommandBook,
  type Client,
  type Method,
} from "./model";
export function privateClient({
  base,
  token,
  account,
  active,
  exportCsv,
  commands,
  readOnly = false,
}: {
  base: string;
  token: string;
  account: string;
  active: () => boolean;
  exportCsv: Client["exportCsv"];
  commands: CommandBook;
  readOnly?: boolean;
}): Client {
  const check = () => {
    if (!active())
      throw new ProductError(
        401,
        "Session changed. Reopen this page after signing in."
      );
  };
  return {
    scope: JSON.stringify([base, account]),
    commands,
    current: active,
    exportCsv,
    request: async <T>(
      path: string,
      method: Method = "GET",
      body?: object,
      signal?: AbortSignal,
      csv = false
    ) => {
      check();
      if (!path.startsWith("/") || path.startsWith("//"))
        throw new ProductError(400, "Invalid request path.");
      if (readOnly && method !== "GET")
        throw new ProductError(403, "This account has view-only access.");
      const c = new AbortController(),
        cancel = () => c.abort();
      if (signal?.aborted) c.abort();
      else signal?.addEventListener("abort", cancel);
      const timeout = setTimeout(cancel, 15000);
      try {
        const response = await fetch(base + path, {
          method,
          headers: {
            Accept: csv ? "text/csv" : "application/json",
            Authorization: "Bearer " + token,
            "Content-Type": "application/json",
            "Cache-Control": "no-store",
          },
          cache: "no-store",
          body: body === undefined ? undefined : JSON.stringify(body),
          signal: c.signal,
        });
        check();
        if (csv && response.ok) {
          if (!response.headers.get("content-type")?.includes("text/csv"))
            throw new ProductError(502, "Invalid export response.");
          const text = await response.text();
          check();
          return text as T;
        }
        const result = await response.json().catch(() => null);
        check();
        if (!response.ok || !result?.success)
          throw httpError(response.ok ? 502 : response.status, result || {});
        return result.data as T;
      } finally {
        clearTimeout(timeout);
        signal?.removeEventListener("abort", cancel);
      }
    },
  };
}
