# Quorum web demo

See the [role workspaces report](workspaces.md) for the subsequent manager, officer and admin workflows, updated gallery and test coverage. The results below describe the earlier build.

## Progress

Read the brief, exploration notes, open questions and coverage map. Ran the original interface and reproduced a disclosure with two arrow presses. The slider calculated each result while moving. Both answers cleared the minimum, but subtraction exposed a very small group. The new demo makes the decision before an answer leaves the local server.

The report and coverage map live here to keep this work in `web/` and `docs/design/`. The data pipeline is separate. Nothing was deployed.

## Changes

### Release decisions

The demo generates 6,400 fictional histories with a fixed seed. It uses one age at first exposure and sample HbA1c values before, on and after that day. One extra test with an unknown unit per 40 histories exercises the exclusion rule. The result page reports the sample-wide total held out of comparisons. This fixture cannot establish the answer for the supplied files.

The three hero questions run through the same release check when the local server starts. Their safe outputs are bundled for immediate display. The standard 5.7% answer is consequently already public, even for a direct visit to sign-in. The slider waits for pointer or key release. Its fixed lock stencil carries no information about group size. The researcher view and the slider both send a typed plan to the local count endpoint. No question text, patient records or arbitrary SQL cross that boundary.

1. Validate the plan. Run a single bounded, read-only SQLite query that counts distinct sample people.
2. Independently walk the original generated histories. Stop if the totals disagree. The landing page can deliberately perturb this second count for the public example.
3. Withhold counts below ten, including zero. For each prior release, count people who belong to exactly one of the two groups. Refuse a change of one through nine people. For nested groups this is exactly the difference between counts. Repeating an unchanged group is allowed.
4. Make the check and record the release synchronously in one server process. Reset, navigation, sign-out, reloads and other tabs do not clear the release list. A refusal contains only its status. No candidate count, breakdown, SQL, reason code or difference is returned. A successful answer includes the actual query, second total and held-test count.

The landing page retains the original blue `#0049FF`, gold `#FFC45A`, local DM Sans font and dotted artwork. Static particles draw in batches on initial load. Reduced motion paints the settled field immediately. The row strip is an invented illustration of name removal and hospital-scoped linkage. The four role screens are sample views. The command runs the separate pipeline.

The unit comparison uses [measured panel evidence](../exploration.md#units-and-suspect-values) from the supplied synthetic data, credited to MITRE under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Two flagged measurements in each of 12,773 panels account for 25,546 results. The median absolute gap between total protein and the sum of albumin and globulin drops from 65.28 to 0.67 g/dL under the proposed label swap. The comparison supports review. It cannot establish a correction for any individual test.

| Area | Source under web/ | Verification under web/tests |
| --- | --- | --- |
| Independent calculations, typed plans, membership checks and opaque refusals | server/sample.ts, vite.config.ts, src/sample.ts | demo.test.mjs, browser.mjs |
| Sample questions, slider, proof of disagreement, row strip, units, roles and command | src/Landing.tsx, src/Threshold.tsx, src/Story.tsx, src/RoleScreen.tsx | browser.mjs |
| Interactive cloud, keyboard rotation and reduced motion | src/Cloud.tsx | motion.mjs, browser.mjs |
| High HbA1c clarification, editable plans, result evidence, history and retries | src/demo.ts, src/Workspace.tsx, src/PlanFields.tsx, src/shared.tsx | demo.test.mjs, browser.mjs, accessibility.mjs |

### Dependencies and licensing

The sample database uses the built-in Node SQLite module. No new package is needed. React and React DOM provide the component and session model. TypeScript with React types checks plan and result shapes. Vite and its React plugin build the app. DM Sans is bundled through Fontsource to avoid font requests to third parties. Lucide supplies interface icons. Playwright exercises the flows and captures screenshots. Lighthouse measures mobile performance and accessibility. Puppeteer Core maintains the in-memory session for Lighthouse snapshots. Testing tools stay out of the browser bundle.

Checked the installed package licences. React, React DOM, Scheduler, Vite, the React plugin and React types use MIT. DM Sans uses OFL 1.1 and Lucide includes ISC and MIT terms. TypeScript, Playwright, Puppeteer Core and Lighthouse use Apache 2.0. [Distributed notices](../../web/public/third-party-notices.txt) accompany the build.

## Run locally

Use Node 24 and installed Chrome. Start the Vite dev or preview server so the count endpoint is available. Serving only the static build leaves interactive requests offline. From the repository root run the following.

```sh
cd web
npm ci
npm run dev
```

For production checks, run the following in web/.

```sh
npm test
npm run build
npm run preview -- --port 4198 --strictPort
```

In another terminal in web/, with the preview running, use the following commands. Capture replaces the matching screenshot files.

```sh
npm run test:browser
npm run capture
npm run audit:workspace
npx lighthouse http://localhost:4198/ --chrome-flags="--headless" --only-categories=performance,accessibility --output=json --output-path=/tmp/quorum-home.json
npx lighthouse 'http://localhost:4198/#signin' --chrome-flags="--headless" --only-categories=performance,accessibility --output=json --output-path=/tmp/quorum-signin.json
```

Try 5.8% in the privacy section, then reset and try the same edit on the first researcher example. Reopen both decisions from Earlier questions. For a clarification, ask “How many have a high HbA1c?” and select a sample threshold. Review the plan before running it.

To rehearse failures, start at `/?simulate=result-error#signin` and repeat the flow. Other screen names are `signin`, `ask`, `plan` and `history`. Other states are `loading` and `empty`. The landing page also handles a failed count and a failed clipboard request.

## Test results

- Type checking and the production build passed. Eight Node tests covered the brief, comparator and time semantics, input rejection, distinct membership, opposite query orders, the ten-person boundary and disagreement.
- Playwright exercised 390, 1280 and 1920 px with reduced motion. Checks covered a drag without intermediate requests, keyboard release, the refusal payload and DOM, identical lock geometry for different refusals, edited and typed questions, history, sign-out, retries and role previews. A separate motion test checked gathering, dispersal and rotation. A touch tap at 390 px also produced the refusal.
- The original [gallery](index.html) had seven JPEG sections. Each caption gives the viewport width. Capture uses reduced motion.
- [Lighthouse 13.9.1 results](lighthouse.json) came from mobile simulation in headless Chrome on the local production build. The first landing and sign-in runs during parallel browser testing scored 88 and 86 for performance. After splitting the initial drawing work and running audits independently, the landing page scored 93 and then 99. Performance depends on host load. No physical phone was tested.

| Screen | Final performance | Accessibility |
| --- | ---: | ---: |
| Landing | 99 | 100 |
| Sign-in | 100 | 100 |
| Ask, plan, count, refusal and history | In-session accessibility snapshots only | 100 each |

## Remaining work

- This local sample checks pairs. Several releases together, overlapping datasets or information inferred from a refusal can still reveal sensitive facts. The list resets when the server restarts. A real service needs durable coordinated decisions across users, processes and snapshots, with review of combinations before any release.
- Researchers use the local sample endpoint. Other roles use separate [interactive samples](workspaces.md). Authentication, database permissions and hospital isolation are outside this web demo. Never connect the sample server to patient data.
- The offline language interpreter handles a limited vocabulary. The high HbA1c choices are illustrative limits. Review the plan and its timing before counting.
