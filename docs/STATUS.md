# Status

Last updated 2026-12-30. "Done" means it was built and tested here.

| ID | State | Notes |
| --- | --- | --- |
| FR-01 | Partial | `.md` and `.txt` definition lists only. No PDF, Word, transcript or media. No duration setting |
| FR-02 | Partial | Every definition links to a source line. No free-form fact extraction |
| FR-03 | Partial | Pictures and explanations can be edited in the studio, and each edit needs new approvals. Definitions come from the source and cannot be edited there. Edits are flagged, not fact-checked again |
| FR-04 | Done | Two CLI agents, strict schemas, limits, a record of every attempt, failed calls included. Sign-in is checked before planning. Busy providers are tried three times. Finished chapters are kept after a stop |
| FR-05 | Partial | Versions, scene cache and gates work. There is no comparison or restore screen |
| FR-06 | Done | 12 visual templates |
| FR-07 | Not built | P1, Three.js studio |
| FR-08 | Partial | One 3D host with lip sync, blinks and gestures. No asset library and no other characters |
| FR-09 | Done | Live stage, frames, time left, pause, cancel, continue. Time left has only been tested with sample data. No CPU or GPU metrics |
| FR-10 | Not built | P1, reusable workflow templates |
| FR-11 | Partial | Local voice works. Voice, pace and pronunciation are set in code or `.env`, not in the studio |
| FR-12 | Done | Timing comes from the voice model |
| FR-13 | Partial | Verified on a two-scene 4K sample. The full lesson waits for approval |
| FR-14 | Not built | P1, vertical Shorts |
| FR-15 | Not built | P1, thumbnails and metadata |
| FR-16 | Partial | Content, layout and file checks. No speech-to-text check of the narration |
| FR-17 | Done | Three gates tied to exact hashes |
| FR-18 | Partial | Files download one by one. There is no zip, thumbnail or title metadata |
| FR-19, FR-20 | Not built | P1, YouTube |

| ID | State | Notes |
| --- | --- | --- |
| NFR-01 | Done | See SECURITY.md |
| NFR-02 | Partial | No retention setting or delete button |
| NFR-03 | Done | Restart, retry and cancel are tested |
| NFR-04 | Done | Two render slots, a disk limit, updates every 2 seconds |
| NFR-05 | Partial | Events and agent timing are stored. No resource metrics |
| NFR-06 | Partial | Types, migrations and tests exist. Restore has not been rehearsed |
| NFR-07 | Partial | Labels, focus styles and responsive layout. No full accessibility audit |

**Roadmap:** Phase 0 is complete. Phase 1 is in progress. Phases 2 to 4 have not started.
