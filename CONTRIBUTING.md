# Contributing

Thanks for your interest. Argos is a study project, so changes are small, reviewed and tied to a spec.

The project documentation in `docs/` is written in Brazilian Portuguese. Code, tests, commits and log messages are in
English.

## Flow

1. **Spec first.** Every change belongs to a spec in `docs/specs/`. Without an approved spec there is no code. Open an
   issue to discuss an idea before writing it.
2. **Branch.** Create `feature/<short-name>` from `origin/main`, or `fix/<short-name>` for an urgent fix. Never commit to
   `main`.
3. **Commits.** One logical change per commit, in Conventional Commits format, on one line: `type(scope): description`.
   Types: feat, fix, refactor, test, docs, chore, build, ci, perf. The description is imperative, lowercase and has no
   final period.
4. **Pull request.** Everything enters through a pull request, filled with `.github/pull_request_template.md`. It is
   merged by squash, with the pull request title in Conventional Commits format.
5. **Rules.** The rules for code and for the repository are in [AGENTS.md](AGENTS.md). They apply to people and to
   automated assistants alike.

## Setup

You need [uv](https://docs.astral.sh/uv/) and git. uv installs the Python version the project pins.

```
cd vision
uv sync --locked
```

## Verify before committing

From `vision/`:

```
uv run ruff format --check .
uv run ruff check .
uv run pyright
uv run pytest --cov
uv run python tools/check_licenses.py
```

Behavior changes come with tests, and a fixed bug comes with the test that reproduces it. Tests use synthetic data
only.

## Dependencies

A new dependency needs a reason in the spec, an exact pinned version, a license from the accepted list of
[ADR 0003](docs/adr/0003-licenca.md), and a line in `docs/referencias.md`. `uv.lock` is committed.

## Secrets and personal data

Never commit secrets, `.env` files, keys, real license plates or real personal data. Local settings go in `.env`, which
is ignored by git. `.env.example` documents each variable.

## Code of conduct and security

By taking part you agree to the [code of conduct](CODE_OF_CONDUCT.md). Report vulnerabilities privately, as described in
[SECURITY.md](SECURITY.md).

## License

Contributions are released under the [MIT license](LICENSE).
