#!/usr/bin/env python3
"""Autocommit do vault Obsidian do usuário.

Separa mudanças em dois commits:
- dados do vault: mensagem fixa com timestamp
- estrutura do vault: mensagem gerada por IA a partir do diff staged

Quando configurado com --push, sincroniza com o GitHub após os commits:
- git pull --rebase origin <branch>
- git push origin <branch>
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import subprocess
import sys
from pathlib import Path

DATA_MESSAGE_PREFIX = "dados: atualiza notas do vault em"
STRUCTURE_FALLBACK_MESSAGE = "chore: atualiza estrutura do vault"
ALLOWED_TYPES = ("feat", "fix", "docs", "chore")
MAX_DIFF_CHARS = 60_000


class GitError(RuntimeError):
    pass


def run(cmd: list[str], *, cwd: Path, check: bool = True, input_text: str | None = None) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        cmd,
        cwd=cwd,
        input=input_text,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if check and result.returncode != 0:
        raise GitError(
            f"Comando falhou ({result.returncode}): {' '.join(cmd)}\n"
            f"STDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
        )
    return result


def git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return run(["git", *args], cwd=repo, check=check)


def repo_root(start: Path) -> Path:
    result = run(["git", "rev-parse", "--show-toplevel"], cwd=start, check=True)
    return Path(result.stdout.strip()).resolve()


def parse_status_z(output: str) -> list[tuple[str, str]]:
    """Retorna pares (status_xy, path) a partir de git status --porcelain=v1 -z.

    Para renames/copies, usa o destino novo como path classificável.
    """
    items = output.split("\0")
    changes: list[tuple[str, str]] = []
    i = 0
    while i < len(items):
        item = items[i]
        i += 1
        if not item:
            continue
        status = item[:2]
        path = item[3:]
        if status[0] in {"R", "C"} or status[1] in {"R", "C"}:
            if i < len(items) and items[i]:
                path = items[i]
                i += 1
        changes.append((status, path))
    return changes


def changed_files(repo: Path) -> list[tuple[str, str]]:
    result = git(repo, "status", "--porcelain=v1", "-z")
    return parse_status_z(result.stdout)


def has_staged_changes(repo: Path) -> bool:
    result = git(repo, "diff", "--cached", "--quiet", check=False)
    return result.returncode == 1


def classify(path: str) -> str:
    if path in {"AGENTS.md", "CLAUDE.md"}:
        return "structure"

    structure_prefixes = (
        "Templates/",
        "Bases/",
        "docs/",
        "scripts/",
        ".claude/skills/",
    )
    if path.startswith(structure_prefixes):
        return "structure"

    data_prefixes = (
        "References/",
        "Attachments/",
        "Categorias/",
    )
    if path.startswith(data_prefixes):
        return "data"

    if "/" not in path and path.endswith(".md"):
        return "data"

    return "unknown"


def unique_paths(changes: list[tuple[str, str]], kind: str) -> list[str]:
    paths = sorted({path for _, path in changes if classify(path) == kind})
    return paths


def stage_paths(repo: Path, paths: list[str]) -> None:
    if not paths:
        return
    git(repo, "add", "--", *paths)


def staged_has_diff(repo: Path) -> bool:
    result = git(repo, "diff", "--cached", "--quiet", check=False)
    return result.returncode == 1


def commit(repo: Path, message: str) -> None:
    git(repo, "commit", "-m", message)


def current_branch(repo: Path) -> str:
    result = git(repo, "branch", "--show-current")
    return result.stdout.strip() or "HEAD"


def resolve_branch(repo: Path, branch_arg: str | None) -> str:
    return branch_arg or current_branch(repo)


def pull_rebase(repo: Path, remote: str, branch: str) -> None:
    git(repo, "pull", "--rebase", remote, branch)
    print(f"Pull/rebase concluído: {remote} {branch}")


def push(repo: Path, remote: str, branch: str) -> None:
    git(repo, "push", remote, branch)
    print(f"Push concluído: {remote} {branch}")


def data_commit_message(now: dt.datetime | None = None) -> str:
    now = now or dt.datetime.now()
    return f"{DATA_MESSAGE_PREFIX} {now:%Y-%m-%d %H:%M}"


def read_prompt(repo: Path, prompt_path: str | None) -> str:
    if prompt_path:
        path = Path(prompt_path).expanduser()
        if not path.is_absolute():
            path = repo / path
    else:
        path = repo / ".claude/skills/autocommit-vault/prompts/commit-estrutura.md"
    return path.read_text(encoding="utf-8")


def staged_context(repo: Path) -> dict[str, str]:
    files = git(repo, "diff", "--cached", "--name-status").stdout.strip()
    stat = git(repo, "diff", "--cached", "--stat").stdout.strip()
    diff = git(repo, "diff", "--cached", "--unified=3").stdout
    if len(diff) > MAX_DIFF_CHARS:
        diff = diff[:MAX_DIFF_CHARS] + "\n\n[diff truncado por tamanho]"
    return {
        "CHANGED_FILES": files or "(nenhum)",
        "DIFF_STAT": stat or "(sem estatísticas)",
        "DIFF": diff or "(diff vazio)",
    }


def render_prompt(template: str, context: dict[str, str]) -> str:
    prompt = template
    for key, value in context.items():
        prompt = prompt.replace("{{" + key + "}}", value)
    return prompt


def call_ai(prompt: str, ai_command: list[str], repo: Path) -> str:
    result = run([*ai_command, prompt], cwd=repo, check=True)
    return result.stdout.strip()


def clean_commit_message(text: str) -> str:
    line = ""
    for candidate in text.strip().splitlines():
        candidate = candidate.strip()
        if candidate:
            line = candidate
            break

    line = line.strip().strip('"').strip("'").strip("`").strip()
    line = re.sub(r"^[-*]\s+", "", line)
    line = re.sub(r"\s+", " ", line)

    if line.endswith("."):
        line = line[:-1].rstrip()

    if len(line) > 120:
        line = line[:120].rstrip()

    pattern = r"^(" + "|".join(ALLOWED_TYPES) + r"): .+"
    if not re.match(pattern, line):
        return STRUCTURE_FALLBACK_MESSAGE
    return line


def generate_structure_message(repo: Path, *, prompt_path: str | None, ai_command: list[str], no_ai: bool) -> str:
    if no_ai:
        return STRUCTURE_FALLBACK_MESSAGE

    try:
        template = read_prompt(repo, prompt_path)
        prompt = render_prompt(template, staged_context(repo))
        raw = call_ai(prompt, ai_command, repo)
        return clean_commit_message(raw)
    except Exception as exc:  # noqa: BLE001 - fallback deliberado para automação de backup
        print(f"Aviso: falha ao gerar mensagem com IA; usando fallback. Erro: {exc}", file=sys.stderr)
        return STRUCTURE_FALLBACK_MESSAGE


def print_plan(changes: list[tuple[str, str]]) -> None:
    groups = {
        "dados": unique_paths(changes, "data"),
        "estrutura": unique_paths(changes, "structure"),
        "desconhecidos": unique_paths(changes, "unknown"),
    }
    for label, paths in groups.items():
        print(f"\n{label} ({len(paths)}):")
        for path in paths:
            print(f"  - {path}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Autocommit do vault Obsidian do usuário")
    parser.add_argument("--repo", default=".", help="Caminho do repo/vault")
    parser.add_argument("--dry-run", action="store_true", help="Mostra plano sem stage/commit/pull/push")
    parser.add_argument(
        "--push",
        action="store_true",
        help="Após commitar, faz git pull --rebase e git push para o remoto",
    )
    parser.add_argument("--pull", action="store_true", help="Faz git pull --rebase sem exigir push")
    parser.add_argument("--remote", default="origin", help="Remoto usado para pull/push")
    parser.add_argument("--branch", help="Branch usado para pull/push; padrão: branch atual")
    parser.add_argument("--no-ai", action="store_true", help="Não chama IA para mensagem de estrutura")
    parser.add_argument("--allow-staged", action="store_true", help="Permite rodar com mudanças já staged")
    parser.add_argument("--prompt", help="Caminho alternativo para prompt de estrutura")
    parser.add_argument(
        "--ai-command",
        nargs="+",
        default=["hermes", "chat", "-Q", "-q"],
        help="Comando usado para gerar mensagem. O prompt será passado como último argumento.",
    )
    args = parser.parse_args(argv)

    repo = repo_root(Path(args.repo).expanduser().resolve())
    os.chdir(repo)
    sync_requested = args.pull or args.push
    sync_branch = resolve_branch(repo, args.branch) if sync_requested else ""

    if has_staged_changes(repo) and not args.allow_staged and not args.dry_run:
        print(
            "Abortando: já existem mudanças staged. "
            "Rode com --allow-staged apenas se quiser permitir mistura com stage manual.",
            file=sys.stderr,
        )
        return 2

    changes = changed_files(repo)
    if not changes:
        print("Nada para commitar.")
        if sync_requested and not args.dry_run:
            pull_rebase(repo, args.remote, sync_branch)
            if args.push:
                push(repo, args.remote, sync_branch)
        elif sync_requested and args.dry_run:
            print(f"Sincronização: faria pull/rebase{' e push' if args.push else ''} em {args.remote} {sync_branch}")
        return 0

    print_plan(changes)

    data_paths = unique_paths(changes, "data")
    structure_paths = unique_paths(changes, "structure")
    unknown_paths = unique_paths(changes, "unknown")

    if unknown_paths:
        print("\nAviso: arquivos desconhecidos não serão commitados automaticamente.", file=sys.stderr)

    if args.dry_run:
        if data_paths:
            print(f"\nMensagem de dados: {data_commit_message()}")
        if structure_paths:
            print("Mensagem de estrutura: seria gerada pela IA a partir do diff staged")
        if sync_requested:
            print(f"Sincronização: faria pull/rebase{' e push' if args.push else ''} em {args.remote} {sync_branch}")
        return 0

    commits_made = 0

    if data_paths:
        stage_paths(repo, data_paths)
        if staged_has_diff(repo):
            message = data_commit_message()
            commit(repo, message)
            commits_made += 1
            print(f"Commit de dados criado: {message}")

    if structure_paths:
        stage_paths(repo, structure_paths)
        if staged_has_diff(repo):
            message = generate_structure_message(
                repo,
                prompt_path=args.prompt,
                ai_command=args.ai_command,
                no_ai=args.no_ai,
            )
            commit(repo, message)
            commits_made += 1
            print(f"Commit de estrutura criado: {message}")

    if commits_made == 0:
        print("Nenhum commit criado.")

    if sync_requested:
        pull_rebase(repo, args.remote, sync_branch)
        if args.push:
            push(repo, args.remote, sync_branch)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
