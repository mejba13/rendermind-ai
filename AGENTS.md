# Repository Guidelines

## Project Structure

RenderMind AI is at the scaffold stage. The root contains three items relevant to contributors.

- `main.py` is a PyCharm sample script. It contains the only Python code and currently prints a greeting.
- `RenderMind_AI_PRD_v1.0.docx` describes the planned product. Consult it before implementing a feature and reference the relevant section in your pull request.
- `.idea/` contains PyCharm settings. Keep personal workspace changes out of pull requests.

No test or asset directories exist yet. Add `tests/` alongside `main.py` when introducing the first tests.

## Development and Verification

Run these commands from the project root with Python 3. The sample uses only the standard library and requires no build step.

- `python3 main.py` runs the sample. Expect `Hi, PyCharm` until the entry point changes.
- `python3 -m py_compile main.py` checks syntax without running the script.
- `python3 -m unittest discover -s tests` runs the proposed test suite once `tests/` exists.

## Python Style and Naming

Follow PEP 8 with four spaces per indentation level. Use `snake_case` for modules, functions, and variables, and `PascalCase` for classes. Add type hints to new functions. Keep startup code under the `if __name__ == '__main__':` guard so tests can import modules without triggering execution. No formatter or linter is configured.

## Testing Guidelines

Use standard-library `unittest` for initial tests. Name files `test_<module>.py` and methods `test_<behavior>`. Cover expected behavior and relevant failure cases. No coverage threshold is configured.

## Commits and Pull Requests

This workspace has no Git history. Use concise, imperative Conventional Commits such as `feat: validate render inputs`. Review the diff for secrets and unrelated IDE changes before committing.

Describe the behavior change, link any related issue, and list verification commands and results. Include screenshots for visible UI changes.
