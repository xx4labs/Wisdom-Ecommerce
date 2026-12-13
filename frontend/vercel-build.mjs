import { cp, mkdir, writeFile } from "node:fs/promises";

// Vercel serves the built assets. Django handles page data, session cookies,
// account actions, and payment redirects behind the same browser origin.
const backend = new URL(process.env.RENDER_BACKEND_ORIGIN);
if (backend.protocol !== "https:" || backend.href !== backend.origin + "/") {
  throw new Error("Set RENDER_BACKEND_ORIGIN to the HTTPS origin of the Render service.");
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
