#!/usr/bin/env python3
"""REALITY 2059 Hermes Roblox harness; Python stdlib only (3.10+).

Offline-safe by default. A model is contacted ONLY with `task --execute --ack-billing`.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

ROOT_EXCLUDES = {".git", ".roblox-harness", ".hermes-roblox", "node_modules", ".vscode", ".idea", "target", "dist", "build", "venv", ".venv", "__pycache__", "Packages", "_Index"}
EXTENSIONS = {".luau", ".lua"}
SCHEMA = 1
DEFAULTS: dict[str, Any] = {
    "version": 1,
    "project_name": "REALITY 2059",
    "max_file_bytes": 350000,
    "max_context_chars": 6000,
    "max_index_files": 12000,
    "exclude_dirs": [],
    "max_turns": {"fast": 4, "balanced": 8, "deep": 12},
    "routes": {
        "fast": {"provider": "", "model": ""},
        "balanced": {"provider": "", "model": ""},
        "deep": {"provider": "", "model": ""},
    },
}
SIGNALS = [
    ("RunService loop", re.compile(r"\b(?:Heartbeat|RenderStepped|Stepped|PreSimulation|PostSimulation)\s*:\s*Connect\s*\(", re.I)),
    ("unbounded loop", re.compile(r"\bwhile\s+true\s+do\b", re.I)),
    ("workspace descendants", re.compile(r"\b(?:workspace|game\.Workspace)\s*:\s*GetDescendants\s*\(", re.I)),
    ("network remote", re.compile(r"\b(?:FireServer|FireClient|FireAllClients|InvokeServer|OnServerEvent)\b")),
    ("pathfinding", re.compile(r"\b(?:PathfindingService|ComputeAsync|CreatePath)\b")),
    ("physics", re.compile(r"\b(?:Touched|GetPartsInPart|GetPartBoundsInBox)\b")),
]
SAFE_EXTENSIONS = {".luau", ".lua"}
STOPWORDS = {"para", "que", "con", "los", "las", "del", "una", "por", "and", "the", "this", "from", "quiero", "hacer", "necesito", "mejorar", "revisar", "script", "scripts", "roblox", "studio", "juego", "archivo", "sistema", "funcion", "function"}


def atomic_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", suffix=".json", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def load_json(path: Path, default: Any) -> Any:
    try:
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)
    except (OSError, ValueError):
        return default


def state_dir(project: Path) -> Path:
    folder = project / ".hermes-roblox"
    folder.mkdir(parents=True, exist_ok=True)
    ignore = folder / ".gitignore"
    if not ignore.exists():
        ignore.write_text("*\n!.gitignore\n", encoding="utf-8")
    return folder


def config_path(project: Path) -> Path:
    return project / ".roblox-harness" / "config.json"


def config(project: Path) -> dict[str, Any]:
    import copy
    merged = copy.deepcopy(DEFAULTS)
    user = load_json(config_path(project), {})
    if isinstance(user, dict):
        for key in ("project_name", "max_file_bytes", "max_context_chars", "max_index_files", "version"):
            if key in user:
                merged[key] = user[key]
        for key in ("routes", "max_turns"):
            if isinstance(user.get(key), dict):
                merged[key].update(user[key])
        if isinstance(user.get("exclude_dirs"), list):
            merged["exclude_dirs"] = [str(d) for d in user["exclude_dirs"] if isinstance(d, str) and d]
    return merged


def safe_project(project_arg: str) -> Path:
    root = Path(project_arg).expanduser().resolve()
    if not root.is_dir():
        raise ValueError(f"Directorio del proyecto inexistente: {root}")
    return root


def iter_scripts(root: Path, max_files: int, extra_excludes: list[str] | None = None):
    count = 0
    excludes = ROOT_EXCLUDES | set(extra_excludes or [])
    # os.walk does not follow symlink directories by default.
    for base, dirs, files in os.walk(root, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d not in excludes and not d.startswith(".git") and not (Path(base) / d).is_symlink())
        for name in sorted(files):
            path = Path(base) / name
            if path.suffix.lower() not in EXTENSIONS or path.is_symlink():
                continue
            if count >= max_files:
                raise RuntimeError(f"Límite de {max_files} scripts alcanzado; reduce el alcance")
            count += 1
            yield path


def basic_scan(content: str) -> tuple[list[str], list[dict[str, Any]]]:
    symbols = []
    findings = []
    sym_re = re.compile(r"^\s*(?:(?:local|export)\s+)?(?:function\s+|[A-Za-z_][\w.]*\s*=\s*function\s*\(?)([\w:.]*)", re.I)
    for n, line in enumerate(content.splitlines(), 1):
        m = sym_re.match(line)
        if m and m.group(1) and len(symbols) < 35:
            symbols.append(m.group(1))
        if line.lstrip().startswith("--"):
            continue
        for label, pattern in SIGNALS:
            if pattern.search(line):
                if len(findings) < 50:
                    findings.append({"line": n, "signal": label})
    return symbols, findings


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as src:
        for block in iter(lambda: src.read(65536), b""):
            h.update(block)
    return h.hexdigest()


def build_index(root: Path, force: bool = False) -> tuple[dict[str, Any], dict[str, int]]:
    cfg = config(root)
    target = state_dir(root) / "index.json"
    prior = load_json(target, {"files": {}})
    previous = prior.get("files", {}) if isinstance(prior, dict) else {}
    if not isinstance(previous, dict):
        previous = {}
    result = {}
    reused = 0
    scanned = 0
    skipped = 0
    for path in iter_scripts(root, int(cfg["max_index_files"]), cfg.get("exclude_dirs")):
        rel = path.relative_to(root).as_posix()
        st = path.stat()
        old = previous.get(rel, {})
        if st.st_size > int(cfg["max_file_bytes"]):
            skipped += 1
            continue
        if not force and old.get("size") == st.st_size and old.get("mtime_ns") == st.st_mtime_ns and old.get("sha256"):
            result[rel] = old
            reused += 1
            continue
        data = path.read_text(encoding="utf-8", errors="replace")
        symbols, findings = basic_scan(data)
        result[rel] = {"size": st.st_size, "mtime_ns": st.st_mtime_ns, "sha256": sha256(path), "lines": len(data.splitlines()), "symbols": symbols, "signals": findings}
        scanned += 1
    index = {"schema": SCHEMA, "files": result}
    atomic_json(target, index)
    return index, {"indexed": len(result), "scanned": scanned, "reused": reused, "skipped_oversize": skipped, "removed": len(set(previous) - set(result))}


def keywords(message: str) -> list[str]:
    # Uses a character-based tokenizer that handles Spanish accents.
    words = re.findall(r"[\wÀ-ÿ]{3,}", message.lower())
    return [word for word in dict.fromkeys(words) if word not in STOPWORDS][:30]


def rank_files(index: dict[str, Any], task: str, count: int = 8) -> list[tuple[str, dict[str, Any], float]]:
    words = keywords(task)
    matches = []
    for name, entry in index.get("files", {}).items():
        stem = name.lower()
        symbols = " ".join(entry.get("symbols", [])).lower()
        signals = " ".join(f["signal"] for f in entry.get("signals", [])).lower()
        score = sum((5 if word in stem else 0) + (3 if word in symbols else 0) + (1 if word in signals else 0) for word in words)
        # Domain keyword matching improves recall without reading source text.
        category = [
            ("npc", ("npc", "ai", "path", "enemy", "bot")),
            ("anim", ("anim", "rig", "motion")),
            ("map", ("map", "world", "terrain", "stream")),
            ("vehicle", ("vehicle", "car", "auto", "drive")),
            ("remote", ("remote", "network", "server", "client")),
        ]
        for phrase, aliases in category:
            if phrase in task.lower() and any(alias in stem for alias in aliases):
                score += 3
        if score:
            matches.append((name, entry, score))
    matches.sort(key=lambda row: (-row[2], row[0]))
    return matches[:count]


def context_for_task(root: Path, task: str, limit: int, snippets: bool = False) -> str:
    index, _ = build_index(root)
    matches = rank_files(index, task)
    lines = [f"Proyecto: {config(root)['project_name']}", f"Tarea: {task}", f"Total scripts indexados: {len(index['files'])}"]
    if not matches:
        lines += ["Sin coincidencias claras en nombres/símbolos. Usa script_search/grep de Studio MCP o busca manualmente; no leas todo el repositorio."]
    else:
        lines += ["Archivos candidatos (no equivalen a pruebas de causa raíz):"]
        for name, entry, _score in matches:
            symbols = ", ".join(entry.get("symbols", [])[:7]) or "—"
            sig = ", ".join(dict.fromkeys(f["signal"] for f in entry.get("signals", [])[:5])) or "—"
            lines.append(f"- {name} [{entry['lines']} líneas]; símbolos: {symbols}; señales estáticas: {sig}")
            if snippets:
                # Small excerpts; never export full files unless they are genuinely short.
                findings = entry.get("signals", [])[:3]
                if findings:
                    raw = (root / name).read_text(encoding="utf-8", errors="replace").splitlines()
                    for match in findings:
                        at = int(match["line"])
                        from_line, to_line = max(1, at-1), min(len(raw), at+1)
                        for k in range(from_line, to_line + 1):
                            lines.append(f"    {name}:{k} {raw[k-1][:160]}")
    result = "\n".join(lines)
    # Hard character budget; do not exceed even if filename/task is enormous.
    return result[:max(160, limit)]


def route_task(task: str, override: str = "auto") -> dict[str, Any]:
    if override != "auto":
        level = override
        cause = "selección manual"
    else:
        import unicodedata

        def fold(text: str) -> str:
            # Accent-insensitive matching: "replicacion" == "replicación".
            return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")

        low = fold(task)
        complex_tokens = ("arquitectura", "todo el mapa", "todo el juego", "multisistema", "replicación", "replication", "memory leak", "microprofiler", "intermitente", "concurrencia", "persistencia", "migrar todo", "optimizar todo", "bottleneck")
        easy_tokens = ("renombra", "renombrar", "explica", "comenta", "formatea", "formatear", "buscar", "ubicar", "documenta", "typo")
        medium_tokens = ("optimiza", "depura", "refactoriza", "corrige", "implementa", "arregla", "npc", "animación", "módulo", "sistema", "lag", "fps")
        complex_tokens = tuple(fold(t) for t in complex_tokens)
        easy_tokens = tuple(fold(t) for t in easy_tokens)
        medium_tokens = tuple(fold(t) for t in medium_tokens)
        if any(term in low for term in complex_tokens) or (len(task) > 650 and any(t in low for t in medium_tokens)):
            level = "deep"
            cause = "riesgo/alcance complejo"
        elif len(task) < 180 and any(term in low for term in easy_tokens) and not any(t in low for t in medium_tokens):
            level = "fast"
            cause = "cambio localizado"
        elif any(term in low for term in medium_tokens) or len(task) > 180:
            level = "balanced"
            cause = "tarea de desarrollo"
        else:
            level = "fast"
            cause = "solicitud breve"
    return {"route": level, "reason": cause, "max_subagents_recommended": 0 if level != "deep" else 2, "status": "heurística local, no selección confirmada del proveedor"}


def installed_command(name: str) -> str | None:
    return shutil.which(name)


def run_cmd(args: list[str], cwd: Path, timeout: int = 12) -> dict[str, Any]:
    try:
        cp = subprocess.run(args, cwd=str(cwd), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", timeout=timeout, shell=False)
        return {"returncode": cp.returncode, "output": cp.stdout[-5000:]}
    except (OSError, subprocess.TimeoutExpired) as error:
        return {"returncode": -1, "output": str(error)}


def doctor(root: Path) -> dict[str, Any]:
    executables = {name: (installed_command(name) is not None) for name in ("hermes", "claude", "git", "rojo", "stylua", "selene")}
    git = run_cmd(["git", "status", "--porcelain"], root) if executables["git"] else {"returncode": -1, "output": "git no instalado"}
    version = run_cmd(["hermes", "--version"], root) if executables["hermes"] else {"returncode": -1, "output": "Hermes no instalado"}
    mcp_file = (Path(os.environ.get("LOCALAPPDATA", "")) / "Roblox" / "mcp.bat") if os.name == "nt" else None
    return {"project": str(root), "python": sys.version.split()[0], "executables": executables, "hermes_version": version["output"].strip()[:500], "git": {"available": git["returncode"] == 0, "dirty": bool(git["output"].strip()) if git["returncode"] == 0 else None, "changes_preview": git["output"].splitlines()[:7] if git["returncode"] == 0 else []}, "script_sync": "No verificable sin abrir Roblox Studio", "studio_mcp_batch_exists": mcp_file.is_file() if mcp_file is not None else None, "project_instructions": (root / ".hermes.md").is_file()}


def check_local(root: Path, run_linters: bool = False) -> dict[str, Any]:
    index, stats = build_index(root)
    summary: dict[str, Any] = {"index": stats, "static_signals": [], "checks": {}, "runtime_studio_tested": False}
    for name, entry in index["files"].items():
        for sig in entry.get("signals", []):
            if sig["signal"] in {"RunService loop", "unbounded loop", "workspace descendants"}:
                summary["static_signals"].append({"file": name, **sig})
    summary["static_signals"] = summary["static_signals"][:100]
    if installed_command("git"):
        res = run_cmd(["git", "diff", "--check", "--"], root, timeout=30)
        summary["checks"]["git_diff_check"] = {"status": "pass" if res["returncode"] == 0 else "skip" if "not a git repository" in res["output"] else "fail", "output": res["output"][:1000]}
    if run_linters:
        # Lint tools are opt-in; avoid passing large files beyond command-line limits.
        files = list(index["files"].keys())[:200]
        for exe, prefix in (("stylua", ["stylua", "--check"]), ("selene", ["selene"])):
            if not installed_command(exe):
                summary["checks"][exe] = {"status": "skip", "detail": "herramienta no instalada"}
                continue
            if not files:
                summary["checks"][exe] = {"status": "skip", "detail": "sin archivos Luau"}
                continue
            results = [run_cmd(prefix + files[n:n+20], root, timeout=50) for n in range(0, len(files), 20)]
            failed = [r for r in results if r["returncode"] != 0]
            summary["checks"][exe] = {"status": "fail" if failed else "pass", "output": "\n".join(r["output"] for r in failed)[:2000], "files_checked": len(files), "partial": len(index["files"]) > len(files)}
    return summary


def metrics_path(root: Path) -> Path:
    return state_dir(root) / "performance.csv"


def add_metric(root: Path, scenario: str, fps: float, frame_ms: float, memory_mb: float, ping_ms: float, notes: str) -> dict[str, Any]:
    if not scenario.strip() or any(not (0 <= value <= 1_000_000) for value in (fps, frame_ms, memory_mb, ping_ms)):
        raise ValueError("Escenario obligatorio; métricas no negativas y finitas")
    from math import isfinite
    if not all(isfinite(value) for value in (fps, frame_ms, memory_mb, ping_ms)):
        raise ValueError("Métricas deben ser finitas")
    target = metrics_path(root)
    cols = ["timestamp_utc", "scenario", "fps", "frame_ms", "memory_mb", "ping_ms", "notes"]
    item = {"timestamp_utc": dt.datetime.now(dt.timezone.utc).isoformat(), "scenario": scenario[:100], "fps": fps, "frame_ms": frame_ms, "memory_mb": memory_mb, "ping_ms": ping_ms, "notes": notes[:300]}
    with target.open("a", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=cols)
        if target.stat().st_size == 0:
            writer.writeheader()
        writer.writerow(item)
    return item


def metric_summary(root: Path) -> dict[str, Any]:
    target = metrics_path(root)
    if not target.exists():
        return {"samples": 0, "scenarios": {}}
    with target.open("r", encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    groups: dict[str, list[dict[str, str]]] = {}
    for r in rows:
        groups.setdefault(r["scenario"], []).append(r)
    summary = {}
    for scenario, items in groups.items():
        summary[scenario] = {"samples": len(items), "mean_fps": round(sum(float(x["fps"]) for x in items) / len(items), 2), "mean_frame_ms": round(sum(float(x["frame_ms"]) for x in items) / len(items), 2), "mean_memory_mb": round(sum(float(x["memory_mb"]) for x in items) / len(items), 2)}
    return {"samples": len(rows), "scenarios": summary, "note": "Mediciones ingresadas manualmente; no son capturas instrumentadas automáticamente"}


def model_routes(root: Path) -> dict[str, Any]:
    return config(root)["routes"]


def set_model_route(root: Path, route: str, provider: str, model: str) -> None:
    if route not in ("fast", "balanced", "deep"):
        raise ValueError("Ruta no válida")
    if provider and not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,80}", provider):
        raise ValueError("Proveedor inválido")
    if model and (len(model) > 180 or any(x in model for x in ("\x00", "\n", "\r"))):
        raise ValueError("Modelo inválido")
    file = config_path(root)
    raw = load_json(file, {})
    if not isinstance(raw, dict):
        raw = {}
    raw.setdefault("routes", {})[route] = {"provider": provider, "model": model}
    atomic_json(file, raw)


def task_run(root: Path, task: str, mode: str, max_chars: int, execute: bool, ack_billing: bool) -> int:
    decision = route_task(task, mode)
    level = decision["route"]
    cfg = config(root)
    model_route = cfg["routes"].get(level, {})
    if not isinstance(model_route, dict):
        model_route = {}
    brief = context_for_task(root, task, max_chars, snippets=False)
    print(f"RUTA: {level.upper()} | Motivo: {decision['reason']}")
    print(f"MODELO: {model_route.get('provider') or 'Hermes actual'} / {model_route.get('model') or 'predeterminado'}")
    print(f"CONTEXTO: {len(brief)} caracteres; aprox. {len(brief)//4} tokens (estimación, no uso real)")
    print("--- CONTEXTO SELECTIVO ---\n" + brief + "\n-------------------------")
    if not execute:
        print("MODO SEGURO: no se llamó a ningún LLM. Para ejecutar: task \"...\" --execute --ack-billing")
        return 0
    if not ack_billing:
        print("BLOQUEADO: falta --ack-billing; la autenticación no demuestra que el costo esté incluido.", file=sys.stderr)
        return 3
    if not installed_command("hermes"):
        print("Hermes no está en PATH", file=sys.stderr)
        return 4
    instructions = [
        "Eres el agente de desarrollo Roblox de este repositorio. Las reglas de .hermes.md tienen prioridad.",
        "Inspecciona antes de cambiar; no publiques, no borres ni sobrescribas cambios locales sin permiso.",
        "Utiliza Roblox Studio MCP si está conectado. Usa studio_id correcto. Si no está, trabaja sobre scripts sincronizados a disco.",
        "No inventes resultados de playtest, MicroProfiler o lint. Al finalizar informa validación real y pendientes.",
        "No llames subagentes para tareas fáciles; para tareas profundas como máximo dos y solo si hay justificación.",
        f"Ruta de trabajo sugerida: {level}. Evita repetir lectura de todo el proyecto.",
        "Contexto indexado (solo pistas; confirma con inspección directa):",
        brief,
    ]
    tmpfile = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".txt", prefix="hermes-task-", dir=state_dir(root), delete=False) as file:
            tmpfile = Path(file.name)
            file.write("\n\n".join(instructions))
        args = ["hermes", "chat", "--oneshot", "--query-file", str(tmpfile), "--max-turns", str(min(20, max(1, int(cfg["max_turns"][level]))))]
        if model_route.get("provider"):
            args.extend(["--provider", model_route["provider"]])
        if model_route.get("model"):
            args.extend(["--model", model_route["model"]])
        print("Iniciando Hermes con consulta explícitamente autorizada. Puede consumir límites o generar cargos.")
        rc = subprocess.run(args, cwd=str(root), shell=False).returncode
        logpath = state_dir(root) / "runs.jsonl"
        with logpath.open("a", encoding="utf-8") as log:
            log.write(json.dumps({"time": dt.datetime.now(dt.timezone.utc).isoformat(), "task_sha256": hashlib.sha256(task.encode()).hexdigest(), "route": level, "status": rc, "provider": model_route.get("provider") or "configured", "usage": "unknown"}, ensure_ascii=False) + "\n")
        return rc
    finally:
        if tmpfile and tmpfile.exists():
            tmpfile.unlink()


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Harness de Roblox Studio para Hermes; operación offline por defecto.")
    parser.add_argument("--project", default=".", help="Raíz real del proyecto Roblox")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor", help="Comprobar dependencias sin modificar el proyecto")
    ix = sub.add_parser("index", help="Indexar scripts incrementalmente")
    ix.add_argument("--force", action="store_true")
    con = sub.add_parser("context", help="Extraer contexto relevante sin enviar todo el código")
    con.add_argument("task")
    con.add_argument("--snippets", action="store_true")
    con.add_argument("--max-chars", type=int, default=None)
    rt = sub.add_parser("route", help="Clasificar complejidad offline")
    rt.add_argument("task")
    rt.add_argument("--mode", choices=["auto", "fast", "balanced", "deep"], default="auto")
    chk = sub.add_parser("check", help="Chequeos estáticos; no equivalen a playtest")
    chk.add_argument("--lint", action="store_true")
    sub.add_parser("test", help="Ejecutar unit tests offline del harness")
    mod = sub.add_parser("models", help="Ver o cambiar rutas de modelos (sin autenticar)")
    modsub = mod.add_subparsers(dest="model_action", required=True)
    modsub.add_parser("list")
    setp = modsub.add_parser("set")
    setp.add_argument("route", choices=["fast", "balanced", "deep"])
    setp.add_argument("--provider", default="", help="Ej. anthropic; vacío=usar Hermes actual")
    setp.add_argument("--model", default="", help="ID exacto; vacío=usar modelo actual")
    met = sub.add_parser("metrics", help="Registrar mediciones reales observadas en Studio")
    metsub = met.add_subparsers(dest="metrics_action", required=True)
    add = metsub.add_parser("add")
    add.add_argument("--scenario", required=True)
    for key in ("fps", "frame-ms", "memory-mb", "ping-ms"):
        add.add_argument("--" + key, required=True, type=float)
    add.add_argument("--notes", default="")
    metsub.add_parser("summary")
    task = sub.add_parser("task", help="Plan local por defecto; invocar Hermes solo con autorización explícita")
    task.add_argument("task")
    task.add_argument("--mode", choices=["auto", "fast", "balanced", "deep"], default="auto")
    task.add_argument("--max-chars", type=int, default=None)
    task.add_argument("--execute", action="store_true")
    task.add_argument("--ack-billing", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv if argv is not None else sys.argv[1:])
    try:
        root = safe_project(args.project)
        if args.command == "doctor":
            result = doctor(root)
        elif args.command == "index":
            _, result = build_index(root, args.force)
        elif args.command == "context":
            print(context_for_task(root, args.task, max(160, min(25000, args.max_chars if args.max_chars is not None else int(config(root)["max_context_chars"]))), args.snippets))
            return 0
        elif args.command == "route":
            result = route_task(args.task, args.mode)
        elif args.command == "check":
            result = check_local(root, args.lint)
            atomic_json(state_dir(root) / "last-check.json", result)
        elif args.command == "models":
            if args.model_action == "set":
                set_model_route(root, args.route, args.provider, args.model)
            result = model_routes(root)
        elif args.command == "metrics":
            if args.metrics_action == "add":
                result = add_metric(root, args.scenario, args.fps, args.frame_ms, args.memory_mb, args.ping_ms, args.notes)
            else:
                result = metric_summary(root)
        elif args.command == "task":
            return task_run(root, args.task, args.mode, max(160, min(25000, args.max_chars if args.max_chars is not None else int(config(root)["max_context_chars"]))), args.execute, args.ack_billing)
        elif args.command == "test":
            suite = Path(__file__).with_name("tests")
            return subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", str(suite), "-v"], cwd=str(Path(__file__).parent), shell=False).returncode
        else:
            raise ValueError("Subcomando desconocido")
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, RuntimeError, OSError, KeyError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
