# Build playbook (graphene STM agents)

A short version of the "Orchestrator Playbook", cut down for a small course project.
`CLAUDE.md` is the source of truth. If the two disagree, `CLAUDE.md` wins.

## Words
- **Project agents**: the Python functions we are building (Quality, Spectroscopy, ...). No LLM inside.
- **Helpers**: Claude sessions that help write or review code. They are not part of the project.

## Working rules
1. **Plan, then "go".** Each batch starts with the files, tests and "done" targets.
2. **Done means evidence.** Show the test output (and the commit id once committed).
3. **Time box.** If one problem takes more than 20 minutes, stop and report what was tried.
4. **One question at a time**, with a recommendation.
5. **Reuse first**: `Case`, `fer_fit`, `noise_sigma_estimate`, `baseline_label`.
6. **Nothing leaves this computer without a yes**: no push, post or upload.
7. **Thresholds and tuning numbers** go in `configs/config.yaml`.
8. **Practice only** until the owner asks for the exam. Agents never read `c.key`.

## Speeding up
- Build Steps 1-3 together: they do not use each other's output.
- Each agent owns its own folder and test file.
- `configs/config.yaml` is shared, so only one session edits it.
- One fresh-eyes review per batch (see below). Helpers do not commit.

## Brief for a helper
    Goal:        <one step from CLAUDE.md, with its "done when" line>
    Read first:  CLAUDE.md, configs/config.yaml, src/dataset/generate_dataset.py
    May edit:    agents/<name>/ and tests/test_<name>.py only
    Must not:    read c.key inside an agent, open exam cases, edit data/ or the generator,
                 change config.yaml (report the keys you need), commit or push
    Time box:    20 minutes
    Return:      files changed, test command, its output, open questions

## Review checklist (after each batch)
- Does any file in `agents/` mention `key`, `expected_label`, `manifest` or `exam`?
- Is any threshold written in code instead of `config.yaml`?
- Does every new function have a plain-English docstring and a test?
- Do the tests pass when run again from the project root?
- Can the owner explain each file: what goes in and what comes out?

## Left out on purpose
Message bus script, 15-minute scheduled check, background monitors, model roles and a
separate deliverables folder. They suit long runs with many helpers, not this project.

## Session start and end
- Start: read `CLAUDE.md`, this file and "Where we are".
- End: update "Where we are" and give the "what we built and how data flows" summary.

## Where we are (7 December 2026)
- Step 0 passes inside `.venv` (`source .venv/bin/activate`).
- Batch A (Steps 1-3, 3b) and Batch B (Steps 4-5) done; 78 tests pass.
- Practice: 292/300 one measurement, 281/300 after follow-up (`python tests/run_practice.py [--followups]`).
- Next: Step 6 tuning on practice. Candidates: width bar ~0.975 (8 wide doped misses); strong-left-shift rule
  (if it survives, add to config.yaml AND CLAUDE.md before freezing); SNR bar after averaging (14 noisy doped misses).
- Open: keep `min_snr: 5`? (item 5).
- Open: the public GitHub repo contains the paper PDF and figures from it.
- Owner's instruction: stop at Step 6 and wait for new instructions.
