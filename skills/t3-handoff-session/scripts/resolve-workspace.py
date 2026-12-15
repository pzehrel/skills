#!/usr/bin/env python3
import argparse
import json
import os
from pathlib import Path
import subprocess


def git(*args, optional=False):
    result = subprocess.run(["git", *args], capture_output=True, text=True)
    if optional and result.returncode == 1:
        return None
    if result.returncode:
        raise ValueError(result.stderr.strip() or f"git {args[0]} failed / Git 命令失败")
    return result.stdout.removesuffix("\n")


def select_existing(project, worktree, branch):
    # Match whole Git refs and NUL-delimited paths, including spaces and newlines.
    # 完整匹配 Git 引用和以 NUL 分隔的路径，支持空格和换行。
    records = git("worktree", "list", "--porcelain", "-z").split("\0\0")
    if project is None:
        project = Path(records[0].split("\0", 1)[0].removeprefix("worktree ")).resolve()
    matches = []
    for record in filter(None, records):
        fields = {key: value for key, _, value in (item.partition(" ") for item in record.split("\0"))}
        if "bare" in fields or "prunable" in fields:
            continue
        path = Path(fields["worktree"]).resolve()
        if worktree is not None and path != worktree:
            continue
        if branch is not None and fields.get("branch") != "refs/heads/" + branch:
            continue
        if path.is_dir():
            matches.append(path)

    if not matches:
        if worktree is not None and branch is not None:
            raise ValueError("Worktree and branch do not match / 工作树与分支不匹配或不存在")
        raise ValueError("No matching checkout / 没有匹配的已检出工作树")
    if len(matches) > 1:
        raise ValueError(f"Specify --worktree / 请指定工作树路径 {matches}")
    path = matches[0]
    # Reject stale entries whose paths now point to another repository.
    # 拒绝路径已被其他仓库占用的过期记录。
    top = git("-C", path, "rev-parse", "--show-toplevel")
    common = git("-C", path, "rev-parse", "--path-format=absolute", "--git-common-dir")
    if Path(top).resolve() != path or Path(common).resolve() != Path(git("rev-parse", "--git-common-dir")).resolve():
        raise ValueError("Stale worktree / 工作树记录已失效")
    if branch is not None and git("-C", path, "branch", "--show-current") != branch:
        raise ValueError("Branch changed / 分支已变更")
    if path == project:
        return {"type": "root"}
    return {"type": "existing_worktree", "worktreePath": str(path)}


def resolve(args):
    remote, default = args.remote, args.default_branch
    if args.project_root is not None:
        os.chdir(args.project_root)
    root = Path(git("rev-parse", "--show-toplevel")).resolve()
    if args.project_root is not None and root != Path.cwd():
        raise ValueError("Expected project checkout root / 请指定项目检出根目录")
    if args.worktree is not None or args.branch is not None:
        if args.new:
            raise ValueError("Cannot reuse with --new / 新建与复用冲突")
        project = root if args.project_root else None
        path = args.worktree.expanduser().resolve() if args.worktree is not None else None
        return select_existing(project, path, args.branch)

    remotes = git("remote").splitlines()
    if remote is not None and remote not in remotes:
        raise ValueError("Unknown remote / 未知远端")
    if not remote and len(remotes) > 1:
        raise ValueError("Specify --remote / 请指定远端 --remote")
    if remotes:
        remote = remote or remotes[0]
        prefix = f"refs/remotes/{remote}/"
        if default is None:
            target = git("symbolic-ref", "-q", prefix + "HEAD", optional=True)
            if target and target.startswith(prefix):
                default = target[len(prefix):]
    if not default:
        raise ValueError("Specify --default-branch / 请指定默认分支 --default-branch")
    git("check-ref-format", "refs/heads/" + default)
    if not remote and git("show-ref", "--verify", "--quiet", "refs/heads/" + default,
                          optional=True) is None:
        raise ValueError("Missing local default branch / 本地默认分支不存在")

    # A linked worktree has a private Git directory and a shared common directory.
    # 附加工作树的独立 Git 目录与共享目录不同。
    git_dir = Path(git("rev-parse", "--git-dir")).resolve()
    common = Path(git("rev-parse", "--git-common-dir")).resolve()
    head = git("symbolic-ref", "-q", "HEAD", optional=True)
    if (not args.new and args.project_root is None and git_dir != common and head
            and head.startswith("refs/heads/") and head != "refs/heads/" + default):
        return {"type": "existing_worktree", "worktreePath": str(root)}
    return {"type": "worktree", "baseRef": f"{remote}/{default}" if remote else default,
            "startFromOrigin": bool(remote)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Resolve T3 workspace / 确定 T3 工作树")
    parser.add_argument("--project-root", type=Path, help="Target project checkout / 目标项目检出根目录")
    parser.add_argument("--worktree", type=Path, help="Existing checkout path / 已有工作树路径")
    parser.add_argument("--branch", help="Checked-out local branch / 已检出的本地分支")
    parser.add_argument("--new", action="store_true", help="Force a new worktree / 另建工作树")
    parser.add_argument("--remote", help="Project remote / 项目远端名")
    parser.add_argument("--default-branch", help="Default branch without remote / 不含远端名的默认分支")
    args = parser.parse_args()
    try:
        print(json.dumps(resolve(args), ensure_ascii=False))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
