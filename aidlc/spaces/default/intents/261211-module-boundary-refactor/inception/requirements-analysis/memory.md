<!-- INVARIANT: examples are single-line HTML comments so a fresh template parses to total=0 (MEMORY_EMPTY). Do NOT un-comment or split across lines. t100 guards this. -->
> This file is kept up to date automatically while the stage runs.

## Interpretations
<!-- example: 2026-05-29T10:14:32Z — chose REST over GraphQL; the consuming team only needs CRUD, revisit if subscriptions land -->
- 2026-12-11T08:45:00Z — the person asked for my recommendation on Q1-Q4 and then confirmed all four (A, A, A, A); I treated it as their answer after confirmation, not as leaving the choice to me.
- 2026-12-11T08:45:00Z — moving the download route (Q1 A) would change its OpenAPI tag and generated client unless tags and operationId are kept; I added FR1.4 and NFR2 to keep the contract unchanged.

## Deviations
<!-- example: 2026-05-29T10:14:32Z — skipped the optional caching layer the stage prose suggested; the dataset is small enough that it adds risk -->

## Tradeoffs
<!-- example: 2026-05-29T10:14:32Z — picked TDD over BDD this run; the team is unit-first and the domain is well-understood -->
- 2026-12-11T08:45:00Z — Q3 A moves Principal out of the wiring file but common/dependencies still imports auth and workspaces services; recorded as an official composition-layer exception (FR3.3) rather than pretending the edge disappears.

## Open questions
<!-- example: 2026-05-29T10:14:32Z — confirm the retention window with compliance before the next stage hardens the schema -->
- 2026-12-11T08:45:00Z — my recommendation text for Q4 said 5 frontend lines need fixing; the correct count is 6 (7 bypass lines minus the allowed `@/features/auth/server`). Requirements use 6 (FR5.2).
- 2026-12-11T08:45:00Z — this refactor plan still carries deployment-pipeline and deployment-execution stages; the person may want them skipped.
