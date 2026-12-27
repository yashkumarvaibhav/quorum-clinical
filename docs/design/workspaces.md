# Quorum role workspaces

## Progress

Read the brief, coverage and decision records. Ran the existing demo in Chrome and tried all four roles. A reviewer could see a decision but had to leave the screen to look for its basis. The first priority is to keep evidence and the selected work together. All changes and coverage notes for this step stay under web/ and docs/design/.

## Changes and coverage

The [gallery](index.html) shows the sample workspaces. Start at Sign in. The role picker is a demo. All the new records, role grants, decision reasons and row-position generation live in [operations/sample.ts](../../web/src/operations/sample.ts). No dependency was added.

- **Data manager** — Choose a dated load and one of the four files. The selected file stays selected when the load changes. Each outcome total comes from the row groups. Open a rule's row count to page through fictional logical positions, with the header excluded. On narrow screens selecting a file moves focus to the report. Bad inputs links to the matching file for row errors and explains a failed load separately.
- **Unit review** — The two changes apply only to the flagged pairs in the indicated load. The [measured evidence](../exploration.md#units-and-suspect-values) comes from the supplied synthetic data, credited to MITRE under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The historical reports, file positions and approval are simulated. Approval does not rewrite those reports, the original values or researcher counts.
- **Privacy officer** — Filter by outcome and requester, or search the questions and reasons. A close refusal includes the earlier request even under a refusals-only filter. A named-person entry is redacted. The officer fixture has no candidate totals, SQL, membership lists or patient identifiers. Its fictional audit history is independent of the live researcher sample and the separate engine.
- **Admin** — Search the directory and preview the grants for a role before inviting or changing access. Use a fictional address at example.org, example.com, example.net or a .test domain. Duplicate checks ignore case. Active members can be blocked and restored with confirmation. The demo operator cannot change their own access. No invitation leaves the browser.
- **Researcher and landing** — Removed an artificial navigation delay. The sample cards use the same full questions as the researcher. The address aligns with its label, the evidence explains manager approval, the closing headline caps at 72 px and Sign in remains visible at 360 px. Common individual lookups receive a named-person refusal before plan review. This is a limited phrase recognizer. Unsupported text still stops locally. Only a structured plan can go to the count endpoint.

| Work | Source in web/src | Tests in web/tests |
| --- | --- | --- |
| Sample records, coverage of every position, safe decision fields | operations/sample.ts | operations.test.mjs |
| Route selection, screen states, keyboard dialogs | Workspace.tsx, operations/Operations.tsx, operations/common.tsx | operations.mjs, accessibility.mjs |
| Reconciliation, rule paging, evidence, bad inputs | operations/Manager.tsx | operations.mjs |
| Decision context and filtering | operations/Officer.tsx | operations.mjs |
| Invitations, permissions, role and status changes | operations/Admin.tsx | operations.mjs |
| Landing, refusal and navigation regressions | Landing.tsx, Story.tsx, demo.ts, Workspace.tsx | browser.mjs, operations.test.mjs, motion.mjs |

## Run locally

Use Node 24 and Chrome. From the repository root run the following.

```sh
cd web
npm ci
npm run dev
```

For a production check, use the following commands in web/.

```sh
npm test
npm run build
npm run preview -- --port 4198 --strictPort
```

In another terminal in web/, run the following. Set DEMO_URL to the preview origin including the trailing slash if using another port.

```sh
npm run test:browser
npm run audit:workspace
```

Use `npm run capture` to replace the gallery screenshots. Setting `CAPTURE_SCREENS=1` on the full browser suite captures them in the same pass.

Open `/?simulate=loads-error#signin` and choose Data manager to try recovery. Replace loads with units, inputs, decisions, members or permissions and navigate to that screen in the corresponding role. Replace error with empty or loading to try the other states. For the home screen use `/?simulate=landing-empty`. The sign-in and researcher simulations remain as described in [the original report](report.md).

## Test results

- Node 24 passed all 12 tests. TypeScript and the Vite production build passed.
- Playwright in Chrome passed the landing and researcher paths at 360, 390, 1280 and 1920 px. Checks include the address text position, complete first question, closing headline size, approval copy and a named lookup that makes no count request.
- The new keyboard workflows passed at 360, 700, 768, 1024, 1280 and 1920 px with reduced motion. Tests include dialog dismissal and focus restoration, the last partial row page, approval cancellation and confirmation, comparison context, invitation validation, role changes, blocking and restoring access. At 360 px all six new screens and the landing page exercised empty, loading and error recovery. The separate animation test passed.
- Lighthouse mobile accessibility snapshots scored 100 on the five researcher screens and all six new role screens. An initial file button label mismatch was fixed by sharing the visible outcome text with assistive technology. The 360 px pass also exposed a hidden Sign in link. The decorative arrow now gives up that space. The final run used a stable local preview after rebuilding during one earlier run briefly interrupted a navigation.
- Reviewed Chrome screenshots at 360 and 1280 px and refreshed the gallery. No physical device or screen reader was tested.

## Remaining work

These screens are local simulations. Signing out, leaving the workspace or reloading clears the sample edits. The role picker provides no authentication or security boundary. The API integration must enforce role and hospital scope on the server and in the database, return only authorized fields, page through sanitized row positions and decisions, and record approvals and access changes durably. Never send a refused total or unredacted question text to the officer client. The pairwise disclosure limits in the original report still apply.
