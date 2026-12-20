# Known secret values

Look in the project root and directly inside its `config` folder. Read
`.env`, names beginning with `.env.` and names ending in `.toml`, `.ini`,
`.cfg`, `.json`, `.yaml` or `.yml` (extensions ignore case). Skip files with
`example`, `sample`, `template` or `dist` as a whole name part, ignoring case.
Any non-alphanumeric character, including a dot, hyphen or underscore,
separates parts. This keeps placeholders out of the known values.

The original root `.env` and `.env.local` keep their strict file and UTF-8
checks and have no size limit. They still use simple one-line `NAME=value`
assignments with optional quotes, an optional `export` prefix and an optional
trailing comment. Names use underscore-separated components. The components
that identify secrets are, ignoring case, `PASSWORD`, `PASSWD`, `PASSCODE`,
`SECRET`, `TOKEN`, `CREDENTIAL`, `CREDENTIALS`, `API_KEY`, `PRIVATE_KEY` or
`ACCESS_KEY`.

For other files, skip links and junctions (including a linked `config`),
non-regular or unreadable files, invalid UTF-8 and files over 1 MiB
(1,048,576 bytes). This bounds each extra read. Parse JSON as a whole,
skipping invalid files. Look for nonempty string fields in objects at any
depth, including objects inside arrays. In the other formats, read simple
one-line `key = value` or `key: value` pairs. Indentation and quotes around
either part are optional. A list item can hold one such pair after a dash
and whitespace, as in `- KEY=value`, `- KEY: value` or `- "KEY=value"`.
Single or double quotes can enclose the whole item. Apply the same key and
value rules to the pair. Ignore comment lines and preserve spaces inside
quoted values.

In all these additional files, including JSON, skip a string made up entirely
of a reference or marked placeholder such as `$NAME`, `${NAME}`, `%NAME%` or
`<name>`. This lets approved text refer to a setting by name. Keep the whole
string when it includes other text or a default such as `${NAME:-default}`,
since that text can contain a credential. Never expand references, extract
the default separately or use the process environment.
If a real credential looks exactly like a reference or marked placeholder,
the scan does not learn its value and can miss it in the report.

For these additional files, apply the same component rule to the key alone.
Ignore section, table and parent object names. Treat hyphens and dots like
underscores and also try splitting camel case at capitals. For instance,
`apiKey` becomes `API_KEY` and `dbPassword` becomes `DB_PASSWORD`. Keep both
the original and recognised normalised names for matching in text and JSON.

A distinctive value has at least eight characters and no whitespace. It
either has both a letter and a digit or has a symbol other than a period,
underscore or hyphen. Match it literally, even next to punctuation.

Match every other value in full after its setting name and an `=` or `:`.
The name is case-insensitive and the value is case-sensitive. Quotes and
inline code delimiters can mark the name or value. The name can also be bold.
A bare value after a colon must end the field. An exact named pair in a JSON
object also counts.

Apply this rule to copied approved text, check data and the rendered report.
A refusal in approved text names the file and line. Refusals give no value.
This rule can miss unlabelled short or word-like credentials, unusual names,
deeper folders, other formats and encoded or split values. The additional
readers skip multi-line values and non-string values such as numbers,
booleans, null, lists and tables. The line reader ignores list items without
a pair and does not join `- name: KEY` and `value: …` on separate lines.
A distinctive value that also occurs in ordinary text can still trigger
a refusal. The checker keeps secret values out of every field.

Before publishing a preview, translation, confirmation or document, compare
the settings bytes used for the scan again under the write lock. A file
that changes or disappears stops publication, even if it held no secret.

The owner chose to document this limit on the settings list — the technical
document takes names only from `NAME=` assignments (optional `export`) in
the root `.env.example`, `.env` and `.env.local` files and from approved TRD
and Security sections, and the wider secret scan adds none. On each content
line under `##`, checkflow takes the first `NAME =` or `NAME:` that matches
the `SETTING` pattern (a colon requires an uppercase or already collected
name) and searches only the text before it, or the whole line if none
qualifies, for `$NAME` or `${NAME}` (each brace optional) and whole words
matching `[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+`. Here `NAME` matches
`[A-Za-z_][A-Za-z0-9_]*`.

A dot or hyphen between two name characters (`[A-Za-z0-9_]`) joins the
parts of a longer name. The list skips every part, including an uppercase
word on either side. This also skips `${NAME-default}`, while
`${NAME:-default}` and the other colon forms still give `NAME`. A final
period in a sentence leaves the name intact. A name used separately can
still appear in the list. Skipped matches still count for assignment
detection and secret checks.
Names with a dot or hyphen, such as `server.port` or `api-key`, are
never listed, whatever the source.

## Document preparation

Before drawing the project or technical document, checkflow checks the text
selected from the approved documents and document records. It checks for
literal credentials in authorization and bearer headers,
addresses with a user and password, attached `-p` options, settings assignments,
and options named for credentials. A refusal identifies the source file and
line. Its message omits the credential. Runtime references and marked
placeholders can still appear in examples. Settings files supply names only.

The check may miss an unlabelled credential, a credential with an unfamiliar
label or option, or one encoded, assembled from separate fields, or stored in
an image or embedded in font data. An ordinary value that resembles a credential
may trigger a refusal.

README.md is handed over as supplied. It is outside the approved document
sources, and a literal credential in a command can look like an ordinary word
or path. To prevent those values from reaching the generated documents or
translation records, section 4 uses the approved Handover's “Running it”
text and adds a fixed, localized reference when README.md exists. The checker
records the location of any credential it finds in README.md under “No
password, key or token is written in the code”.
