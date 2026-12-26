# Sources (ask first, then write)

A script written from memory sounds confident and can be wrong. Settle where the facts come from before drafting.

## Ask the user
One question, three choices:
1. **They provide sources**: links, PDFs, notes, a video. Read them all. If one cannot be opened, say so and ask for another way to get it; do not guess its content.
2. **You search and propose**: find 3-5 candidates, prefer primary or expert ones (space agencies, universities, textbooks, official safety bodies, named scientists) over content farms and other short videos. Show title, link and what each one supports, and let the user pick before writing.
3. **Fiction or pure thought experiment**: no sources needed for the story; still say which physical claims are presented as real, and check those.

If nothing reliable is found for a claim, drop it or word it as speculation. Never invent a source, a quote or a number.

## Reference videos are not sources
A viral clip shows pacing and structure. Its facts need checking like any other claim, and its script, characters and jokes are not reused.

## sources.md

```markdown
# Sources
1. Title - publisher or author - link - read on YYYY-MM-DD

## Claims
| in the narration | basis | assumption | if the assumption is wrong |
|---|---|---|---|
| "..." | source 1 | | |
| "86 kilometres deep" | own calculation, calc.py | uniform density, no rotation | ... |
| "you ride a motorbike there" | story device | | |

Approved by user: YYYY-MM-DD

## For the upload description
Short source list, plus "figures are estimates from a simplified model" when they are.
```

## Claim check before recording
Recording costs credits and everything after it is timed to the audio, so a wrong number found later means doing most of the video again.

1. Put every factual claim in the table, numbers written as in the narration.
2. Do calculations in a saved script (<project>/calc.py), not in your head.
3. Attack each assumption: name what was held fixed without saying so, and recompute with the opposite choice. Write the result in the last column. Example that slipped through once: air distances on a cube Earth assumed normal pressure at the shore; letting all the air pool there moved 66 km to about 216 km.
4. Where a source disagrees with your figure, say so.
5. Show the user the table, weak rows first, in plain words. Change the narration if they want. Only after they approve, add the "Approved by user" line. Never add it on your own.
6. `python scripts/claims.py <project>` must pass. voice.py refuses to record otherwise.
