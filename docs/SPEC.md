# Terminal interface

Each UTF-8 line contains one JSON command and produces one JSON response with `line` and `ok`. Frames are limited to 4 MiB including the newline. Identifiers have 1–48 letters, digits or `._-`, starting with a letter or digit. Nominal readings and signed uncertainty coefficients accept JSON integers, exact decimal strings and rational strings within ±10^18. Numerator and denominator components have up to 19 digits. Tolerance is nonnegative.

A calibration position is a real physical slot. `standard` registers the initial calibration in a slot, `alias` gives that slot an additional display name, and `replace` places a new actual standard there. Readings belong to the physical calibration they used at the time. Each source describes a possible signed variation within its own bounds. A certificate can be issued only if the entire supported difference lies inside `[-limit, limit]`.

| Operation | Fields besides `op` | Result |
| --- | --- | --- |
| `standard` | `label`, `slot` | Registers the initial calibration. |
| `alias` | `label`, `new` | Registers an additional name for the same physical slot. |
| `replace` | `standard` | Replaces the actual calibration and advances its installation number. |
| `fixtures` | none | Lists the current positions and names. |
| `measure` | `sources` | `id` | Counts and identifies the recorded physical and opaque uncertainty sources. |
| `reading`, `standard`, `nominal`, `coefficient` | Records an actual calibrated measurement. |
| `bulk` | `rows` | Records 1–16,000 actual measurements atomically. A row is `[reading, standard, nominal, coefficient]`. |
| `derive` | `sources` | `id` | Counts and identifies the recorded physical and opaque uncertainty sources. |
| `reading`, `left`, `right` | Records the signed difference of two existing readings. |
| `preview` | `adoption` | `id` | Reads a ticket's archived physical installation, if any. |
| `ticket`, `reading`, `options`, `nominal`, `coefficient`, `wants`, optional `preferred` | Records a measurement proposal. `options` has 2–16 names. Each of up to 32 distinct requests is `[label, reference, limit]`. |
| `adopt` | `adoption` | `id` | Reads a ticket's archived physical installation, if any. |
| `ticket` | Installs one calibration at the bench and records the actual reading and supported comparisons. |
| `sources` | `id` | Counts and identifies the recorded physical and opaque uncertainty sources. |
| `reading` | `id` | Reads an archived capture or derived measurement. |
| `adoption` | `id` | Reads a ticket's archived physical installation, if any. |
| `ticket` | `id` | Reads the original preview. |
| `certify` | `label`, `left`, `right`, `limit` | Checks a real pair and records an eligible certificate. |
| `read` | `label` | Reads an actually issued certificate. |
| `explain` | `left`, `right`, `limit` | Shows which actual calibration effects cancel, combine or lack recorded provenance. |
| `audit` | `label` | Recalculates an issued certificate against the original archived data. |
| `catalog` | `family`, `after`, `limit` | Returns up to 40 IDs from `reading`, `report`, `ticket` or `adoption`; begin with the empty cursor. |
| `limits` | none | Lists supported frame, batch, option and derivation capacities. |
| `status` | none | Reads archive counts, installed fixture generations and input limits in one response. |
| `inventory` | none | Counts saved entities. |

A difference can hold up to 128 distinct uncertainty sources and a derivation can use up to 128 sequential generations. The reduced numerator and denominator of every derived value, coefficient and reported endpoint each fit in 9,600 bits. An exact computation beyond this archive capacity returns an invalid result and leaves state unchanged. Before adopting a ticket, current supported comparisons determine which installed calibration serves the most requests. If several choices serve the same number, a legal preference may decide the result. A ticket which supports no current comparisons does not produce a capture. An adopted ticket can be replayed after reopening the archive. Issued certificate labels refer permanently to the signed reading pair and limit.

An imported or earlier archived scalar summary supplies a known half-width with independent provenance for that saved reading. It can still support conservative certificates. Its half-width cannot establish that an error is shared with another archived reading.
