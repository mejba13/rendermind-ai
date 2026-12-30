# Decisions

Each one can be reversed. The PRD leaves these points open, so they are defaults, not approvals.

1. **Eevee renders the video.** Two workers took 0.36 s per 4K frame on the M3 Pro, voice and encoding included. A scene with the class host takes about 1 s per 4K frame with one worker. Cycles is available but was not benchmarked.
2. **Agents fill a visual schema; they do not write Blender scripts.** This removes the risk of running generated code and keeps the style consistent. The cost is that a new kind of picture needs a new template function.
3. **Kokoro is the voice.** The class host uses `am_michael`. The weights are Apache 2.0. The phonemizer it uses is GPL 3.0, which needs a licence review before selling this as a product.
4. **Captions are a separate track plus SRT and VTT files.** They are not burned into the picture.
5. **Codex checks what Claude plans.** Two providers make the check independent.
6. **CLI use is for the owner on their own Mac.** Anthropic's terms do not allow routing other people's requests through a personal plan. A hosted product needs a different provider design.
7. **Intermediate frames are JPEG at quality 97.** This halved the render time compared with PNG. The final video is H.264 at CRF 17.
8. **No Redis, pgvector search or Three.js yet.** Nothing needs them so far. The PRD assigns them to retrieval, caching and the P1 studio.
9. **The host is a stylised 3D lecturer.** He is free, has no length limit and needs no photo. A lifelike avatar would need a paid service or a recording. He does not claim to look like the named person.
10. **ElevenLabs stays off.** On 2026-12-30 the connected free plan had 2,817 credits left and the first script had 10,706 characters.
11. **Only one light casts moving shadows when the host is on screen.** This cut a 4K frame from 2.26 s to 0.81 s.
12. **Demo projects use real files only.** The seed command checks the hashes and skips a sample that does not match. Demos are labelled and are left out of the "waiting for you" counts on the dashboard and in the sidebar. Steps that nobody recorded show "Not recorded".
13. **A cover is a scene picture.** It costs nothing and always matches the video. Designed thumbnails need a template and stay in P1.
14. **A series is several projects, not one project with several videos.** Each part has its own source file, storyboard hash and approvals, so a change in one part never revokes another. Work limits are shared by all productions.
15. **Explanations were 450 to 1000 characters.** Replaced by decision 21. Measured on 2026-12-30 with two 4K scenes at a time: 0.83 seconds for each frame, so about 5 hours for a video of 10 terms.
16. **Google Sans is the typeface of the videos, and Google Sans Flex of the studio.** Flex has an optical size axis, so large headlines are drawn tighter. It is under the SIL Open Font License. The Blender files are cut to Latin letters and are part of the scene key.
17. **Text is measured, wrapped and then shrunk, in that order.** Sizes are true font sizes. Labels of one kind share one size. The body and labels use Medium and SemiBold, titles use Bold. Letters give their own light, so scene lamps cannot wash them out. The layout check blocks text under about 21 pixels at 1080p and texts that overlap.
18. **A video opens on its title, not on black.** Scenes change with a clean cut, and only the outro fades out. The studio players show the branded thumbnail before playback.
19. **Approval can be automatic, and it says so.** `RENDERMIND_AUTO_APPROVE` is off by default. When it is on, the server approves one exact hash if the fact checker, the layout checks and the file checks found no blocking problem. The record names "Automatic approval", never a person. A blocking problem, a person's "request changes" and an edit the fact checker has not read still stop it. Publishing is not part of this.
20. **A series renders one video at a time.** The oldest project gets the next free render place, so the first video is ready early instead of all of them at the end.
21. **A video is 1 to 5 minutes.** The content decides the length and the studio cuts longer lessons into parts. Explanations have 300 to 480 characters, or 480 to 800 in a video with three terms or fewer. The limits are in code, not only in a prompt.
22. **Agents learn through feedback in the prompt.** Repeated problems add advice that is written in code. This is easy to read, test and undo. Training a model, or letting agents rewrite their own prompts, would not be.
23. **One agent writes everything that sells a video.** Opening, closing, thumbnail words and YouTube text come from one answer, so they agree with each other. The fact checker reads them too.
24. **The studio has one administrator.** A signed cookie needs no session table. More users would need one, and belong to the hosted product in P2.
25. **The sign-in animation is a rendered loop, not live 3D.** It looks like the videos, costs the visitor little power and keeps Three.js out.
