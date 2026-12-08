import { defineConfig } from "orval";

/**
 * The API client is generated from the backend's OpenAPI document
 * (`src/generated/api/openapi.json`, written by `pnpm generate:api`).
 *
 * - `hooks/<tag>/<tag>.ts`: one function per operation (`foldersListFolders`)
 *   and a TanStack Query hook for it (`useFoldersListFolders`).
 * - `model/`: the request and response types.
 * - `zod/<tag>/<tag>.ts`: Zod schemas for request bodies only.
 *
 * Every call goes through `apiFetch` (`src/lib/api/orval-fetch.ts`).
 */
const input = {
  target: "./src/generated/api/openapi.json",
  override: { transformer: "./orval/drop-streams.mjs" },
};

export default defineConfig({
  api: {
    input,
    output: {
      mode: "tags-split",
      target: "./src/generated/api/hooks",
      schemas: "./src/generated/api/model",
      client: "react-query",
      httpClient: "fetch",
      clean: true,
      override: {
        fetch: { includeHttpResponseReturnType: false },
        mutator: { path: "./src/lib/api/orval-fetch.ts", name: "apiFetch" },
      },
    },
  },
  zod: {
    input,
    output: {
      mode: "tags-split",
      target: "./src/generated/api/zod",
      client: "zod",
      clean: true,
      override: {
        zod: {
          version: 4,
          generate: { body: true, param: false, query: false, header: false, response: false },
        },
      },
    },
  },
});
