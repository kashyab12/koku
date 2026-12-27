2026-12-27. Freeze before fixture execution. Two independent disconnected
ARM64 guest boots, each normal, normal, disconnect in that order. Six
fresh profiles. Count every slot including refusal, missing, timeout,
unreached and unknown. No replacement, retry or continuation. Normal
requires three distinct edits and Saves and a fresh clean reopen.
Disconnect requires second Save invocation, killed client, unknown ledger,
undeliverable reply and no replay. Check full four-image bytes and sibling
event history at each checkpoint. On refusal stop and separately authorize
a single read of the pinned pair and both disk files against the previous
history. Unexpected state stays a failure. Diagnostic predicates alone
cannot establish historical cause. No change to grant policy or deadlines.
