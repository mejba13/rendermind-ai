# Security

- **Paid APIs.** `policy.py` denies them by default. Child processes get an allowlisted environment, so a key such as `OPENAI_API_KEY` in your shell never reaches a CLI. Adapters refuse to run if the CLI is signed in with an API key.
- **Untrusted text.** Lessons can contain hostile instructions. Claude runs with no tools and no MCP servers. Codex runs without your personal config, with its tools switched off, inside a macOS sandbox that cannot read your home folder except its own login and the keychain folder. All output must match a schema.
- **Blender.** It runs only `blender/scene.py`, which reads data. The sandbox blocks the network and any write under `/Users`, `/Applications` or `/Volumes` except the job folder.
- **API.** Binds to 127.0.0.1, checks the host name and needs a session or the token from `.env`.
- **Sign-in.** One administrator. The password is stored as a salted scrypt hash. A session is a signed, HttpOnly, SameSite=Strict cookie for 12 hours, or 30 days when asked. A new password or a new token ends every session. After five wrong passwords each new try waits longer. The studio token still works as a second way in, so protect `.env`. The reviewer name on an approval is typed, not proven.
- **LOGIN.txt.** `--generate` writes the password there in plain text. Git ignores the file and only the owner can read it. Move the password to a password manager and delete the file.
- **No HTTPS.** The cookie has no `Secure` flag because the studio only listens on this Mac. Add HTTPS and the flag before anyone else can reach it.
- **Learning notes.** Only advice written in code goes into later prompts, so a hostile lesson cannot instruct the next one.
- **Uploads.** `.md` and `.txt` up to 5 MB. The server picks the stored file name.

`sandbox-exec` is marked deprecated by Apple. It works on macOS 26 and has tests; plan a replacement before hosting this.
