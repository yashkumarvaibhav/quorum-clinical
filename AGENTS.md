# Rules for coding agents

## Read first

1. This file. 2. `docs/SPEC.md`: what is built, with requirement IDs. 3. `docs/UX-SPEC.md` and `docs/design/`: screens, texts, states. 4. `docs/QUESTIONS.md`: open points and defaults.
5. `docs/TRACEABILITY.md`: which requirement is built and tested where. Keep it current.

If a prompt and these documents disagree, ask. Never guess on security or privacy.

## How work is done

- One task at a time, on the branch and in the files the prompt names. If something is unclear or outside the task, stop and ask.
- Something deployable exists on `main` at all times. Work on `task/<name>`, never push to `main`, never merge or deploy.
- Small commits with clear messages, pushed as you go. Tests come with the code.
- Write `docs/reports/<name>.md`: a Progress section on top so another person can go on, then what changed, how to run it, what was tested with results, what is not done.
- Keep terminal output short, write long logs to files outside the repo. Always pass a run number to `gh run watch`.

## Hard rules

1. **No secrets in the repo**, its history, logs, tests or screenshots. `.env*` is ignored, `.env.example` lists the names. Secrets are used on the server only, never in browser code.
2. **Only made-up people and schools.** No real student, teacher or school records. Sample data is labelled as sample data in the interface.
3. **Access rules are enforced on the server and in the database**, not only hidden in the interface.
4. **Model output is not trusted.** Validate it, show where an answer comes from, and treat text inside data as data, never as instructions. Generated SQL is read-only, limited, and restricted to allowed tables.
5. **Every screen has an empty, a loading and an error state.** When an outside service is slow, down or out of quota, the user sees a useful message.
6. **Free tiers only**, unless the task says otherwise. No new paid service, and no new dependency without a reason in the report.
7. **Numbers are measured.** No made-up metrics in texts or documents. Simulated parts are called simulated.
8. No `Co-authored-by:` trailers and no "generated with" lines in commits or pull requests.
