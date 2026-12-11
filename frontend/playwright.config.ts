import { defineConfig, devices } from "@playwright/test";

const port = 3100;
const mockPort = 4010;
const baseURL = `http://localhost:${port}`;

/**
 * Browser tests run against the production build, served by the standalone
 * server the container image runs (it needs the static files copied beside it).
 * No real backend runs. A call the browser makes is answered in the test with
 * `page.route`; a call the Next server makes itself (Server Components,
 * `generateMetadata`) goes to `e2e/mock-backend.mjs`. A test that needs the
 * real API needs a stack started with `docker compose` and says so.
 */
export default defineConfig({
  testDir: "./e2e",
  fullyParallel: true,
  forbidOnly: Boolean(process.env.CI),
  retries: process.env.CI ? 1 : 0,
  // Annotations only mean something to GitHub; any other CI gets the plain list.
  reporter: process.env.GITHUB_ACTIONS
    ? [["github"], ["html", { open: "never" }]]
    : process.env.CI
      ? [["list"], ["html", { open: "never" }]]
      : "list",
  use: { baseURL, trace: "retain-on-failure" },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: [
    {
      command: "node e2e/mock-backend.mjs",
      port: mockPort,
      reuseExistingServer: !process.env.CI,
      env: { MOCK_BACKEND_PORT: String(mockPort) },
    },
    {
      command:
        "pnpm build && mkdir -p .next/standalone/.next && cp -r .next/static .next/standalone/.next/ && " +
        `cp -r public .next/standalone/ && PORT=${port} HOSTNAME=localhost node .next/standalone/server.js`,
      url: `${baseURL}/login`,
      reuseExistingServer: !process.env.CI,
      timeout: 240_000,
      // What Server Components fetch at run time; the rewrite target is fixed at build.
      env: { BACKEND_URL: `http://127.0.0.1:${mockPort}` },
    },
  ],
});
