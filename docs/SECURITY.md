# Security

- **Paid APIs.** `policy.py` denies them by default. Child processes get an allowlisted environment, so a key such as `OPENAI_API_KEY` in your shell never reaches a CLI. Adapters refuse to run if the CLI is signed in with an API key.
- **Untrusted text.** Lessons can contain hostile instructions. Claude runs with no tools and no MCP servers. Codex runs without your personal config, with its tools switched off, inside a macOS sandbox that cannot read your home folder except its own login and the keychain folder. All output must match a schema.
- **Blender.** It runs only `blender/scene.py`, which reads data. The sandbox blocks the network and any write under `/Users`, `/Applications` or `/Volumes` except the job folder.
- **API.** Binds to 127.0.0.1, checks the host name and needs the token from `.env`. The browser keeps it in an HttpOnly, SameSite=Strict cookie. There is one shared token, so the reviewer name on an approval is typed, not proven.
- **Uploads.** `.md` and `.txt` up to 5 MB. The server picks the stored file name.

`sandbox-exec` is marked deprecated by Apple. It works on macOS 26 and has tests; plan a replacement before hosting this.
