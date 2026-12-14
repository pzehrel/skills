---
name: t3-handoff-wt-session
description: Only when the user explicitly invokes $t3-handoff-wt-session, hand off a chosen topic or the current discussion to a separate top-level T3 Code thread. T3 creates the worktree and names the branch, the new thread acknowledges receipt and waits for instructions, and the original thread is automatically marked complete once the handoff is verified.
---

# Hand off to a separate worktree

Prepare only one new thread per invocation. Preserve the current checkout and local changes. Do not switch branches, write a handoff file, or start implementation.

## Identify the project and base

Default to the current T3 project. If the user names another project or the current thread is in Scratch, match the target with `t3_project_list` and pass its `projectId`. For multi-repository projects, include the tracked Git directories needed for the handoff in `workspaceStrategy.repositories`, each as `{"path":"directory path"}`. If context and read-only checks leave the target or base unclear, ask only for the missing information.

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

Call `t3_thread_launch` with a short `title`, `generateTitle: false`, a unique `clientRequestId` for this invocation, the prepared `message`, and `workspaceStrategy`. Set `workspaceStrategy.type` to `"worktree"` and supply the chosen base parameters. **Omit `workspaceStrategy.branch` entirely** so T3 names the branch from project settings and the first message. Let T3 create and bind the worktree. Do not create or rename it in the shell.

If the launch response is lost, retry with the original parameters and the same `clientRequestId`. Once you have a `threadId`, verify only that thread and never launch again. Wait for the first turn to end with `t3_thread_wait`, then use `t3_thread_read` to verify the acknowledgment, actual branch, and worktree path. Cross-check with read-only `git worktree list --porcelain` if needed.

## Complete the original thread

Automatically mark the initiating thread as Complete only when both conditions hold.

- You have a usable link to the new thread and have verified its worktree path and branch.
- The new thread's first turn ended successfully, acknowledged receipt, and left the thread waiting for user instructions.

If either condition fails or remains unverified, keep the original thread open and report what failed or still needs verification.

When both hold, make `t3_thread_organize({"action":"settle"})` the last tool call in the original thread. Omit `threadId` and `environmentId` to target only the current thread. Never archive or close the new thread. If the call fails, preserve the handoff and explain the failure without creating another thread.

Return the T3-provided `link` verbatim in the final reply, along with the actual branch name, absolute worktree path, acknowledgment status, and outcome for the original thread. If T3 accepts the request, say that completion was requested for the end of this turn. T3 keeps the original thread active if this turn fails or messages are queued, so never claim completion in advance.
