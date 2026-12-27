<!--
Copy to the root of a repository as AGENTS.md, with templates/CLAUDE.md beside it.
Replace every <placeholder> with facts checked in that repository, delete sections
that do not apply, then delete this comment. GitHub does not inherit this file.
-->
# Working on <project> (for coding agents)

What the project is and how to use it: [README.md](README.md).
How to contribute and which checks a change needs: <link to the contributing guide>.
What is open and what is next: <link to the issue tracker or queue>.

This file holds only what an agent needs while editing. Link to the files above instead of repeating them.

## The project in one paragraph

<What it does, the language and platform, and the two or three directories that matter most.>

## Rules

- **Invariants:** <what must never change without a decision, such as a file format, a public API or an accuracy limit>.
- **Where code goes:** <which layer owns which kind of change, and what must stay out of each>.
- **Generated files:** <paths that are generated, and the command or workflow that writes them>. Edit the source, not the output.
- **Versions:** follow the [shared versioning rule](https://github.com/catduckgnaf/.github/blob/main/VERSIONING.md). Do not bump, tag or release unless asked.
- **Public text:** no secrets, private addresses or personal data in code, commits, issues or logs.

## Build and test

| Change | Command | Passes when |
|---|---|---|
| <area> | `<command>` | <result> |

<What cannot be tested here, such as hardware or a live service, and who can test it.>

## Ask first

<Actions that need the maintainer: deployments, releases, data deletion, hardware, new dependencies.>

## Map

| Path | Holds |
|---|---|
| `<path>` | <one line> |
