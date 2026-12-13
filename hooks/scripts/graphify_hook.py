#!/usr/bin/env python3
"""Instalação e gate Graphify para aberturas de PR reconhecidas pelo plugin."""
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# Documentação não é corpus: sua fonte de verdade continua sendo o Scripta.
CODE_EXTENSIONS = {
    ".py", ".php", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".vue", ".svelte",
    ".go", ".rs", ".java", ".kt", ".kts", ".scala", ".rb", ".c", ".h", ".cpp", ".hpp",
    ".cs", ".swift", ".lua", ".sh", ".bash", ".ps1", ".psm1", ".sql", ".tf", ".dart",
    ".html", ".css", ".scss", ".sass", ".less", ".json", ".yaml", ".yml", ".toml", ".ex", ".exs",
}
NON_CODE_EXTENSIONS = {
    ".md", ".markdown", ".rst", ".txt", ".adoc", ".pdf", ".png", ".jpg", ".jpeg", ".gif", ".webp",
    ".ico", ".icns", ".mp3", ".mp4", ".wav", ".ogg", ".zip", ".gz", ".tar", ".7z", ".woff",
    ".woff2", ".ttf", ".otf", ".dic", ".lock", ".sum",
}
NON_CODE_NAMES = {"LICENSE", "NOTICE", "COPYING", "README", "CONTRIBUTING", ".GITATTRIBUTES", ".GITIGNORE", ".GITKEEP", ".NPMIGNORE"}


def is_environment_filename(filename):
    """Match environment-file names without accepting similar prefixes."""
    return re.fullmatch(r"\.env(?:\.[a-z0-9_-]+)*", filename.lower()) is not None


class GateError(Exception):
    pass


def added_line_numbers(root, base_commit, head_commit, relative):
    """Return line numbers added by the committed diff for one path."""
    diff = run(["git", "diff", "--unified=0", "--no-renames", "--no-ext-diff", "--no-textconv",
                base_commit + "..." + head_commit, "--", relative], cwd=root)
    added = set()
    for match in re.finditer(rb"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", diff, re.M):
        start = int(match.group(1))
        count = int(match.group(2) or b"1")
        added.update(range(start, start + count))
    return added


def run(args, cwd=None, timeout=30, env=None):
    result = subprocess.run(args, cwd=cwd, env=env, capture_output=True, timeout=timeout)
    if result.returncode:
        # Não repassar saídas externas: podem conter segredos do projeto.
        raise GateError("Comando de verificação falhou: " + Path(str(args[0])).name)
    return result.stdout


def ensure_graphify():
    for candidate in [shutil.which("graphify"), str(Path.home() / ".local/bin/graphify")]:
        if candidate and Path(candidate).is_file():
            run([candidate, "--version"], timeout=20)
            return candidate
    if os.name == "nt" and ROOT.parent.name == ".gag-dev-team":
        sys.path.insert(0, str(ROOT / "scripts"))
        from project_install import install_graphify
        return install_graphify(ROOT)
    bash = shutil.which("bash")
    if not bash:
        raise GateError("Instalação exige Bash (Linux/WSL ou Git Bash), Python 3.10+ e acesso ao índice de pacotes.")
    output = run([bash, str(ROOT / "hooks/scripts/install-graphify.sh")], timeout=240)
    candidate = output.decode("utf-8").strip()
    if not candidate or not Path(candidate).is_file():
        raise GateError("Instalador não retornou um executável Graphify válido.")
    return candidate


def pr_request(event):
    name = event.get("tool_name", "")
    data = event.get("tool_input") or {}
    if not isinstance(data, dict):
        data = {"command": data} if isinstance(data, str) else {}
    if re.search(r"create_?pull_?request", name, re.I):
        if data.get("state") == "closed":
            return None
        repo = "/".join(str(data.get(k, "")) for k in ("owner", "repo"))
        return {"base": data.get("base"), "head": data.get("head"), "repo": repo,
                "cwd": event.get("cwd")}
    command = data.get("cmd", data.get("command", data.get("code", "")))
    if not isinstance(command, str):
        return None
    if not re.search(r"\bgh(?:\.exe)?\b[\s\S]*\bpr\s+create\b", command):
        # Tentativa reconhecível de usar a API por shell deve seguir o mesmo fluxo.
        if re.search(r"(gh\s+api|curl|requests\.post)[\s\S]*/pulls\b", command):
            raise GateError("Abra o PR com gh pr create em comando isolado para executar o gate Graphify.")
        return None
    # Não interpretar shell, scripts, cd ou comandos compostos como código executável.
    tokens = shlex.split(command)
    if not tokens or Path(tokens[0]).name.lower() not in ("gh", "gh.exe"):
        raise GateError("Execute gh pr create diretamente, em comando isolado, com workdir no worktree da feature.")
    if any(token in (";", "&&", "||", "|") for token in tokens):
        raise GateError("Separe a abertura de PR dos demais comandos e informe workdir explicitamente.")
    if "pr" not in tokens or tokens[tokens.index("pr") + 1:tokens.index("pr") + 2] != ["create"]:
        return None
    options = {}
    for index, token in enumerate(tokens):
        for long, short in [("--base", "-B"), ("--head", "-H"), ("--repo", "-R")]:
            if token in (long, short) and index + 1 < len(tokens):
                options[long] = tokens[index + 1]
            elif token.startswith(long + "="):
                options[long] = token.split("=", 1)[1]
    return {"base": options.get("--base"), "head": options.get("--head"),
            "repo": options.get("--repo"), "cwd": data.get("workdir") or event.get("cwd")}


def repository_slug(remote):
    match = re.search(r"github\.com[:/]([^/]+)/([^/]+?)(?:\.git)?$", remote.strip())
    return "/".join(match.groups()).lower() if match else None


def analyze_pr(request, binary):
    cwd = request.get("cwd")
    if not cwd:
        raise GateError("Não foi possível identificar o worktree do PR.")
    root = Path(run(["git", "rev-parse", "--show-toplevel"], cwd=cwd).decode().strip())
    base = request.get("base")
    if base not in ("stage", "prod", "master"):
        raise GateError("Informe explicitamente o destino stage ou prod na abertura do PR.")
    branch = run(["git", "branch", "--show-current"], cwd=root).decode().strip()
    head = request.get("head") or branch
    if not branch or branch in ("stage", "prod", "master") or head != branch:
        raise GateError("O head do PR deve ser a branch da feature aberta neste worktree.")
    head_commit = run(["git", "rev-parse", "HEAD"], cwd=root).decode().strip()
    remote = run(["git", "remote", "get-url", "origin"], cwd=root).decode().strip()
    slug = repository_slug(remote)
    plugin_master = slug == "lecabe-tech-company/gag-dev-team-plugin" and base == "master"
    if base == "master" and not plugin_master:
        raise GateError("Destino master só é permitido no repositório fonte oficial do plugin.")
    requested_repo = request.get("repo")
    if not slug or (requested_repo and requested_repo.lower().removeprefix("https://github.com/").rstrip("/") != slug):
        raise GateError("O repositório do PR não corresponde ao remoto origin deste worktree.")
    if run(["git", "status", "--porcelain", "--untracked-files=normal"], cwd=root).strip():
        raise GateError("O worktree precisa estar limpo e commitado antes do PR; não serão indexadas mudanças fora do PR.")
    run(["git", "fetch", "origin", base], cwd=root, timeout=60)
    base_ref = "refs/remotes/origin/" + base
    base_commit = run(["git", "rev-parse", "--verify", base_ref], cwd=root).decode().strip()
    merge_base = run(["git", "merge-base", base_commit, head_commit], cwd=root).decode().strip()
    published = run(["git", "ls-remote", "--heads", "origin", "refs/heads/" + branch], cwd=root, timeout=60).decode().split()
    if not published or published[0] != head_commit:
        raise GateError("Publique a branch da feature antes do PR; o head remoto deve coincidir com o commit local.")
    changed = run(["git", "diff", "--name-only", "-z", "--no-renames", base_commit + "..." + head_commit, "--"], cwd=root)
    files = [os.fsdecode(p) for p in changed.split(b"\0") if p]
    if not files:
        raise GateError("Nenhum arquivo alterado em relação ao destino; não há escopo para analisar.")
    code, removed, skipped = [], [], []
    changed_code = []
    sys.path.insert(0, str(ROOT / "hooks/scripts"))
    from english_code import DICTIONARY_SHA256, LanguageCheckError, analyze_changes, is_excluded_path
    # Ler o commit, não arquivos de trabalho; impede seguir symlinks ou exportar segredos.
    tree = run(["git", "ls-tree", "-r", "-z", head_commit], cwd=root)
    modes = {}
    for entry in tree.split(b"\0"):
        if entry:
            metadata, path = entry.split(b"\t", 1)
            modes[os.fsdecode(path)] = metadata.split(b" ", 1)[0]
    with tempfile.TemporaryDirectory(prefix="gag-graphify-pr-") as temp:
        corpus = Path(temp) / "corpus"
        corpus.mkdir()
        extraction_output = Path(temp) / "result"
        base_tree = run(["git", "ls-tree", "-r", "--name-only", "-z", merge_base], cwd=root)
        base_paths = {os.fsdecode(path) for path in base_tree.split(b"\0") if path}
        for relative in files:
            path = Path(relative)
            if path.is_absolute() or ".." in path.parts:
                raise GateError("Caminho inválido no diff do PR.")
            if relative not in modes:
                removed.append(relative)
                continue
            # Third-party vendor/ code is not analyzed for language, neither to block nor to warn.
            if is_excluded_path(relative):
                skipped.append(relative)
                continue
            if modes[relative] not in (b"100644", b"100755"):
                raise GateError(f"Não foi possível verificar idioma do arquivo {relative}: tipo de arquivo não suportado.")
            contents = run(["git", "show", head_commit + ":" + relative], cwd=root)
            suffix = path.suffix.lower()
            has_code_extension = suffix in CODE_EXTENSIONS
            has_shebang = contents.startswith(b"#!")
            is_generated_configuration = path.name in {".env.example", "composer.lock"}
            if is_generated_configuration and not has_code_extension and not has_shebang:
                skipped.append(relative)
                continue
            code_candidate = has_code_extension or modes[relative] == b"100755" or has_shebang
            if is_environment_filename(path.name) and not code_candidate:
                skipped.append(relative)
                continue
            if not code_candidate and (suffix in NON_CODE_EXTENSIONS or path.name.upper() in NON_CODE_NAMES):
                skipped.append(relative)
                continue
            if not code_candidate:
                if b"\0" in contents:
                    skipped.append(relative)
                    continue
                raise GateError(f"Não foi possível verificar idioma do arquivo {relative}: extensão sem analisador.")
            if b"\0" in contents:
                raise GateError(f"Não foi possível verificar idioma do arquivo {relative}: conteúdo binário.")
            try:
                source = contents.decode("utf-8")
            except UnicodeDecodeError as error:
                raise GateError(f"Não foi possível verificar idioma do arquivo {relative}: UTF-8 inválido.") from error
            changed_code.append({
                "path": relative,
                "content": source,
                "added_lines": added_line_numbers(root, merge_base, head_commit, relative),
                "path_changed": relative not in base_paths,
            })
            target = corpus / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(contents)
            code.append(relative)
        try:
            report = analyze_changes(changed_code, graphify_binary=binary)
        except LanguageCheckError as error:
            raise GateError("Verificação de idioma inconclusiva: " + str(error)) from error
        if report.blocking:
            raise GateError("Verificação de idioma reprovada:\n" + "\n".join(report.blocking))
        language_result = {
            "policy": "english-code-v1",
            "dictionary_sha256": DICTIONARY_SHA256,
            "checked": [item["path"] for item in changed_code],
            "warnings": report.warnings,
            "result": "passed",
        }
        output = root / "graphify-out" / "pr-check" / base
        output.mkdir(parents=True, exist_ok=True)
        if code:
            env = dict(os.environ)
            env.pop("GRAPHIFY_OUT", None)
            # Sem LLM, sem credencial e sem publicação em Graphify Cloud.
            run([binary, "extract", str(corpus), "--code-only", "--no-cluster",
                 "--out", str(extraction_output)], cwd=root, timeout=180, env=env)
            generated_graph = extraction_output / "graphify-out" / "graph.json"
            if not generated_graph.is_file():
                raise GateError("Graphify não gerou o grafo dos arquivos alterados.")
            graph = json.loads(generated_graph.read_text(encoding="utf-8"))
            if not isinstance(graph, dict) or not isinstance(graph.get("nodes"), list):
                raise GateError("Grafo retornado pelo Graphify é inválido.")
            graph_file = output / "graph.json"
            # Troca somente prefixos de origem: os arquivos do corpus temporário
            # correspondem exatamente aos caminhos relativos do commit.
            def normalize(value):
                if isinstance(value, str) and value.startswith(str(corpus) + os.sep):
                    return value[len(str(corpus)) + 1:]
                if isinstance(value, list):
                    return [normalize(v) for v in value]
                if isinstance(value, dict):
                    return {k: normalize(v) for k, v in value.items()}
                return value
            graph_file.write_text(json.dumps(normalize(graph), ensure_ascii=False, indent=2), encoding="utf-8")
        else:
            (output / "graph.json").unlink(missing_ok=True)
            graph_file = None
        record = {
            "head": head_commit,
            "base": base, "base_commit": base_commit,
            "analyzed": code, "removed": removed, "skipped": skipped,
            "language": language_result,
            "graph": str(graph_file) if graph_file else None,
        }
        (output / "check.json").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    if run(["git", "rev-parse", "HEAD"], cwd=root).decode().strip() != head_commit:
        raise GateError("O commit mudou durante a análise. Repita antes de abrir o PR.")
    if run(["git", "branch", "--show-current"], cwd=root).decode().strip() != branch:
        raise GateError("A branch mudou durante a análise. Repita antes de abrir o PR.")
    if run(["git", "status", "--porcelain", "--untracked-files=normal"], cwd=root).strip():
        raise GateError("graphify-out/ precisa estar ignorado pelo Git antes de abrir o PR.")
    warnings_text = ""
    if report.warnings:
        warnings_text = " Avisos de idioma (não bloqueiam): " + " | ".join(report.warnings)
    return f"Graphify e idioma inglês pré-PR concluídos: {len(code)} arquivo(s) de código, {len(removed)} remoção(ões), {len(skipped)} fora da indexação. Registro local: {output / 'check.json'}.{warnings_text}"


def respond(event_name, message, deny=False):
    result = {"hookEventName": event_name}
    if deny:
        result.update(permissionDecision="deny", permissionDecisionReason=message)
    else:
        result["additionalContext"] = message
    return {"hookSpecificOutput": result}


def main():
    mode = sys.argv[1]
    event = json.load(sys.stdin)
    if mode == "session":
        if ROOT.parent.name == ".gag-dev-team" and not (ROOT.parent / "scripta-token").is_file():
            print(json.dumps(respond("SessionStart", "Execute gag-dev-team configure e salve a chave Scripta antes de preparar Graphify.")))
            return
        try:
            binary = ensure_graphify()
            message = (
                f"Graphify disponível: {binary}. Para localizar código e relações, use graphify query/path/explain. "
                "Documentação e regras do sistema devem ser pesquisadas no Scripta/renew-it. "
                "Antes de PRs use gh pr create isolado, com base stage ou prod e workdir no worktree da feature. "
                "O hook analisará o diff commitado; mantenha graphify-out/ ignorado pelo Git."
            )
        except (GateError, OSError, subprocess.TimeoutExpired) as error:
            message = "Graphify não ficou disponível. Regularize antes de localizar código ou abrir PRs. " + str(error)
        print(json.dumps(respond("SessionStart", message), ensure_ascii=True))
        return
    try:
        request = pr_request(event)
        if request is None:
            print("{}")
            return
        message = analyze_pr(request, ensure_graphify())
        print(json.dumps(respond("PreToolUse", message), ensure_ascii=True))
    except (GateError, OSError, ValueError, subprocess.TimeoutExpired):
        print(json.dumps(respond(
            "PreToolUse",
            "PR bloqueado: a verificação Graphify não foi concluída. Confirme instalação, worktree limpo, "
            "origin correto, branch publicada com o mesmo commit local, destino explícito stage/prod e graphify-out/ ignorado. "
            "Execute a abertura com gh pr create isolado e workdir no worktree; não contorne o gate.",
            deny=True), ensure_ascii=True))


if __name__ == "__main__":
    main()
