# Check the company's IT rules and waiting requests

A project can have an approved browser restriction or a pending account
request that the PRD never mentions. Read the optional `docs/it.md` after
the PRD. Skip a missing file. List a file without approval under
“Documents without approval” and take no points from it.

## What counts

Read the English or Arabic headings from the IT document format. Number
top-level items `I1`, `I2` and so on across all these sections, keeping
dated changes with their original item.

- Tools allowed, Browser, Moving files, Servers, Network and firewall
- Database, Login, Certificate and HTTPS, Working from outside the office
- Before go-live, After go-live, Source code and deploy, Docker and containers
- Secrets, Watching the system, Other project needs

“At a glance” repeats answers. “Contact and requests” lists people,
routes and lead times. Neither adds a rule to try against the build.

In “Request tracking”, use the last cell regardless of column count.
Ignore surrounding emphasis or backticks and English letter case. Keep
only `waiting` or `قيد الانتظار`. Number these rows `R1`, `R2` and so on
in table order. Keep each original row intact. Both kinds of point cite
the file and heading and pass the usual secret check.

The other statuses are `received`, `refused`, `تم الاستلام` and `مرفوض`.
One known limit is that any word outside these six also counts as not waiting.

## What can pass

Every waiting request and every unanswered bold question is open.
`TBD:` or `لم يُحسم بعد:` can start an item or the answer after a bold question.
Either form stays open until it has an attached dated `Changed` or
`تغيّر في` line. Decide this from the approved text at command time.
A saved check cannot declare an item resolved.
Only `missing` and `partly` are valid for open items. Either keeps the
verdict Not clean.

The owner's full check includes these points and their evidence. The
client's project document leaves them out of both point tables and the
approved count to keep technical details separate. Every kept change
still counts and retains its description. Show a dash in place of its
IT point number. The technical document keeps the link and approved
wording. Only that linked wording needs translation, never IT proofs.

## Earlier checks

If an older version started the check on a project with an approved IT
document, run `next-round` to read its points. New or amended IT points
start without evidence. Keep evidence for unique unchanged matches and
drop requests that are no longer waiting.
