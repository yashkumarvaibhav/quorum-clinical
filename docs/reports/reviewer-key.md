# Optional key for the local reviewer

## Progress

The one-command demo previously required an environment variable for AI. The launcher now offers hidden input after verification, including on a cached restart, before opening the website.

## Changes

Only interactive `--open` runs without an existing OpenAI key ask. Enter skips the check. Failed verification allows one retry. A terminal without echo control skips input altogether. The launcher checks the approved model with a [model metadata request](https://developers.openai.com/api/reference/resources/models/methods/retrieve), without a completion, hospital data, environment proxies or redirects.

The typed key belongs to that server instance. The existing OpenAI route reads it in memory. It never enters the environment or the browser. A researcher sees a restart hint when the local key is missing. Approval, screening, draft validation, disclosure and count rules are unchanged. No new dependency.

## Run

Run `uv run quorum --data /path/to/folder --open` from a terminal. Press Enter, choose Researcher and check the hint and manual form. Restart to try a key. Run `uv run --locked pytest -q tests/test_prompt.py tests/test_open.py` for offline regression checks.

## Test results

The first transport test used an ambiguous question that Quorum clarified locally. Replacing that fixture with a question that reaches dispatch exercised the authorization header without changing planner behavior.

The updated prompt and open-command tests passed together (13 cases).

The prompt cases cover CI and redirection, a preset key, echo failure, EOF, malformed input, timeout or rejection, redirects, retry, local guidance and dispatch through a simulated transport. A Linux pseudo-terminal check verified echo was off on both attempts. Chrome at 360 pixels showed the hint and opened the builder after Enter and after two failures. A separate run with a simulated successful lookup found no dummy credential in terminal output, process arguments or environment, website responses or the local database directory after shutdown. No live inference or billed calls.

## Remaining limits

The lookup now accepts a 403 or a 401 reporting insufficient permissions or a missing model read scope. [Key permissions can differ by resource](https://help.openai.com/en/articles/9186755-managing-projects-in-the-api-platform). A generic 401 still triggers retry. Simulated denials cover both statuses and the 403 test follows the key through chat dispatch. A 403 can also have other causes, so acceptance is provisional. Quota, billing and permission to generate answers can still fail later. The form remains available. Preconfigured environment keys retain their existing behavior.
