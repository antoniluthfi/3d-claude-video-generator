# Upload kit (deliver with the finished video)

Save to <project>/output/upload.md, in the language of the video:

1. **3 titles**: different angles (question, consequence, surprising number), short enough to read at a glance. Put the main one first and mark it as the title to post with: it is also the cover text.
2. **Caption**: 1-2 lines that add a hook or a question for comments, not a repeat of the narration.
3. **Hashtags**: 3-6, about the topic. Do not claim a tag is trending without checking.
4. **Description**: the source list and the estimate or fiction notes from sources.md, plus credits for assets that ask for them.
5. **Cover**: `python scripts/cover.py <project> --at <seconds> --title "LINE ONE|LINE TWO|LINE THREE"` -> output/cover.jpg. The cover text is the main title, word for word: not a separate, shorter or catchier line, because the thumbnail and the post title must match. Split it over 2-3 lines with "|". Pick the most striking moment, then open the picture and check that the text fits and the subject is still recognisable.

Every number or claim in titles and captions must already be in the claims table: no stronger wording than the video has.
Platforms may ask creators to label AI-made or synthetic content (an AI voice can count): remind the user to check that setting.
