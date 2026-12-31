# Script pattern (from two viral references and one video made with this workflow)

Facts come from the project's sources.md (see sources.md in this folder).

## Structure
1. **Hook = the premise plus a picture of it, in the first sentence.** "If X..." while frame 1 already shows the danger or the transformation. No intro, no logo.
2. **The viewer is in trouble within 5 seconds.** By then the premise has happened and "you" are affected or acting. Background comes later, in pieces. Ten seconds of history before the premise changes anything loses people.
3. **Correct the obvious guess** right away ("You'd think the plane just drops. It doesn't.").
4. **Open one loop in the first two sentences**: a question or stake the viewer wants settled ("you can still survive, if you run to the right place"). Answer it in the last third, not sooner. Never open a loop the video does not close.
5. **Chain of problem -> action -> new problem**, joined with "but", "so", "now". Every solved step creates the next one; this is what holds attention. Never just list facts: at most one sentence in a row that gives a fact with no action or consequence for "you".
6. **Turn it up around 60% of the way**: a surprise, a failed plan or a much bigger problem, where attention usually sags.
7. **Second person, to the end.** The viewer is the one acting. The last third is the usual place this slips into a world report (other cities, totals, timescales): tie each of those back to what "you" see or do, or cut it.
8. **One concrete image per sentence**, short plain words, one number where it surprises.
9. **A light joke** late in the middle, original.
10. **Ending**, pick one, and not the same sentence shape as the previous videos (read the last lines of the other storyboards next to this project):
   - Loop: an unfinished last sentence that flows into the first one (rewatches). Good for survival/procedure topics.
   - Payoff: the chain answers a big question ("...and that's why the Earth is round!"). Good for science topics; plant the question by starting from its opposite.
   - Twist: the last fact turns the premise around ("...so what is crowing at your window is a dinosaur").

## Before showing the script
Write three hooks that differ in angle (danger, surprising consequence, wrong guess), not three wordings of one. Show all three, say which you recommend and write the script on that one.

Then check the script against this list, rewrite what fails, and show the result with the script. Quote the line that satisfies each item; "yes" alone is not a check.

| Check | Show |
|---|---|
| Premise and "you" within 5 s (about the first 90 characters in Indonesian) | the line |
| Open loop, and where it closes | both lines |
| Every sentence follows from the one before with "but" or "so" | any that only follow with "and also" |
| No two fact-only sentences in a row | any that do |
| Turn around 60% | the line |
| "You" still present in the last third | the line |
| Ending type, different shape from earlier videos | the last line and the previous one |

These are craft rules, not measured results. When the user has uploaded videos, ask for the audience retention graph and let it outrank this list: a drop in the first 3 s points to the hook, a drop mid-way to the sentence playing there.

## Length
About 160-190 words for 55-65 s after pauses are trimmed and tempo is 1.2x. Measured in Indonesian: 851 characters gave 64 s raw and 50 s after tightening; about 1,100 characters gave 81 s raw and 62 s. Aim for 1,000-1,100 characters for 60 s, and tell the user the real length after recording.

## Storyboard table
| # | seconds | picture and camera | what moves | main caption | sound effect |

"What moves" is the action or change inside the shot: something happens, is revealed, breaks, arrives or reacts, or the camera travels far enough to show something new. A vehicle shaking on a road does not count. The climax shots need it most; a still view there reads as a slideshow.

Captions follow the narration automatically (up to 3 words, Impact, white with black outline, 60% height); the word being spoken turns yellow and pops.
Big numbers count up in 0.75 s: start the overlay so that it reaches its value as the number is spoken, and keep it at least 1.5 s.

## Keep the caption band free
Captions sit at 60-65% of the height and are drawn over whatever is there. Frame boards, phone messages, notifications, in-scene text and the key action above or below that band. Where a shot cannot, move the captions for that stretch with project.json "caption_moves" (assemble.py). The lower part of a full-height phone screen also falls in the area apps cover, so put the message that matters in its upper half.

## Safe area
TikTok, Reels and Shorts cover the edges with buttons and the caption. Keep text and anything that must be read inside: below the top 14%, above the bottom 35%, 11% in from each side. These are conservative figures taken from third-party summaries of ad templates, not an official rule for ordinary posts, so ask the user to check one upload on a phone. `assemble.py <project> --draft --guides` shades the covered parts.

## Two visual modes
- **POV procedure** (vehicle or room): first-person arms from the seat or doorway, alternating with exterior shots showing the result.
- **Third-person science** (planet or landscape): one brightly dressed character gives scale and someone to follow; alternate space-wide views with ground level.
