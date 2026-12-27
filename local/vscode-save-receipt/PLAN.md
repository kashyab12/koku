# Frozen before preparation and dispatch

Base 038306b3743fd952e072fa70230c517ffed208b9, local/vscode-document-save.
Run control, participant, loss in order, once each per completed boot in a fresh
profile with original A/B and the same x edit, decision and permit checks.
Record setup failures and partial boots. Never retry an outstanding save.

* Control expects true, A clean v2 equal to approved bytes in memory and on disk.
* Participant uses onWillSaveTextDocument.waitUntil to append
  "participant-only tail\n" at EOF beyond the first 500 lines. Expect true,
  clean A v3 with this exact suffix on disk and in memory. Reject as divergent.
* Loss drops the client acknowledgment after one invocation. Expect the same
  effects as control, with unknown outcome regardless of observed bytes.

Require one invocation, one manual will-save and one did-save of pinned A.
Expect just two seed edits plus one A change only for participant. No closes.
B stays dirty v2 with its original disk bytes. Require pinned documents and
tabs, active editor and full hashes across two post-dispatch observations.
Check both disk files independently in Python at each checkpoint. Any missing
or conflicting proof precludes verified success. Test missing evidence,
late mutations and duplicate consumption deterministically. No fallback.
