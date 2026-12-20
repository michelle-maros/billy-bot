// Starts the dashboard in demo mode: invented data, no database, no login.
// A script instead of `NEXT_PUBLIC_DEMO=1 next dev` in package.json because that
// syntax does not work on Windows, and next.config.ts insists on an API target
// even though demo mode never calls it.
import { spawn } from "node:child_process";

const env = {
  ...process.env,
  NEXT_PUBLIC_DEMO: "1",
  API_PROXY_TARGET: process.env.API_PROXY_TARGET || "http://127.0.0.1:8000",
};

const child = spawn("npx", ["next", "dev"], {
  stdio: "inherit",
  env,
  shell: process.platform === "win32",
});
child.on("exit", (code) => process.exit(code ?? 0));
