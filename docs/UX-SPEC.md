# Pages, look and behaviour

Quorum should feel like a product people pay for, on a phone, a laptop and a large screen. This file says what each page is for and how it should feel. Rights are in [SPEC.md](SPEC.md).

## One idea everywhere: dots

A dot is a patient, never a person with a face. Many dots drift. A question pulls the matching ones together. **Ten or more** settle into a shape and turn gold, and the count appears. **Fewer than ten** never settle, they drift apart, and no number is shown. This is the 3D scene of the landing page, the mark, the loading state and the sign of an answer.

## Look

- **Colours**, from the world of dumroo.ai: blue `#325BFF`, strong blue `#0049FF`, gold `#FFC933`, ink `#12142B`, page `#F6F7FC`, white, lines `#E7E9F3`. Green, red and amber only for states. Gold only for an answered quorum and one action per page. No purple, no blue-to-purple gradient.
- **Type:** `Schibsted Grotesk` for everything, `JetBrains Mono` for IDs, codes and SQL. Self-hosted. Not Inter. Landing title 72 px on a laptop, 40 px on a phone, line height 1, letter spacing from -0.05em on the largest to 0 at 18 px. Body 18 px on the landing page, 15 to 16 px in the app.
- **Corners:** squircles (`corner-shape: squircle` with a larger radius, normal `border-radius` where the browser doesn't know it).
- **Space:** steps of 8 px. Equal gaps between equal things. Sections of the landing page 160 px apart on a laptop, 96 px on a phone.
- **Not allowed:** small labels above headings, "scroll to explore", rows of three equal cards with icons, emoji as icons, glass effects, invented customers, quotes or numbers, more than two fonts, a card inside a card.

## Movement

- Everything that moves explains something or answers the user. 150 to 250 ms for controls, up to 700 ms for a change of scene.
- Buttons react to hover and press. Numbers don't count up, a wrong number for half a second is still wrong.
- `prefers-reduced-motion` shows still pictures. Nothing important is only in the movement.
- 3D with three.js, loaded after the text, paused when out of view, about 3,000 dots on a laptop and 900 on a phone, 60 frames per second on a normal laptop.
- Short silent video loops (up to 8 seconds, up to 1.5 MB, with a still picture) show the real app once it exists. The mockup uses its own screens in their place.

## Landing page `/`

Navigation: mark and name, How it works, Privacy, For reviewers, **Sign in**, **Open the demo**.

1. **Opening.** Title on the left: "Count patients. Never expose one." Text: "Quorum turns raw patient files into one private database. Ask in plain words, get a count that was checked twice, or a clear no when the group is too small." Buttons: Open the demo, See a question answered. The dots live behind and beside it. The Ask screen stands below, large, and runs off the right edge.
2. **Try the limit.** A slider for an HbA1c limit, with made-up patients. The dots gather, the count changes, and at some point the group is too small and Quorum refuses. Title: "Move the limit. Watch it say no."
3. **One row, start to finish.** A strip to drag sideways: the raw row with a name, the cleaned row, the row with a made-up ID, the count. What disappears is crossed out before it goes.
4. **Counted twice.** The answer screen, very large. Two calculations run side by side and agree. Then one is changed on purpose, they disagree, and no answer is shown.
5. **Broken on purpose.** Bad inputs pass by in a slow line, each with what Quorum did: converted, set aside, removed, refused. It stops on hover and can be dragged.
6. **Four people, four views.** One large screen that changes with the role. Each has a button that opens the demo in this role.
7. **For reviewers.** The one command, what it does, how long it took when measured, the drawing of the parts, and what Quorum does not protect against.
8. **End.** The dots form a ring of ten. "Ask your first question." Then the footer with the data source and the note that all patients are synthetic.

## Sign-in `/sign-in`

Email and password. Below it, only with demo access: four buttons, one per role, each with one line about what this person does. States: wrong password, wait after too many tries, blocked, invitation used or too old.

## The app `/app`

A workspace, not a page of cards: navigation on the left with only the pages of this role, the content in one column that uses the width for tables, details open at the side. On a phone the navigation is at the bottom. In the demo a slim bar says "You are the Researcher" and switches roles.

| Role | Pages, first one is the start page |
|---|---|
| **Researcher** | **Ask:** question, plan with values to edit, count with its two checks, the SQL. **My questions:** all earlier ones, open again, change, ask again |
| **Data manager** | **Loads:** each load with time, rows and result, start a new one, progress by file. **Load report:** rows in, kept, removed, per rule. **Removed rows:** search by file and rule, details at the side. **Bad-input tests:** run, expected and actual result |
| **Privacy officer** | **Overview:** refusals over time and by reason, what needs a look. **Question log:** who asked what, answered or refused and why. **Limits:** smallest group size with a preview of what changes |
| **Admin** | **People:** invite, role, block, last sign-in. **AI services:** order by dragging, on or off, use, cost against the limit, last error. **System:** version, database, last load, checks |
| Everyone | **Account:** name, password, sessions |

**Every page has:** filled, empty, loading, error, and "you don't have this right". Ask also has: one question back, refused (a person, fewer than 10, too close to an earlier answer), no AI service available.

**Words:** short, calm, exact. A refusal says what, why and what to ask instead. A number that was refused never appears anywhere, also not in examples. The app never says "Oops".

## Sizes

Checked at 360, 390, 768, 1280, 1440 and 1920 px. No sideways scrolling of the page, touch targets at least 44 px, text contrast at least 4.5 to 1, everything reachable by keyboard with a visible focus.
