# Release identity

Use the delivery channel to identify each tested copy. Keep its actual
identity and passing test reference in the existing release check's reason
so later changes to the referenced record can be detected. Settle the
owner's selected Clean round before fetching the delivered copy. These
instructions use the current tool and record shapes.

Since 0.4.2 the tool holds the verdict at Not clean while this check's round is
older than the project round. It is a verdict gap, not a refusal, so the owner
still gets a report that names what is missing. A merged check counts as tried
in the older of the two checkers' rounds, because both must try it. The report
and the documents work that out from the two contributing files each time, never
from the saved merged row alone: a merge saved before 0.4.2 kept the winning
row's round, and a retry written into the merged file is one checker's word.
The way out is a new round. Other rows keep carrying
forward: only this check is tied to the candidate of the round.
