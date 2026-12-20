# Changelog

## 0.4.4 — 2026-12-21

- The technical document now skips dotted and hyphenated references
  instead of listing part of a setting name. `${NAME-default}` is skipped
  too. `${NAME:-default}` still lists `NAME`.

## 0.4.3 — 2026-12-21

- Clarified where the technical document gets setting names and why
  settings kept in other files can be missing from the list.

## 0.4.2 — 2026-12-19

- checkflow now checks rules and waiting requests from an approved
  `docs/it.md`. Open IT items keep the result Not clean. If an older
  version started the check, run `next-round` to pick up the IT points.
- The secret check now reads common settings files in the project folder
  and directly inside `config`, skipping examples. If a scanned file changes
  while a document is being prepared, publication stops for a retry.
- The check “Settings come from the sources the project documents, and no example holds a real secret”
  now accepts documented settings files, environment variables, command options
  and settings supplied by an operator or platform, alone or together. A project
  that reads only a settings file needs no `.env.example`. Older check files
  with the previous name still work. A check file saved by 0.4.2 contains the new name, so 0.4.1 and earlier versions cannot open it.
- Fix: a new round could keep the release identity result from an earlier round and
  still report Clean. The full check is now Not clean until the check "The copy that
  will go live is the copy that was tested" carries the current round, and the report
  shows that check's round. A check merged from two checkers counts as tried in the
  older of their two rounds. The report and the documents read both checkers' files
  for this, so a merge saved by an earlier version is covered too, and a new merge
  saves the older round. Making the documents from a merged check now needs the
  second check and the first-check archive in place, as the report already did. Proof for client points and the other project checks still carries
  forward. A round 2 or later check that was Clean with an older release identity
  round reports Not clean until the checker tries that check again.
- Fix: a first page chosen while `translate` or `confirm-translation` is running could let
  that command use the new choice without the checks a chosen first page needs. The
  command now stops and asks to be run again.

## 0.4.1 — 2026-11-29

- New README picture: a handover box with a card of three ticks (client points tried, fixes checked again,
  released copy checked). The "Sample pages" caption under it is removed because the
  picture no longer shows sample pages. The skill folder is unchanged from 0.4.0.

## 0.4.0 — 2026-11-24

- Record each delivery target's tested identity and evidence in every check round.
  Independent checkers resolve identity disagreements before merging. After release,
  compare each target with the Clean round the owner chose before delivery.
- A 0.3.x Clean record containing only a link keeps its dated verdict. A later
  check of the delivered copy gives `Could not check` until a fresh round
  records the tested identity for that release.

## 0.3.1 — 2026-11-23

- Show the after-release check in the README picture and in the workflow PDF.

## 0.3.0 — 2026-11-23

- When the owner asks after releasing a project whose check was Clean (including Clean with problems accepted by the owner), check the copy users receive and record the result in `docs/checkflow/after-release.md`.

## 0.2.0 — 2026-11-22

- Place checkflow third in the whole-project workflow, after project-docs approval and the build from approved documents and the plan. Deployment and handover wait for a clean check.

## 0.1.2 — 2026-11-22

- The shared path check now refuses absolute paths outside the project.

## 0.1.1 — 2026-11-22

- Fix the draft Arabic preview, which was refused after choosing a first page. The draft mark now sits in the page label.
- Print messages as UTF-8 on every platform, so Arabic stays readable in captured Windows output.
- Keep fixtures and snapshots in LF with `.gitattributes`.
- Make the tests read files and PDF text as UTF-8.
- Skip two Arabic PDF text tests, with a clear reason, when `pdftotext` is not Poppler.
- Say that the GitHub repository is live.
- Use plain English refusal reasons for Arabic previews and documents so legacy Windows consoles can display them.
- Name an inaccessible output file and explain how to retry.
- Check draft labels on every preview page without a PDF text reader.
- Record the Windows 11 test in the README limits.

## 0.1.0 — 2026-11-22

First release.

- Check approved client points, record changes and cover the ten basic groups.
- Write a full check and preserve finished rounds while opening a new one.
- Include a small sample project and command tests that use only Python's standard library.
- Refine known-secret matching so ordinary project words do not block a check.
- Give the checker clear rules for incomplete proof, checks that apply and security problems.
- Confirm a successful check and date the sample project's delay note.
- Let each user choose a first page, with an optional credit line on the last page.
- Make the client's project document, with its dates, as a PDF and an HTML page.
- Make the technical document, with setting names only and no text from the project's README.
- Add Arabic documents from a translation the owner reads and confirms.
- Let the owner accept an open security problem with a written reason.
- Split a partly covered point into `wrong` and `untried`.
- Try every stated limit, and merge an optional second checker with the worse result winning.
- Add the README guide and its picture.
- The full check tells the owner to read the proofs before trusting Clean.
