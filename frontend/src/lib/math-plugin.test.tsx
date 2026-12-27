// @vitest-environment jsdom
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { render } from "@testing-library/react";
import { Streamdown } from "streamdown";
import { expect, it } from "vitest";

import { mathPlugin } from "@/lib/math-plugin";

it("draws formulas with the class names of the KaTeX stylesheet the app loads", () => {
  // KaTeX renames its classes between versions. When `@streamdown/math` brings
  // a KaTeX of its own, exponents show at full size and fractions overlap.
  const css = readFileSync(createRequire(import.meta.url).resolve("katex/dist/katex.min.css"), "utf8");

  const { container } = render(<Streamdown plugins={{ math: mathPlugin }}>{"$x^2$"}</Streamdown>);

  const base = container.querySelector(".katex-html > *")?.classList[0];
  expect(base).toBeTruthy();
  expect(css).toContain(`.${base}{`);
});
