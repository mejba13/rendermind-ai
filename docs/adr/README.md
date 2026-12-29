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
