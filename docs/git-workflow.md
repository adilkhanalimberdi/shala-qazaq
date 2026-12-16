# Git workflow

## Branches

| Branch | What it is | Who merges into it |
|---|---|---|
| `main` | What runs in production. Every push builds images (release workflow). | only `dev`, through a PR |
| `dev` | Integration branch. Everything lands here first. | short-lived branches, through a PR |
| `feat/<name>` | New feature or module (`feat/split-script`) | |
| `fix/<name>` | Bug fix (`fix/rate-limit-off-by-one`) | |
| `research/<name>` | Experiment or eval run (`research/restore-baseline`) | |
| `docs/<name>` | Docs and paper text only | |
| `chore/<name>` | CI, deps, tooling | |
| `hotfix/<name>` | Urgent production fix. Branches from `main`, PR into `main`, then `main` is merged back into `dev`. | |

## Flow

1. Branch from `dev`: `git switch dev && git pull && git switch -c feat/<name>`.
2. Small commits, imperative mood, one change each.
3. Push and open a PR into `dev`. CI must be green.
4. Squash-merge into `dev`, delete the branch.
5. When `dev` is in a good state, open a PR `dev → main` and merge it with a merge commit.
   This is the only way code reaches production.

## Rules

- Nothing is pushed straight to `main` or `dev`, except the very first creation of `dev`.
- Before merging: CI green, and the checks from `AGENTS.md` (Commands) run locally for the touched part.
- A survey deploy happens only from `main`, by commit SHA (`infra/deploy.sh`).
- Dependabot opens its PRs against `dev`, with a 14-day cooldown.
