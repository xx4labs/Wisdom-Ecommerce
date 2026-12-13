import { cp, mkdir, writeFile } from "node:fs/promises";

// Vercel serves the built assets. Django handles page data, session cookies,
// account actions, and payment redirects behind the same browser origin.
const origin = process.env.RENDER_BACKEND_ORIGIN?.trim();
const backend = origin && URL.canParse(origin) ? new URL(origin) : null;
if (!backend || backend.protocol !== "https:" || backend.href !== backend.origin + "/") {
  throw new Error("Set RENDER_BACKEND_ORIGIN in the Vercel project's Environment Variables to the public HTTPS origin of your Django service on Render, then redeploy.");
}
const output = ".vercel/output";
await mkdir(output + "/static", { recursive: true });
await cp("assets", output + "/static/assets", { recursive: true });
await writeFile(output + "/config.json", JSON.stringify({
  version: 3,
  routes: [
    { handle: "filesystem" },
    { src: "/(.*)", dest: backend.origin + "/$1" },
  ],
}, null, 2));
