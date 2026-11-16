import { defineConfig, globalIgnores } from "eslint/config";
import nextVitals from "eslint-config-next/core-web-vitals";
import nextTs from "eslint-config-next/typescript";

const eslintConfig = defineConfig([
  ...nextVitals,
  ...nextTs,
  // Opened over plain HTTP by IP (a LAN server), these two APIs are undefined:
  // they exist only in a secure context (HTTPS, localhost), so the feature
  // breaks silently there while it works on the dev machine.
  {
    files: ["src/**/*.{ts,tsx}"],
    ignores: ["src/lib/clipboard.ts", "src/**/*.test.{ts,tsx}"],
    rules: {
      "no-restricted-properties": [
        "error",
        {
          object: "crypto",
          property: "randomUUID",
          message: "Chỉ có trên HTTPS/localhost; dùng randomId() của @/lib/random-id.",
        },
        {
          object: "navigator",
          property: "clipboard",
          message: "Chỉ có trên HTTPS/localhost; dùng copyText() của @/lib/clipboard.",
        },
      ],
    },
  },
  // Override default ignores of eslint-config-next.
  globalIgnores([
    // Default ignores of eslint-config-next:
    ".next/**",
    "out/**",
    "build/**",
    "next-env.d.ts",
    // Generated from the FastAPI OpenAPI document (pnpm generate:api).
    "src/generated/**",
  ]),
]);

export default eslintConfig;
