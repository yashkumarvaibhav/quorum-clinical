# Date shifting

## Progress

Traced the file checks, load receipts and public update. The CSV recount and the stored cohort already verify the same membership. The public update repeats the release decision after it copies the latest visitor history.

## Changes

The first Bonus card moves an invented patient’s two dates together. The landing page names the demo host and credits the supplied data to MITRE under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

The loader checks each retained date against its source and each stored age against the age on the original day. A mismatch stops publication. Each load links the CSV answer to the final database release. Load history shows aggregates only and withholds both answers together. Older loads without a check stay unverified.

The question stays in place with an animated Thinking indicator. Reduced motion leaves the indicator still. No counting, release or AI logic changed. No new dependency.

## Run

From the server checkout on main, use the same private folder as before.

```sh
./server/quorum update --data /private/path/to/folder
```

Refresh the page. Use the arrow keys on Date shifting, then open Data manager → Load history.

## Checks

| Folder | Patients shifted | Files with dates | Ages changed | Original answer | Shifted answer |
|---|---:|---:|---:|---:|---:|
| Supplied synthetic data | 3,539 | 4 | 0 | 66 | 66 |
| Generated test folder | 54 | 4 | 0 | 40 | 40 |

The supplied load checked 1,886,244 event ages. Only patients with at least one shifted date count toward the total. Missing dates stay missing.

Focused tests passed for altered dates and ages, empty files, replay, disabled shifting, withheld answers and staged replacement. Connected browser tests passed at 360, 390, 768, 1440 and 1920 pixels, including keyboard input, delayed planning, clarification and reduced motion. Both CLI modes passed on generated files.

## Remaining work

The server has not been updated. A code-only update cannot reconstruct earlier checks. Run the command above to record a new load.
