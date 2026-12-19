# Code boundaries

The command entry point connects the reader, validation, round logic, report
and file storage. The approved document reader owns Markdown and approval
stamps. Validation owns the check file contract. Round logic owns point
matching, carry-over and the rule that release identity evidence belongs to the
current round. The report formats a validated check. Storage owns
project paths, reads and writes. On read it recognizes the former settings
check name and keeps the original bytes for archives and comparisons.
The checker supplies judgments and evidence.

Test code invokes the command from outside these modules. The basic-check
asset supplies the checks, and the reference gives the checker ways to try them.
