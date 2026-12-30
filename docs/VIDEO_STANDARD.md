# Video standard

Every new video follows this page. The numbers live in `backend/rendermind/standard.py`, and a test fails when this page and the
code disagree. Change both together.

## 1. Length

- A video is **1 to 5 minutes** long. The content decides: few terms make a short video, more terms make a longer one.
- A lesson that needs more time becomes a series. The studio cuts it so that all parts have a similar length. A part usually
  has four or five terms and lasts about four minutes.
- The length is checked twice. The words are measured before anything is rendered, and the finished file is measured again. A video
  outside the limits is blocked.

## 2. Structure

| Part | What it does |
| --- | --- |
| Opening | The hook comes first, then who is speaking, then what the viewer gets |
| Terms | One scene for each term: name, definition, explanation, moving picture |
| Chapter divider | Only when the video has more than one chapter |
| Closing | One sentence that ties the terms together, then the next part |

**Hook.** The first spoken sentence, 40 to 160 characters. A true and concrete point. No greeting, no question, no "in this video".

## 3. Words

- One idea in each sentence, and at most 24 words. Most sentences have 8 to 16.
- An explanation has 300 to 480 characters. In a video with three terms or fewer it has 480 to 800 characters.
- Order: the meaning in plain words, how it works step by step, one everyday example from start to finish, then why it matters or
  the mistake beginners make. The last sentence is the one to remember.
- Strong verbs, real things, active voice, "you". No filler, no hype, no invented numbers, no promises.
- Write "often" or "can" when an exception exists. Never turn an option into a must.

## 4. Picture and sound

- 3840×2160, 30 frames per second, H.264 with AAC sound.
- The studio's own colours: near-black, warm white and orange, with sand and yellow for a second and third meaning. The table is
  `BRAND` in `backend/rendermind/blender/scene.py`, and a test compares it with `frontend/app/globals.css`. No other accent colour.
- Google Sans. Titles are bold, body text is medium or semibold. No text is smaller than about 21 pixels at 1080p. Nothing overlaps
  and nothing is cut off.
- The first frame is the title. The video never starts or ends on an unplanned black picture.
- The picture teaches the idea with the sound off, and it agrees with the words.
- Loudness aims at -14 LUFS, with peaks below -1.5 dBTP.
- Captions come as SRT and VTT files, timed from the voice.

## 5. Thumbnail

- 1920×1080 JPEG in the studio's own layout and colours: brand mark, part number, large words, one large face on orange, name.
- The 3D host is the standard, because it is the person viewers see in the video. The real photo is the second choice, for a test on
  YouTube. Three independent reviews on 2026-12-30 chose this order, but only narrowly. Real click numbers decide.
- Nothing important goes into the lower right corner, because YouTube puts the video length there.
- The thumbnail words are at most 5 words and 32 characters, readable on a phone. They add to the title and do not repeat it.
- The same picture is the player's poster, so nobody sees an empty player.

## 6. YouTube text

The export contains `youtube.txt` with:

- a title of 20 to 70 characters with the main term first; the studio adds "Part 2 of 16";
- a description of 120 to 700 characters whose first sentence says what the viewer learns;
- chapters that start at 00:00, each at least 10 seconds long;
- a sentence that says AI was used for the voice and the explanations;
- 5 to 12 tags.

A person uploads the video. Nothing in the studio publishes by itself. After the upload, the person records the link on the Videos
page, so the studio shows which videos are on YouTube, which are not, and which have an older version there.

## 7. Who does what

| Agent | Runs on | Rules it gets |
| --- | --- | --- |
| Lesson editor | Claude Code | Section 3, and the order of terms |
| Screenplay and storyboard | Claude Code | Sections 1, 3 and 4 |
| Title and thumbnail | Claude Code | Sections 2, 3, 5 and 6 |
| Fact check | Codex | Checks the work of the other three |
| Voice, picture, captions, quality check | This Mac, no AI agent | Sections 1 and 4, measured |

## 8. How the next video gets better

1. The fact checker gives every problem a fixed label, for example "absolute" or "visual".
2. The studio counts the labels and the rejected answers of the last 400 agent runs.
3. A problem that came up at least twice adds one piece of advice to the next prompts, four at most.

The advice is written in `backend/rendermind/learning.py`. Text from an agent or a lesson is never copied into another prompt. No model
is trained, no gate is skipped, and no agent changes code. The Harness page shows the notes that are in use.

## 9. What blocks a video

A wrong fact, a length outside 1 to 5 minutes, words that differ from the source, text that is too small, cut off or
overlapping, broken captions, unplanned black or silent parts, or a file that is not real 4K. A blocked video is never approved,
not even automatically.

## Older videos

The two sample videos (46 and 21 seconds) and every storyboard made before 2026-12-30 are older than this standard.
