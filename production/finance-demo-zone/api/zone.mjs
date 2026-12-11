import { Readable } from "node:stream";
import { pipeline } from "node:stream/promises";

const upstream = "https://trickee-founder-web-pylmkxap6a-el.a.run.app";
const parents = ["https://www.trickee.co.in", "https://trickee.co.in"];
if (process.env.NODE_ENV === "development") parents.push("http://localhost:3000");
const ancestors = "frame-ancestors " + parents.join(" ");
const portfolio = "/finance?partner_id=dealer-finance-demo&start=2026-10-26&end=2026-12-06";

function entry(res) {
  res.setHeader("Content-Type", "text/html; charset=utf-8");
  res.setHeader("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; " + ancestors);
  res.end(`<!doctype html><html lang="en"><title>Opening Trickee Finance</title><body><script>
    const parents = ${JSON.stringify(parents)};
    window.addEventListener("message", event => {
      if (event.source !== parent || !parents.includes(event.origin)) return;
      const {type, token, lifetime} = event.data || {};
      if (type !== "finance-login" && !(type === "finance-session" && typeof token === "string" && token.length > 0)) return;
      for (const key of ["access-token","refresh-token","access-token-expires-at"]) localStorage.removeItem("trickee:" + key);
      sessionStorage.removeItem("trickee:user-profile");
      if (type === "finance-login") { location.replace("/emi-demo"); return; }
      localStorage.setItem("trickee:access-token", token);
      localStorage.setItem("trickee:access-token-expires-at", String(Date.now() + 1000 * lifetime));
      location.replace(${JSON.stringify(portfolio)});
    });
    for (const origin of parents) parent.postMessage("finance-ready", origin);
  </script></body></html>`);
}

export default async function zone(req, res) {
  const input = new URL(req.url, "https://gateway.invalid");
  const path = input.searchParams.get("route") || input.pathname;
  input.searchParams.delete("route");
  res.setHeader("Cache-Control", "private, no-store");
  res.setHeader("Referrer-Policy", "no-referrer");
  res.setHeader("X-Content-Type-Options", "nosniff");
  res.setHeader("Content-Security-Policy", ancestors);
  if (path === "/workspace-entry" && req.method === "GET") return entry(res);
  if (["/", "/login"].includes(path)) { res.writeHead(302, {Location:"/emi-demo"}); return res.end(); }
  const asset = /^\/_next\/static\/[a-zA-Z0-9_./%()[\]~-]+$/.test(path) || /^\/[\w/-]+\.(?:svg|png|webp|ico|woff2)$/.test(path);
  const page = /^\/(?:emi-demo|finance(?:\/[a-zA-Z0-9_-]+)*)\/?$/.test(path);
  const api = /^\/api\/backend\/(?:finance(?:\/[\w-]+)*|auth\/(?:me|demo-finance-login|refresh|logout))\/?$/.test(path);
  if (!(api || asset || page) || /(?:\.\.|%2e|%2f|%5c)/i.test(path)) { res.statusCode = 403; return res.end("Finance workspace access only."); }
  if (!(api ? ["GET","POST","PATCH","PUT","DELETE","HEAD"] : ["GET","HEAD"]).includes(req.method)) { res.statusCode = 405; return res.end(); }
  const url = new URL(upstream);
  url.pathname = path;
  url.search = input.search;
  const headers = new Headers();
  for (const name of ["accept","content-type","rsc","next-router-state-tree","next-router-prefetch","next-router-segment-prefetch","next-url"]) {
    if (typeof req.headers[name] === "string") headers.set(name, req.headers[name]);
  }
  if (api && req.headers.authorization) headers.set("authorization", req.headers.authorization);
  const options = { method: req.method, headers, redirect:"manual", signal:AbortSignal.timeout(50000) };
  if (!["GET","HEAD"].includes(req.method)) {
    if (req.body !== undefined) options.body = typeof req.body === "object" && !Buffer.isBuffer(req.body) ? JSON.stringify(req.body) : req.body;
    else { options.body = req; options.duplex = "half"; }
  }
  try {
    const response = await fetch(url, options);
    res.statusCode = response.status;
    for (const name of ["content-type","content-disposition","vary"]) {
      const value = response.headers.get(name);
      if (value) res.setHeader(name, value);
    }
    const csp = response.headers.get("content-security-policy");
    if (csp) res.setHeader("Content-Security-Policy", csp.replace(/frame-ancestors[^;]*/gi, ancestors));
    const loc = response.headers.get("location");
    if (loc) {
      const dest = new URL(loc, url);
      if (dest.origin !== upstream) { res.statusCode = 502; return res.end(); }
      res.setHeader("Location", dest.pathname + dest.search);
    }
    if (asset && response.ok && path.startsWith("/_next/static/")) res.setHeader("Cache-Control","public, max-age=31536000, immutable");
    if (response.body && req.method !== "HEAD") await pipeline(Readable.fromWeb(response.body), res);
    else res.end();
  } catch {
    if (!res.headersSent) res.statusCode = 502;
    res.end("Finance service unavailable.");
  }
}
