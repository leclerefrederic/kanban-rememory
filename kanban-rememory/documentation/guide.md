# User guide

Kanban Rememory keeps your project's agreed work, its state and its evidence in the repository, so any agent session can resume it. You describe outcomes and make the decisions. The agent, called the Orchestrator, writes the records and does the authorized work. You never need the commands or the file formats.

## What the records mean

- **Card**: one outcome, with its scope, acceptance criteria, decisions and delivery evidence. Its folder on the module's Kanban is its stage: Backlog, Development, Completion or Cancellation, plus any stage your workflow adds, such as a review. A Card in progress can be waiting or blocked. Blocked work stays visible and counts toward the work-in-progress limit.
- **Module**: each part of the project has its own Kanban. Work without a natural owner, including a change that spans modules, goes to `misc`.
- **Rememory**: the journal in `DIR/rememory/` (DIR is the working folder, the `directory` set in `kanban-rememory.json`), one file per day, with decisions and each publication linked to its Cards.
- **Phase**: the agent works on one or more Cards, directly on `main` or on a release branch, and asks for your approval once, before publishing.

Completed Cards are history. A correction or a new idea gets a new Card that refers to the old one.

## Start a project

Tell the agent which repository to use and that you want Kanban Rememory. It checks the prerequisites, Git and Python 3.9 or later. It groups independent setup questions and suggests defaults. If one decision depends on another, it asks for the first decision before following up. Setup covers modules, workflow, the work-in-progress limit, the timezone, what counts as delivered and Git permissions. Developing, accepting a delivery and publishing are separate permissions; one instruction can grant several. The agent proposes the setup, applies it after your approval and checks it. If the repository already uses Kanban Rememory, the agent resumes instead.

## Give work

Describe the result, the constraints that matter and how to check success. Add an example, a screenshot or a mockup when it helps. For example:

> Fix the broken links in the setup guide without changing the instructions. Check that every local link opens the right section. You can execute this and publish under the project's permissions.

Say what you want next, as listed in [what you can ask](#what-you-can-ask). The agent looks for an existing Card, records the scope and your decisions, and asks about any ambiguous behavior instead of inventing it. Every requirement should pass the [approval test](lean-specifications.md#the-approval-test).

## What you can ask

The wording is free; these are examples.

| You want to… | You can say |
| --- | --- |
| Explore first | "Compare the options and recommend one before implementing." |
| Keep it for later | "Put this in the backlog; do not start it." |
| Start agreed work | "Execute this within the agreed scope." |
| Change priority | "Prioritize this and tell me what it means for the work in progress." |
| See where things stand | "What is in progress, what is waiting, and what is the next action?" |
| Resume after a break | "Resume work in this repository." |
| Report a defect | "This differs from what we agreed: …" |
| List the published versions | "Which versions have been published?" |
| Add a module | "Add a module `docs` for the documentation work." The agent adds it once you agree. |

## Review and approve

While one release waits for approval, you can write specs on `main` or start [another release](../orchestrator/workflow.md#concurrent-releases) in the same clone. Each has a separate working directory, approval and work-in-progress limit. With a limit of five, two releases in the same module can each have five active Cards. A blocked Card still counts. Backlog Cards remain unlimited.

You choose which release publishes first. Publications run one at a time. When `main` advances, the other releases incorporate the changes and need fresh checks and approval before publishing.

For a release, you can ask the Orchestrator to assign independent Cards of one module to different agents. Each gets a local Git worktree. The Orchestrator reviews and integrates verified commits, then presents one combined revision for approval. Sequential work remains the default. Parallel work needs a WIP limit of at least two. See the [parallel release workflow](../orchestrator/workflow.md#optional-parallel-release).

After publication, KR removes clean linked release and integrated Card worktrees at their expected revisions. It recognizes ignored Python bytecode in `__pycache__`, common web build files in root `dist/` and `node_modules/`, and selected npm metadata by name. Keep personal files outside these generated paths. Unrecognized files, local changes or a retained Card keep the enclosing worktree in place. KR reports its path, reason and disk usage (apparent size if `du` is unavailable).

You can also run the tool yourself: `python3 kanban-rememory/orchestrator/tools/kr.py show` lists all phases and shows the current board and next action; `python3 kanban-rememory/orchestrator/tools/kr.py versions` lists the published versions.

Once authorized, the agent implements, runs the relevant automated checks and fixes what it can within scope. It hands control back only when it needs a decision or an action from you, or when the work is done. Before starting, the agent asks whether to work directly on `main` or in a release. Every publication raises the version number and tags it `vX.Y.Z`: a publication on `main` raises the patch (`0.1.0` to `0.1.1`), a release, which groups Cards on one branch, raises the minor (`0.1.7` to `0.2.0`). Tell the agent if you want another step, such as major. Before merging into `main`, it shows you the verified revision, what was checked and anything that merging or pushing triggers, such as a deployment. Then it waits for your explicit approval. A changed revision needs a new approval. If your request already says to merge, for example "do it and merge", that approval covers the verified result and the agent publishes without asking again. A failed check blocks publication. A changed candidate or scope requires a new decision. Checks that need you are done on that exact revision, and the agent records your verdict.

Run `kr doctor` before starting to validate settings, boards and documents and check local `main`, remote `origin/main` and GitHub backlog access when configured. It exits with a nonzero status on failure. It simulates an atomic Git push from HEAD to `origin/main` without updating remote refs or running local push hooks. A successful dry run cannot guarantee that server rules will allow a real push. It makes no repairs.

## Resume work

Without a local phase, `kr resume` suggests the oldest available item in the configured backlog. It skips local Cards marked waiting or blocked and those owned by other phases. In GitHub mode it skips issues with a reservation label. Check priorities and prerequisites before starting. The suggestion reserves nothing.

After an interruption, a change of agent or a break, ask:

> Resume work in this repository. Recover the current phase and Card, check what has really been verified and continue the next authorized action. Ask me only for missing decisions.

Run `python3 kanban-rememory/orchestrator/tools/kr.py resume` in the phase or a Card checkout for a read-only handoff. It shows the phase directory, revisions, Card text, decisions and recorded merge approval. It uses local Git data without fetching. An unknown approval grants no permission. Both `show` and `resume` separate the phase's next step from each pending worktree's action.

The agent reports the active Card, the revision and the latest verified result, any blocker and the next action. It compares the files and the Git state with the Card and reports any conflict before continuing. Approvals that still cover the action remain valid. Work waiting for your merge approval is shown to you again, and an interrupted publication is finished first. No background service runs: a session does the work.

### Session transfer

Run `kr show` before editing. Each phase belongs to the session that started it. KR uses the first available ID from `CODEX_THREAD_ID`, `CODEX_SESSION_ID`, `CLAUDE_CODE_SESSION_ID` or `KR_SESSION_ID`. If none exists, generate a fresh UUID for this session and supply it as `KR_SESSION_ID` on every call. Never share it or store it in project settings.

1. The incoming session runs `kr show` and gives the owner its **Current session** fingerprint. An occupied phase allows inspection only. Stop before editing.
2. The owner stops work and runs `kr transfer GENERATION --to FINGERPRINT` in the phase checkout. Copy the generation shown after `transfer`, for example `CARD-00000042-0`. Only one transfer can use that generation.
3. If the owner is gone, cannot be identified or predates session tracking, confirm that work has stopped and obtain explicit user approval. The incoming session runs `kr transfer GENERATION --recover "user approval"` with the actual approval. Never retry a stale generation without checking with the new owner.
4. The recipient checks for `yours` in `kr show`, then runs `kr resume`. Transfers are recorded locally in the phase record and archived under the common Git directory in `kanban-rememory/transfers-TAG.json` at publication.

KR checks ownership for phase operations including resume, verification and publication. Delegates can still check their assigned Card in its separate worktree. Direct file edits, Git commands and truthful session IDs and approvals depend on agents following the workflow.

## Report a defect

Tell the agent when delivered behavior differs from what was agreed: the version if known, the steps, what you expected, what happened, and the exact error or a screenshot. Say whether it blocks you. A defect in work in progress sends that Card back to rework; a defect in completed work gets a new Card. A correction restores the agreed behavior, while a different behavior goes through scope approval. The defect stays open until its correction is verified.

## Codex and Claude Code

Both use the same records: Codex reads `AGENTS.md`, and Claude Code reads it through `CLAUDE.md`. A conversation does not carry from one application to another, so name the repository and, if known, the Card, and ask the new session to resume. No host enforces these instructions: they rely on the agent and on each product's own sandbox and approvals.

## Slack and Telegram alerts

Slack and Telegram are optional. Remy sends **Action required** when the agent needs you, including for a merge approval, and **Work completed** once the agreed outcome is verified, nothing else. Each alert names the project, the Card and the chat to return to. You answer in that chat. Set it up with the [Slack guide](slack-setup.md) or the [Telegram guide](telegram-setup.md).

Each repository selects its alert destinations in `kanban-rememory.json`. Set `configured` to `true` after preparing and testing a destination. Set `active` to `true` for each destination that should receive alerts. For example, this enables Slack and pauses Telegram while preserving both configurations.

```json
{
  "notifications": {
    "slack": {"configured": true, "active": true},
    "telegram": {"configured": true, "active": false}
  }
}
```

Edit the `notifications` entry alongside the other repository settings. Set both `active` flags to `true` to send to both services, or both to `false` to pause all alerts. Credentials stay in private files outside the repository. `notifications.py status` shows the flags and local file presence. When upgrading a repository with no `notifications` entry, an existing local Telegram configuration continues to drive alerts until you add the entry.

## GitHub Issues

The default `"backlog": "local"` keeps the backlog in Git. For a GitHub.com project, set `"backlog": "github"` in `kanban-rememory.json`. Use a GitHub SSH or HTTPS `origin` and an authenticated GitHub CLI (`gh`) with permission to manage issues and labels. Keep current specifications in the issue title and body. Drafting, discussing and prioritizing issues requires no change to main or an open release.

In GitHub mode, `kr show` lists open issues oldest first and marks reservations. If GitHub is unavailable, the local board still appears with a warning. A module filter shows only the local board because issues receive a module at intake.

Ask the agent to start issue #42. In a release checkout, for example, it runs `kr start --issue 42 --module misc --release`. KR reserves the open issue by creating the unique repository label `kr-reserved-42` and attaches it to the issue. Leave these labels to KR. A second agent cannot create the same reservation. The new Card links to the issue and captures its title and body at intake. The Card now governs scope. Explicitly record any agreed changes there. Editing the issue alone never updates the Card. You can still start a direct Card with `kr new` and `kr start`.

Approve the verified Preview once for the listed targets, publication and issue cleanup. Without a Preview, approve the same scope once before publication. A changed revision or target list requires a new decision. The agent supplies each independent target at publication, then records observed delivery results. For example, with the approved revision in `$SHA`:

```sh
kr publish --revision "$SHA" --summary "Release" --approval "Approved Preview for web and Studio" --target web --target Studio
kr confirm-production v1.2.3 --target web --evidence "Verified web version 1.2.3"
kr confirm-production v1.2.3 --target Studio --evidence "Verified Studio version 1.2.3"
```

KR verifies the remote tag. Git and a synchronous project hook need no extra command. Declare asynchronous deployments explicitly, even when a hook starts them. The agent verifies each result before recording it. The last result automatically closes the Cards, comments on and closes delivered issues, releases reservations and ends the phase. Cancelled issues remain open. With issues, a hook or external targets, the tag identifies the delivered version and a subsequent records commit on main closes the work. Trigger deployments on the tag only.

After successful publication and phase closure, the Orchestrator reports the result and automatically archives the owning chat by default. To keep it open for this project, set `"auto_archive": false` inside `workflow` in `kanban-rememory.json`. Set it to `true` or remove the key to restore automatic archiving. The chat stays open if action is pending. If the host cannot archive the chat, the Orchestrator tells you and the publication stands.

Use `kr resume` in the publishing checkout to see missing targets. Retry only failed deliveries. Resume interrupted publication or GitHub cleanup with `kr publish` in that checkout. Older pending tags without a phase approval still require `kr confirm-production v1.2.3 --approval "Production approved" --evidence "Verified all targets"`.

## After publication

The journal shows phase token totals followed by each Card’s share. At publication KR reads local session logs and uses the times of stage changes to assign each Claude Code message or Codex counter increase to the sole active Card. It follows session transfers and uses the assigned Card for a dedicated worktree. Usage outside an active interval or shared by overlapping Cards appears under `Phase only`. The breakdown is included in the totals.

Each host lists the observed models and calls (distinct Claude Code messages or positive Codex counter updates). Input includes uncached tokens, cache reads and, for Claude Code, cache writes. Codex already includes reads in its input counter and does not report writes separately. The cache rate is total cache reads divided by total input for that row. Missing fields and rates with zero input appear as `n/a`.

Attribution uses the timestamp reported by the host. Missing logs, missing counters or an unmatched session ID can leave gaps. An unavailable measurement does not mean zero consumption.

To run project-specific actions, add this entry to `kanban-rememory.json` and commit the script outside the kit.

```json
{
  "hooks": {
    "post_publish": ["node", "scripts/post-publish.mjs"]
  }
}
```

With no hook, nothing extra runs. Use an interpreter and a project-relative script or a directly executable `./script`, followed by any arguments. KR passes the arguments directly without a shell. Review the command, script, dependencies and external actions before approval. Use a tracked regular file without symlinks. KR checks the command and script against the approved revision.

After publishing main and its tag, KR invokes the script once from the main checkout when available or the phase checkout at the tagged revision. Exit zero confirms the script completed. It supplies `KR_SHA` (full published commit), `KR_VERSION` (without the v prefix) and `KR_CARDS` (JSON array of delivered Card IDs excluding cancellations).

A failed hook leaves the release published. KR reports the failure and the three values. Fix the cause and rerun only the script from the main checkout at that revision, substituting the reported values. For example, for version 1.2.3:

```sh
KR_SHA="$(git rev-parse 'v1.2.3^{commit}')" KR_VERSION=1.2.3 KR_CARDS='["CARD-00000217","CARD-00000218"]' node scripts/post-publish.mjs
```

Verify the result, then run `kr confirm-production v1.2.3 --target post_publish --evidence "Verified recovery"` in the phase checkout. KR never reruns a started hook automatically. Check for partial delivery before retrying.
