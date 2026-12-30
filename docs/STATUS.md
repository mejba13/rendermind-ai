# Status

Last updated 2026-12-30. "Done" means it was built and tested here.

| ID | State | Notes |
| --- | --- | --- |
| FR-01 | Partial | Pasted text of up to 30,000 characters, and `.md` or `.txt` definition lists. The lesson editor (Claude) sorts pasted text and must quote it for every term. Codex checks the definitions. These calls are not stored in the attempt history. No PDF, Word or media. A long lesson is cut into videos of 1 to 5 minutes. No exact duration setting |
| FR-02 | Partial | Every definition links to a source line. No free-form fact extraction |
| FR-03 | Partial | Pictures and explanations can be edited in the studio, and each edit needs new approvals. Definitions come from the source and cannot be edited there. Edits are fact-checked again only when automatic approval is on |
| FR-04 | Done | Two CLI agents, strict schemas, limits, a record of every attempt, failed calls included. Sign-in is checked before planning. Busy providers are tried three times. Finished chapters are kept after a stop |
| FR-05 | Partial | Versions, scene cache and gates work. The Versions view compares each version with the one before it. An old version cannot be restored |
| FR-06 | Done | 12 visual templates |
| FR-07 | Not built | P1, Three.js studio |
| FR-08 | Partial | The illustrated 3D presenter uses lip sync, blinks and gestures. Engr Mejba Ahmed has a custom appearance and badge. No asset library and no other characters |
| FR-09 | Done | Dashboard, harness screen and project page show live stage, frames, time left, pause, cancel, continue. Time left has only been tested with sample data. No CPU or GPU metrics |
| FR-10 | Not built | P1, reusable workflow templates |
| FR-11 | Partial | Local voice works. Voice, pace and pronunciation are set in code or `.env`. The studio shows them and plays each recording, but cannot change them |
| FR-12 | Done | Timing comes from the voice model |
| FR-13 | Partial | Verified on a two-scene 4K sample. The full lesson waits for approval |
| FR-14 | Not built | P1, vertical Shorts |
| FR-15 | Partial | P1. Any scene picture can be chosen as the cover and downloaded. Branded 1920×1080 JPEG covers show the words an agent wrote, or the title. The agent also writes title, description and tags. No variants to choose from |
| FR-16 | Partial | Content, layout and file checks. No speech-to-text check of the narration |
| FR-17 | Done | Three gates tied to exact hashes. `RENDERMIND_AUTO_APPROVE` lets the server approve work without blocking problems. It is off by default and recorded as automatic |
| FR-18 | Partial | Files download one by one. `youtube.txt` holds title, description, chapters and tags. There is no zip, and the thumbnail is downloaded from its own page |
| FR-19, FR-20 | Not built | P1, YouTube. A person can record the link of an uploaded video. The studio does not ask YouTube, so it cannot see a removed video |

| ID | State | Notes |
| --- | --- | --- |
| NFR-01 | Done | See SECURITY.md |
| NFR-02 | Partial | A video can be deleted with its own files. No retention setting |
| NFR-03 | Done | Restart, retry and cancel are tested |
| NFR-04 | Done | Two render slots shared by all productions, a disk limit, updates every 2 seconds |
| NFR-05 | Partial | Events and agent timing are stored. No resource metrics |
| NFR-06 | Partial | Types, migrations and tests exist. Restore has not been rehearsed |
| NFR-07 | Partial | Labels, focus styles, responsive layout, reduced motion. An automatic WCAG A and AA scan is clean. No test with a screen reader |

## Beyond the PRD

| Part | State | Notes |
| --- | --- | --- |
| Video standard | Partial | Rules and checks are built. Real agents planned one video of 5 terms with them (251 seconds by the estimate, no open finding). No video made under the standard has been rendered yet |
| Learning from checks | Done | Prompt feedback only, no model is trained. No repeated problem is recorded yet, so no advice is in use |
| Sign-in | Done | One administrator with a password, plus the studio token |

## Known limits

- A pause holds every scene that has not started, also the ones that wait in line. A scene that is already rendering finishes.
- Each restart of the worker uses one of three tries for the scenes that wait in line. After the third, the production stops with an error. "Continue" starts it again, and finished scenes are kept.

## Studio screens

| Screen | State | Limits |
| --- | --- | --- |
| Dashboard, Projects, Videos, Approvals | Done | A video is deleted from Videos or from its project page. It cannot be undone |
| New production | Done | Paste text or upload a file. One format (16:9), one template (visual glossary), separate captions. The number of videos follows from the length. The other options are shown as "Not built yet" |
| Sources | Done | Read only |
| Harness | Done | Shows 14 roles and 2 approvals. Research and Publishing are marked "Not built". The running state was only tested with changed sample data, not with a real 4K run |
| Thumbnails | Partial | See FR-15 |
| Settings | Done | Read only. Values change in `.env` |

The two demo projects are real sample videos from development. They can be watched and approved, but not run again.

**Roadmap:** Phase 0 is complete. Phase 1 is in progress. Phases 2 to 4 have not started.
