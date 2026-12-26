# Incident RAG video: one ticket, opened up

## Why
A video for prospective hiring managers about Incident RAG, a RAG and agent app that resolves support tickets from past incidents.
It must cover the technical side as well as the demo: the RAG design, Parquet and Delta Lake, and the choices made. Its job is to show
engineering judgement: a real problem, choices with their costs, and evidence.

The app is in `C:\DINESH\claude-ws\parquet_delta_lake_rag`, called "the app folder" below. Its Streamlit part is in `app/`.

## Goals
- A viewer sees a result in the first 25 seconds. The technical "why" comes after it.
- 2 to 2½ minutes. The draft script below measured 2:08 with the Heart voice and blank pictures.
- Four or five decisions, each shown where the ticket meets it. The article covers the rest.
- The graph's execution path is shown for the filmed ticket, complete and readable, using the app's own flowchart. The user named this as
  important.
- Someone who doesn't write code can follow the story. An engineer finds nothing wrong in it.

## Not included
- The Load data, Table history, Settings and Test scores pages, and the choices that the script leaves out.
- Changes to the incident app or to the ss2vid library. Music, a mouse pointer, or screen recording: ss2vid uses still images.

## What would make it a failure
- It feels like a slide deck, or like a page-by-page tour.
- It claims more than the app does, or hides that the incidents are invented and the scored sample is small.

## Approaches considered
1. **One ticket, opened up (chosen by the user).** Easy to follow, and every technical point has a reason to be there. Only four or five
   decisions fit, and it needs new slides.
2. Demo first, then architecture, 3 to 4 minutes. Covers all eight decisions, but the second half would be a slide deck that repeats
   the article.
3. Two videos, one for recruiters and one technical. Each fits its audience better, for twice the work.

## Script

| # | Picture | Narration | Effect |
|---|---|---|---|
| 1 | Title card: Incident RAG, "Past incidents, turned into fixes you can trace" | Support teams fix the same failures again and again. Incident RAG finds the fix that's already written down. | |
| 2 | `01-ticket`: Resolve a ticket, INC0010413 open | Here's a new ticket. Payments in Portugal are slow, and database connections are timing out. | zoom, highlight the description |
| 3 | `02-result`: its resolution | The app recognises a known problem, and gives the permanent fix. | highlight the verdict and the "Permanent fix" badge |
| | | Every step cites the past incidents it came from. | zoom, highlight the steps |
| | | It even names the old workaround that this fix replaces. | zoom, highlight the "Replaces" line |
| 4 | `03-storage`: slide | So how does it work? Every ServiceNow export is kept as a Parquet file: compact, typed, and never changed. | highlight bronze |
| | | Clean records go into a Delta Lake table. That brings safe updates and version history, without running Spark. | highlight silver |
| | | The search vectors live in Delta Lake too, so there's no separate vector database to keep in sync. | highlight gold |
| | | The cost is memory. At around a million chunks, it would need a vector index. | highlight the cost note |
| 5 | `04-search`: slide | Search works in two ways. Vectors match the meaning, using a small model that runs locally. | highlight the meaning side |
| | | Keywords match exact text, like this error message. Then the two rankings are merged. | highlight the keyword side and the merge |
| 6 | `05-path`: "How this answer was reached" for the same ticket | This is the path the ticket took. Claude handles only two of the five steps: diagnosing the cause, and writing the fix. | highlight the flowchart |
| | | In between, code looks for newer fixes, because an old workaround can look like the best match. | zoom, highlight "Newer fixes" |
| | | Finally, code checks that every step cites a real record, and that no version or error code was made up. | zoom, highlight "Check" |
| | | If the check fails, Claude gets one chance to correct its answer. | zoom, highlight the way back to "Write steps" |
| 7 | `06-agent`: Ask the analyst, with an answered question | Open questions go to an agent instead. It chooses its own route, using four read-only tools. | highlight the question and answer |
| | | Tickets get a fixed workflow, because someone may act on the answer. | none |
| 8 | `07-no-precedent`: the result for INC0010423 | This ticket has no precedent. So the app gives no steps, because a wrong fix costs more than none. | zoom, highlight the verdict |
| 9 | `08-evidence`: slide | Does it work? On invented test tickets, search put a relevant incident in the top five for 83 out of 84. | highlight the first figure |
| | | All 13 tickets scored so far got the right decision. That's a small sample, and 87 more are waiting. | highlight the second figure |
| 10 | Title card: Incident RAG, "Dinesh Velhal · github.com/dineshvelhal/incident-rag" | The code, and the reasoning behind each choice, are on GitHub. | |

Ten scenes, eight pictures, 21 narrated steps including both cards. Words may change slightly to fit what is filmed. Claims may not grow.

## The tickets
Both are invented test tickets that were scored earlier with the right decision.
- **INC0010413** (`irag-test-0012`): slow payment authorisation in Portugal, connection pool timeouts. The saved answer is one known
  cause and a permanent fix, replacing pod restarts and a larger pool. Its text holds an exact error message, which scene 5 uses:
  "HikariPool-1 - Connection is not available, request timed out after 30000ms".
- **INC0010423** (`irag-test-0022`): customers in Switzerland charged 100 times too much in yen. The right answer is "no precedent".

Claude's wording differs each time. If a new run doesn't support the script (for example, no "Replaces" line), run it again, up to three
times. If it still doesn't, change the script. Never edit what the app shows.

The question in scene 7 is the app's own sample question about which configuration items have the most incidents and how long they take
to resolve.

## Slides
Three slides, 3840 x 2160, drawn as web pages in the app's light colours (teal `#0F766E`, tint `#E3F4F1`, orange `#F97316`, text `#14272B`)
and fonts (Plus Jakarta Sans, Inter), and captured by the same script as the screenshots. Few words and large text, with the bottom sixth
empty for subtitles.

- **Storage:** left to right, ServiceNow export → Bronze (Parquet, every export, never changed) → Silver (Delta Lake, one current row
  per incident) → Gold (Delta Lake, text chunks and vectors). Below it, one cost note: "Held in memory. Around a million chunks, add a
  vector index."
- **Search:** the ticket's text on the left. Two lanes, "Meaning: vectors, MiniLM, on this computer" and "Exact words: BM25", with the error
  message in the second. Both lead to one merged list.
- **Evidence:** "83 of 84" and "13 of 13", each with one line on what it means (the 84 are the test tickets that have a precedent), and "Invented incidents. 13 of 100 test tickets scored so far."

The figures and the choices come from the app's article (`docs/index.html` in the app folder). If that changes before filming, use its new figures.

## Filming
- 1920 x 1080 window at 2x scaling, light mode, by script, using a browser already installed. The tools stay out of both projects.
- The app runs from its own folder with its own `.env`, against its own data (400 incidents, 895 chunks). Nothing in the app folder is edited.
- It needs the ServiceNow developer instance awake, and it reads from it only. If it is asleep, the user has to wake it.
- It makes paid Claude calls: about 10 US cents a ticket, and well under $2 in total, including repeats.
- The flowchart is tall. If it doesn't fit one window readably, split scene 6 over two pictures.

## Where it goes
`examples/incident-rag/` in this repository: `demo.yaml`, the pictures, the logo (from the app's `logo_icon.svg`, bottom right) and
a `slides/` folder with the slide sources. It then also appears in the demo app's project list. Git ignores this folder by the existing
rule, so the project stays on this computer.

## Decided by the builder, for the user to check
- Narration avoids "I", because the voice is synthetic. The user's name is on the closing card instead.
- The closing card shows the GitHub address, whose README links to the article.
- Voice Heart, as in the sample video.
- The project isn't added to git.
- Filming doesn't score the other 87 test tickets, which would cost about $7 to $9.

## Done when
- `ss2vid validate` reports no problems, and every still has been looked at.
- Every statement in the narration is true of the app and matches the picture on screen.
- No real names (apart from the closing card), email addresses, folder paths, keys or ServiceNow addresses are visible.
- The video is 2:00 to 2:30 long, and all existing tests still pass.
- The user has watched the video, listening for how "Parquet", "RAG" and "ServiceNow" are pronounced.
