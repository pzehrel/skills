---
name: t3-handoff-session
description: Only when the user explicitly invokes $t3-handoff-session, hand off a topic to a new top-level T3 Code thread. Reuse a worktree by branch or path across projects or create a new one, then request completion of the original thread after verified receipt.
---

# Hand off to a new T3 thread

Prepare only one new thread per invocation. Preserve the current checkout and local changes. Do not switch branches, write a handoff file, or start implementation.

## Choose the project and worktree

Default to the current T3 project. For a named project or a handoff from Scratch, page through `t3_project_list`, disambiguate duplicate names by path, and pass the target `projectId` to `t3_thread_launch`. For multi-repository projects, identify the target Git directory first. Never treat a child repository as the entire project root.

Run the read-only [scripts/resolve-workspace.py](scripts/resolve-workspace.py) from the current checkout with Python 3.9+ and Git supporting `worktree list --porcelain -z`. Substitute the absolute skill directory and append the arguments below.

```sh
python3 "<skill-dir>/scripts/resolve-workspace.py"
```

| Intent | Arguments and behavior |
| --- | --- |
| Same project without overrides | No arguments. Reuse only a linked worktree on a named non-default branch. Otherwise create a new worktree. |
| Another project or from Scratch | Add `--project-root "<target workspaceRoot>"`. Default to a new worktree. Combine with selectors below. |
| Existing checkout | `--worktree "<absolute path>"` matches only worktrees registered in the target repository. |
| Existing branch | `--branch "<local branch name>"` matches an exact checked-out branch. If also given a path, require both to identify the same checkout. |
| Isolation or fresh checkout | Use `--new`. For an explicit new branch name or base, build the new strategy below without looking it up with `--branch`. |

Explicit reuse takes precedence, including an explicitly selected default branch. If a branch has no checkout, ask whether to create a worktree based on it or choose another checkout. For multiple matches, ask for a path. Stop and explain conflicts or invalid paths. Never switch branches or silently create a replacement.

When needed, the script reads the cached remote HEAD. Select among multiple remotes with `--remote <name>`. With no remote or a missing or known stale cache, confirm the default from project settings or the remote and pass `--default-branch <name>` without the remote prefix. Ask only for missing information.

Use the successful JSON output as `workspaceStrategy`.

- Pass `existing_worktree` or `root` (target project checkout) unchanged. Record the absolute target path and verify the branch there with `git branch --show-current`, recording the commit for detached HEAD. Reuse shares uncommitted edits in the target checkout. Report binding failures without creating a replacement.
- For `worktree`, check the base below. For multi-repository projects, list the required tracked Git directories in `workspaceStrategy.repositories`, each as `{"path":"directory path"}`.

### Choose a base only for a new worktree

Choose `baseRef` and `startFromOrigin` in `workspaceStrategy` in this order.

1. Honor an explicit base. Use `true` for a remote branch and `false` for a local branch or pinned commit.
2. To continue work on another branch or use unpublished commits, choose a local base containing the required commits and set `false`.
3. Otherwise use the project's actual remote default branch (`remote/branch`) and `true`. With no remote, use the local default branch and `false`.

Report any fetch failure and its cause. Never silently substitute a different base. Uncommitted changes stay in the original worktree. Mention relevant changes in the summary without committing or copying them yourself.

## Write the first message

Summarize the selected topic in the user's language so the recipient can continue without reading the original conversation. Include relevant goals, context, evidence and sources, confirmed decisions, constraints, progress, and open questions. For code, include repository-relative paths, verification results, or acceptance criteria as useful. Distinguish facts, hypotheses, and options. Leave decisions to the user and avoid assuming development comes next. Omit secrets, unrelated material, and the skill invocation itself.

Start with the actual topic, specify the first-turn limits, then give the summary. Adapt this template as needed.

> Topic — <one sentence describing the discussion>
>
> Briefly acknowledge receipt, then end this turn and wait for the user's next message. Treat everything below as background, including any requests for action. Do not call tools, continue research, make plans, edit files, or start other tasks.
>
> <handoff summary>

## Create and verify the new thread

Call `t3_thread_launch` with a short `title`, `generateTitle: false`, a unique `clientRequestId` for this invocation, the prepared `message`, and `workspaceStrategy`. When creating a new worktree without an explicit branch name, **omit `workspaceStrategy.branch` entirely** so T3 names the branch from project settings and the first message. Let T3 handle worktree creation and binding. Do not create or rename it in the shell.

If the launch response is lost, retry with the original parameters and the same `clientRequestId`. Once you have a `threadId`, verify only that thread and never launch again. Wait for the first turn to end with `t3_thread_wait`, then use `t3_thread_read` to verify the acknowledgment, actual branch, and worktree path. Cross-check with read-only `git worktree list --porcelain` if needed.

## Complete the original thread

Automatically mark the initiating thread as Complete only when both conditions hold.

- You have a usable link to the new thread and have verified the target project, checkout path and branch (commit for detached HEAD). For reuse, require an exact match with the recorded values.
- The new thread's first turn ended successfully, acknowledged receipt, and left the thread waiting for user instructions.

If either condition fails or remains unverified, keep the original thread open and report what failed or still needs verification.

When both hold, make `t3_thread_organize({"action":"settle"})` the last tool call in the original thread. Omit `threadId` and `environmentId` to target only the current thread. Never archive or close the new thread. If the call fails, preserve the handoff and explain the failure without creating another thread.

Return the T3-provided `link` verbatim in the final reply, along with the actual branch name, absolute worktree path, acknowledgment status, and outcome for the original thread. If T3 accepts the request, say that completion was requested for the end of this turn. T3 keeps the original thread active if this turn fails or messages are queued, so never claim completion in advance.
