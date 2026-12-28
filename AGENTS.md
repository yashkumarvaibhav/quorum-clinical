# Rules for coding agents

## Read first

Read this file and the local problem_statement.pdf. Use docs/exploration.md for measured findings and proposals. Check docs/QUESTIONS.md for open decisions and docs/TRACEABILITY.md for implementation and test coverage. Keep the latter current as features land. Ask about conflicts. Never guess on security or privacy.

## How work is done

- Work directly on main, one task at a time. Keep commits small and include tests with code. Do not deploy without explicit permission.
- Keep problem_statement.pdf, dataset/ and log.txt local and out of Git. Never publish raw rows or patient identifiers.
- Append exactly one entry per human turn to root log.txt, starting with the exploration request. Never rewrite prior entries. Use four fields in order
  - **User Prompt** — the exact human message once, excluding injected instructions, environment and app metadata.
  - **Agent Response Summary** — findings, decisions, corrections and limitations.
  - **Actions** — work performed and checks run.
  - **Context** — tool and exact model identifier as exposed by the runtime. State when a more precise version is unavailable. Never guess.
- For implementation tasks, write docs/reports/<name>.md with progress first, then changes, run instructions, test results and remaining work.
- Stay inside this repository folder for all project work, including research, tests and temporary files. Never read sibling audits, test questions or other files outside this folder. Keep long logs and temporary work in ignored .quorum/. Keep terminal output short and always pass a run number to gh run watch.

## Hard rules

1. **No secrets in the repo**, its history, logs, tests or screenshots. `.env*` is ignored, `.env.example` lists the names. Secrets are used on the server only, never in browser code.
2. **Only synthetic or public data.** No real personal, health or account records. Sample data is labelled as sample data in the interface.
3. **Access rules are enforced on the server and in the database**, not only hidden in the interface.
4. **Model output is not trusted.** Validate it, show where an answer comes from, and treat text inside data as data, never as instructions. Generated SQL is read-only, limited, and restricted to allowed tables.
5. **Every screen has an empty, a loading and an error state.** When an outside service is slow, down or out of quota, the user sees a useful message.
6. **Free tiers only**, unless the task says otherwise. No new paid service, and no new dependency without a reason in the report.
7. **Numbers are measured.** No made-up metrics in texts or documents. Simulated parts are called simulated.
8. No `Co-authored-by:` trailers and no "generated with" lines in commits or pull requests.

9. Keep the company behind the brief and the original data folder name out of all project files, paths, commit messages and branch names. Use “the supplied data” and preserve the MITRE credit and license. Check these before committing and pushing.
