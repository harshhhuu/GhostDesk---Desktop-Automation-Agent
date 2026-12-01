# Contributing to GhostDesk

Thanks for helping improve GhostDesk. Start with the setup instructions in the [README](README.md), then check the [guided workflow docs](docs/GUIDED_WORKFLOWS.md) before changing an automation workflow.

## Development flow

The team uses `test` as its integration branch. Create a focused branch from the latest `test` and open a pull request back to `test`:

```bash
git checkout test
git pull origin test
git checkout -b feature/short-description
```

Use `fix/short-description` for bug fixes. Avoid pushing directly to `main` or `test`; the project lead merges reviewed pull requests.

## Before opening a pull request

- Describe the user-facing change and its reason.
- Run the relevant checks and include the commands and results in the PR.
- For UI changes, include before/after screenshots when useful.
- For automation changes, document what was exercised and use synthetic or explicitly authorized data.
- Update docs when behavior, setup, or workflow limits change.
- Keep credentials, browser profiles, databases, and generated user data out of commits.

The repository's pull request template includes a short review checklist. CI currently runs a TypeScript check and Electron build on Windows.

## Commit messages

Use a short conventional prefix where practical:

| Prefix | Use |
| --- | --- |
| `feat:` | Add a feature |
| `fix:` | Correct a defect |
| `docs:` | Change documentation |
| `style:` | Change presentation without behavior changes |
| `refactor:` | Restructure code without behavior changes |
| `test:` | Add or update tests |

## Code conventions

- React components use function components and the existing Zustand store patterns.
- Reuse CSS design tokens from `src/index.css` instead of introducing one-off colors.
- Keep Electron renderer access behind the preload bridge.
- Follow the neighboring code style and keep changes scoped to the feature.

If a workflow can send a message, submit a form, or alter a real desktop file, preserve its review and approval steps and describe the expected side effects in the documentation.
