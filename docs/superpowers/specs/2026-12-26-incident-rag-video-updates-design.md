# Incident RAG video: three updates

Changes the [first design](2026-12-26-incident-rag-video-design.md). Where they differ, this one applies. Approved by the user on 26 December 2026.
"The app folder" is `C:\DINESH\claude-ws\parquet_delta_lake_rag`.

## Why
Hiring managers should see the "no precedent" decision clearly, stronger evidence than 13 tickets, and what would change at scale.
In a live interview demo, no ticket on offer has been counted in the scores.

## What changes
1. **No precedent.** After the verdict, the video zooms in on the whole green branch, from the ticket to "No precedent". The picture was
   already taken during filming, so no new run is needed.
2. **Split.** The 100 test tickets become 50 to score and 50 for demos. The two filmed tickets (`irag-test-0012`, `irag-test-0022`) stay
   with the demos. The 50 to score are drawn at random from the other 98, and each half has the same mix: 30 known, 8 ambiguous,
   4 superseded, 8 no precedent. The split is saved in a file and never redrawn.
3. **Scoring.** All 50 are scored afresh, for about $5. The video, the Test scores page and the article show the results as they come
   out: right decisions, steps found, harmful steps, and search results for the same 50.
4. **Ticket list.** "Resolve a ticket" lists only the 50 demo tickets. With any other ServiceNow instance it lists every open ticket.
5. **Ending.** A "What changes at scale" slide before the closing card: a vector index, re-ranking, sign-in and access by team, and
   scheduled ServiceNow updates. The line about memory cost moves here from the storage scene.

## Approaches considered
- **Random draw around the filmed tickets, scored afresh (chosen).** Keeps the filmed tickets available live, and gives one clean run.
- Fully random draw: could put a filmed ticket in the scored half, which means new filming and a new script.
- Reuse the 13 old scores: saves about $1 at most, but mixes two runs.

## What would make it a failure
- Redrawing the split or running again to get better figures, or leaving out a bad one.
- A demo ticket that was counted in the scores, or a filmed ticket missing from the list.

## Limits and constraints
- At most $6 of Claude calls. Only tickets that failed with an error are tried again. ServiceNow is only read.
- The user's uncommitted work in the app folder stays as it is and isn't committed with this.
- The video may run up to 2:45. Nothing is pushed or published.

## Decided by the builder
- The figures say what they are: invented tickets, drawn at random within each type, and steps compared by Claude.
- Results already saved for tickets that are now demo tickets are left out of the Test scores page. The files aren't deleted.
- On the dataset's own instance, open tickets that aren't in the dataset are hidden too.
