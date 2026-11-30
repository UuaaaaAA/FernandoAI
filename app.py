"""Fernando AI v0.4: local agent with explicit modes, project notes and observation."""
from __future__ import annotations

import json
import os
import queue
import hashlib
import subprocess
import threading
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext, simpledialog, ttk
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
import webbrowser
from desktop_observe import open_windows, capture_desktop
from vision_local import VISION_MODEL, encode_image, vision_payload, vision_diagnostics

MODEL = os.environ.get("FERNANDO_AI_MODEL", "qwen2.5:3b")
API_URL = "http://127.0.0.1:11434/api/chat"
MAX_STEPS = 12
MAX_BYTES = 150_000
MAX_EMPTY_RETRIES = 2
MODES = ("Conversar", "Executar")
TOOLS = [
    {"type": "function", "name": "list_files", "description": "List files inside the selected workspace.", "parameters": {"type": "object", "properties": {"path": {"type": "string", "description": "Relative folder; '.' for root"}}, "required": ["path"], "additionalProperties": False}},
    {"type": "function", "name": "read_file", "description": "Read a UTF-8 file in the workspace (max 150 KB).", "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"], "additionalProperties": False}},
    {"type": "function", "name": "write_file", "description": "Create or replace a UTF-8 text file inside the workspace. Replacement always needs approval.", "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}}, "required": ["path", "content"], "additionalProperties": False}},
    {"type": "function", "name": "run_command", "description": "Run an explicit executable with argument list within workspace; requires user approval every time; no shell.", "parameters": {"type": "object", "properties": {"argv": {"type": "array", "items": {"type": "string"}}}, "required": ["argv"], "additionalProperties": False}},
    {"type": "function", "name": "open_url", "description": "Open an http/https URL in default browser; requires user approval.", "parameters": {"type": "object", "properties": {"url": {"type": "string"}}, "required": ["url"], "additionalProperties": False}},
]


def safe_path(root: Path, relative: str) -> Path:
    """Accept relative paths or absolute paths *inside* workspace, never outside."""
    if not isinstance(relative, str) or not relative.strip() or "\x00" in relative:
        raise ValueError("Caminho inválido.")
    p = Path(relative)
    base = root.resolve(strict=True)
    # On Windows a rooted path without drive (\\folder) can be ambiguous.
    if p.root and not p.is_absolute():
        raise ValueError("Caminho incompleto ou inválido.")
    target = (p if p.is_absolute() else base / p).resolve()
    if not target.is_relative_to(base):
        raise ValueError("Acesso fora da pasta de trabalho bloqueado.")
    return target


def state_file() -> Path:
    base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / ".fernando-ai"))
    return base / "FernandoAI" / "state.json"


def load_state(filename: Path) -> dict:
    try:
        if filename.stat().st_size > 2_000_000:
            return {}
        data = json.loads(filename.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_state(filename: Path, workspace: Path, history: list, model: str, projects: dict | None = None, project: str = "Geral") -> None:
    filename.parent.mkdir(parents=True, exist_ok=True)
    temp = filename.with_suffix(".tmp")
    temp.write_text(json.dumps({"workspace": str(workspace), "history": history[-60:], "model": model, "projects": projects or {}, "project": project}, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(filename)


def compact_action(name: str, args: dict) -> str:
    """Avoid echoing full file contents in the visible action log."""
    if name == "write_file":
        return f"write_file: path={args.get('path', '?')!r}, texto={len(str(args.get('content', '')))} caracteres"
    return f"{name}: {json.dumps(args, ensure_ascii=False)[:350]}"


def action_fingerprint(name: str, arguments: dict) -> str:
    """Stable identity for duplicate prevention within one user request."""
    raw = json.dumps({"name": name, "arguments": arguments}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def safe_projects(raw: object) -> dict[str, list[str]]:
    if not isinstance(raw, dict):
        return {}
    cleaned = {}
    for name, notes in list(raw.items())[:25]:
        if isinstance(name, str) and isinstance(notes, list):
            cleaned[name[:80]] = [s[:2000] for s in notes[-30:] if isinstance(s, str)]
    return cleaned


def api_response(payload: dict, stop: threading.Event, timeout: int = 180) -> dict:
    if stop.is_set():
        raise InterruptedError("Tarefa interrompida.")
    data = json.dumps(payload).encode("utf-8")
    req = Request(API_URL, data=data, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urlopen(req, timeout=timeout) as res:
            return json.load(res)
    except HTTPError as exc:
        detail = exc.read(1200).decode("utf-8", errors="replace")
        raise RuntimeError(f"Erro API {exc.code}: {detail}") from exc
    except URLError as exc:
        raise RuntimeError(f"Sem ligação ao Ollama local ({exc.reason}). Instala/inicia o Ollama e executa: ollama pull {payload['model']}") from exc


def ollama_tools() -> list[dict]:
    return [{"type": "function", "function": {"name": t["name"], "description": t["description"], "parameters": t["parameters"]}} for t in TOOLS]


def parse_tool_calls(message: dict) -> list[tuple[str, dict]]:
    result = []
    for call in message.get("tool_calls") or []:
        func = call.get("function") or {}
        arguments = func.get("arguments", {})
        if isinstance(arguments, str):
            arguments = json.loads(arguments)
        if not isinstance(arguments, dict):
            raise ValueError("Argumentos da ferramenta inválidos.")
        result.append((func.get("name", ""), arguments))
    return result


class FernandoAI:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Fernando AI — v0.5.1 · Visão local")
        self.root.geometry("940x710")
        self.events: queue.Queue = queue.Queue()
        self.stop = threading.Event()
        self.busy = False
        self.state_path = state_file()
        saved = load_state(self.state_path)
        self.workspace = Path.home() / "FernandoAI-Workspace"
        self.workspace.mkdir(exist_ok=True)
        saved_folder = saved.get("workspace")
        previous_folder = Path(saved_folder) if isinstance(saved_folder, str) and saved_folder.strip() else None
        if previous_folder and previous_folder.is_dir():
            self.workspace = previous_folder.resolve()
        previous_history = saved.get("history", [])
        self.history = previous_history[-60:] if isinstance(previous_history, list) else []
        self.projects = safe_projects(saved.get("projects"))
        self.project_name = saved.get("project", "Geral") if isinstance(saved.get("project"), str) else "Geral"

        top = tk.Frame(root, padx=12, pady=10)
        top.pack(fill="x")
        self.folder_label = tk.Label(top, text=f"Pasta autorizada: {self.workspace}", anchor="w")
        self.folder_label.pack(side="left", fill="x", expand=True)
        tk.Button(top, text="Escolher pasta", command=self.choose_folder).pack(side="right")

        model_row = tk.Frame(root, padx=12, pady=4)
        model_row.pack(fill="x")
        tk.Label(model_row, text="Modelo Ollama:").pack(side="left")
        self.model_var = tk.StringVar(value=saved.get("model", MODEL) if isinstance(saved.get("model"), str) else MODEL)
        tk.Entry(model_row, textvariable=self.model_var, width=28).pack(side="left", padx=8)
        tk.Button(model_row, text="Testar ligação", command=self.check_ollama).pack(side="left")

        actions_row = tk.Frame(root, padx=12, pady=4)
        actions_row.pack(fill="x")
        tk.Label(actions_row, text="Modo:").pack(side="left")
        self.mode_var = tk.StringVar(value="Conversar")
        ttk.Combobox(actions_row, textvariable=self.mode_var, values=MODES, state="readonly", width=12).pack(side="left", padx=5)
        tk.Label(actions_row, text="Projeto:").pack(side="left", padx=(12, 3))
        self.project_var = tk.StringVar(value=self.project_name)
        tk.Entry(actions_row, textvariable=self.project_var, width=20).pack(side="left")
        tk.Button(actions_row, text="Guardar nota", command=self.remember_note).pack(side="left", padx=5)
        tk.Button(actions_row, text="Janelas", command=self.show_windows).pack(side="left", padx=5)
        tk.Button(actions_row, text="Capturar ecrã", command=self.screenshot).pack(side="left")

        vision_row = tk.Frame(root, padx=12, pady=4)
        vision_row.pack(fill="x")
        tk.Label(vision_row, text="Modelo de visão:").pack(side="left")
        self.vision_model_var = tk.StringVar(value=VISION_MODEL)
        tk.Entry(vision_row, textvariable=self.vision_model_var, width=25).pack(side="left", padx=8)
        tk.Button(vision_row, text="Testar visão", command=self.check_vision).pack(side="left")
        tk.Button(vision_row, text="Analisar imagem local", command=self.analyze_image).pack(side="left", padx=8)

        self.chat = scrolledtext.ScrolledText(root, wrap="word", state="disabled", font=("Segoe UI", 10), padx=12, pady=12)
        self.chat.pack(fill="both", expand=True, padx=12, pady=5)
        self.entry = tk.Text(root, height=4, font=("Segoe UI", 10))
        self.entry.pack(fill="x", padx=12, pady=5)
        self.entry.bind("<Control-Return>", lambda _e: self.send())
        controls = tk.Frame(root, padx=12, pady=8)
        controls.pack(fill="x")
        self.send_btn = tk.Button(controls, text="Enviar (Ctrl+Enter)", command=self.send, width=22)
        self.send_btn.pack(side="left")
        tk.Button(controls, text="PARAR", fg="red", command=self.cancel, width=14).pack(side="left", padx=8)
        tk.Button(controls, text="Apagar memória", command=self.clear_history).pack(side="right")
        self.status = tk.Label(root, text="Pronto · nenhuma ação fora da pasta sem confirmação", anchor="w", padx=12)
        self.status.pack(fill="x", pady=5)
        self.log("Sistema", "Fernando AI v0.5.1 · Contexto visual de 8192 tokens e imagens reduzidas a 768 px. Capturas só são analisadas após autorização. Sem controlo de rato ou teclado.")
        if self.history:
            self.log("Sistema", f"Memória recuperada: {len(self.history)} mensagens do agente. A pasta de trabalho anterior foi restaurada, se disponível.")
        self.root.after(100, self.drain)

    def check_ollama(self):
        if self.busy:
            return
        selected = self.model_var.get().strip()
        def worker():
            try:
                with urlopen("http://127.0.0.1:11434/api/tags", timeout=5) as response:
                    models = [m.get("name", "") for m in json.load(response).get("models", [])]
                if selected in models:
                    msg = f"Ollama ativo. Modelo {selected} instalado."
                else:
                    msg = f"Ollama ativo, mas '{selected}' não está instalado. Executa no PowerShell: ollama pull {selected}\nModelos disponíveis: {', '.join(models) or '(nenhum)'}"
            except Exception as exc:
                msg = f"Ollama não está acessível: {exc}. Instala-o em https://ollama.com/download/windows"
            self.events.put(("log", "Ligação local", msg))
        threading.Thread(target=worker, daemon=True).start()

    def check_vision(self):
        if self.busy:
            return
        selected = self.vision_model_var.get().strip()
        def worker():
            try:
                with urlopen("http://127.0.0.1:11434/api/tags", timeout=5) as response:
                    models = [m.get("name", "") for m in json.load(response).get("models", [])]
                msg = (f"Modelo de visão {selected} instalado." if selected in models
                       else f"Modelo de visão não instalado. No PowerShell: ollama pull {selected}")
            except Exception as exc:
                msg = f"Não foi possível consultar o Ollama: {exc}"
            self.events.put(("log", "Visão", msg))
        threading.Thread(target=worker, daemon=True).start()

    def analyze_image(self):
        if self.busy:
            return
        initial = self.workspace / "capturas"
        path = filedialog.askopenfilename(
            parent=self.root,
            initialdir=str(initial if initial.is_dir() else self.workspace),
            title="Seleciona uma imagem para análise local",
            filetypes=[("Imagens", "*.png *.jpg *.jpeg *.webp *.bmp"), ("Todos os ficheiros", "*.*")],
        )
        if not path:
            return
        question = simpledialog.askstring("Pergunta visual", "O que queres saber sobre esta imagem?", initialvalue="Descreve as janelas e os elementos visíveis no ecrã, sem inventar texto ilegível.", parent=self.root)
        if question is None or not question.strip():
            return
        model = self.vision_model_var.get().strip()
        if not model:
            messagebox.showerror("Modelo em falta", "Escolhe um modelo de visão Ollama instalado.")
            return
        if not messagebox.askyesno("Autorizar análise visual", f"Permites enviar esta imagem APENAS ao Ollama local (127.0.0.1) para análise?\n\n{path}\n\nA imagem pode conter informações sensíveis. Não será enviada a uma API externa por este programa."):
            return
        self.stop.clear()
        self.busy = True
        self.send_btn.config(state="disabled")
        self.status.config(text="Visão local · a analisar imagem…")
        self.log("Visão", f"Análise autorizada para: {Path(path).name}. Modelo: {model}.")
        threading.Thread(target=self.vision_worker, args=(Path(path), question.strip(), model), daemon=True).start()

    def vision_worker(self, path: Path, question: str, model: str):
        try:
            encoded = encode_image(path)
            payload = vision_payload(model, question, encoded)
            self.events.put(("log", "Visão", "A analisar imagem reduzida com contexto 8192. Pode demorar alguns minutos devido ao processamento CPU/GPU."))
            result = api_response(payload, self.stop, timeout=300)
            if self.stop.is_set():
                raise InterruptedError("Análise visual interrompida.")
            answer = str(result.get("message", {}).get("content") or "").strip()
            if not answer:
                self.events.put(("log", "Diagnóstico", "Resposta vazia; " + vision_diagnostics(result) + ". A tentar uma resposta curta uma única vez…"))
                payload["messages"][1]["content"] = "Descreve a imagem em uma ou duas frases curtas, sem raciocínio extenso."
                payload["options"]["num_predict"] = 1024
                result = api_response(payload, self.stop, timeout=300)
                if self.stop.is_set():
                    raise InterruptedError("Análise visual interrompida.")
                answer = str(result.get("message", {}).get("content") or "").strip()
                if not answer:
                    raise RuntimeError("O Ollama voltou a responder sem texto final. " + vision_diagnostics(result) + ". Tenta uma imagem simples e confirma ollama ps.")
            self.events.put(("log", "Fernando AI — Visão", answer))
            self.events.put(("log", "Diagnóstico", vision_diagnostics(result)))
            self.events.put(("summary", "Análise visual concluída · nenhuma ação no Windows"))
        except Exception as exc:
            self.events.put(("log", "Erro de visão", str(exc)))
            self.events.put(("summary", "Análise visual não concluída"))
        finally:
            self.events.put(("finished",))

    def log(self, author: str, msg: str):
        self.chat.config(state="normal")
        self.chat.insert("end", f"[{datetime.now():%H:%M:%S}] {author}:\n{msg}\n\n")
        self.chat.see("end")
        self.chat.config(state="disabled")

    def choose_folder(self):
        if self.busy:
            return
        value = filedialog.askdirectory(initialdir=str(self.workspace))
        if value:
            self.workspace = Path(value).resolve()
            self.folder_label.config(text=f"Pasta autorizada: {self.workspace}")
            self.history.clear()
            self.log("Sistema", f"Pasta alterada para {self.workspace}. Histórico do agente reiniciado.")
            self.persist()

    def persist(self):
        try:
            save_state(self.state_path, self.workspace, self.history, self.model_var.get(), self.projects, self.project_var.get().strip() or "Geral")
        except OSError as exc:
            self.log("Aviso", f"Não foi possível guardar a memória local: {exc}")

    def remember_note(self):
        if self.busy:
            return
        name = self.project_var.get().strip()[:80] or "Geral"
        note = simpledialog.askstring("Memória do projeto", f"Que informação queres guardar em '{name}'? (máx. 2000 caracteres)", parent=self.root)
        if not note or not note.strip():
            return
        notes = self.projects.setdefault(name, [])
        notes.append(note.strip()[:2000])
        self.projects[name] = notes[-30:]
        self.persist()
        self.log("Memória", f"Nota guardada em '{name}'. Não foi alterado nenhum ficheiro do projeto.")

    def show_windows(self):
        if self.busy:
            return
        if not messagebox.askyesno("Observar janelas", "Permites consultar os títulos das janelas abertas neste Windows? Os títulos podem conter informação pessoal."):
            return
        def worker():
            try:
                names = open_windows()
                result = "Janelas visíveis:\n" + "\n".join(f"• {name}" for name in names)
            except Exception as exc:
                result = f"Erro: {exc}"
            self.events.put(("log", "Observação", result))
        threading.Thread(target=worker, daemon=True).start()

    def screenshot(self):
        if self.busy:
            return
        if not messagebox.askyesno("Capturar ecrã", "Permites guardar uma captura de TODOS os ecrãs na pasta capturas do projeto? Pode incluir dados pessoais. Não será enviada para a IA."):
            return
        folder = self.workspace
        def worker():
            try:
                result = f"Captura guardada localmente: {capture_desktop(folder)}. Para interpretar a captura, seleciona 'Analisar imagem local' (modelo de visão separado)."
            except Exception as exc:
                result = f"Erro de captura: {exc}"
            self.events.put(("log", "Observação", result))
        threading.Thread(target=worker, daemon=True).start()

    def clear_history(self):
        if not self.busy:
            if not messagebox.askyesno("Apagar memória", "Apagar histórico e TODAS as notas dos projetos? Esta ação não pode ser desfeita."):
                return
            self.history.clear()
            self.projects.clear()
            self.persist()
            self.log("Sistema", "Memória e notas locais apagadas. O texto já visível nesta janela mantém-se até fechares a aplicação.")

    def send(self):
        prompt = self.entry.get("1.0", "end").strip()
        if not prompt or self.busy:
            return
        model = self.model_var.get().strip()
        if not model:
            messagebox.showerror("Modelo em falta", "Introduz o nome de um modelo Ollama instalado.")
            return
        self.entry.delete("1.0", "end")
        self.log("Tu", prompt)
        self.stop.clear()
        self.busy = True
        self.send_btn.config(state="disabled")
        self.status.config(text="A executar tarefa · aguarda pela resposta do modelo…")
        project = self.project_var.get().strip()[:80] or "Geral"
        notes = self.projects.get(project, [])[:]
        mode = self.mode_var.get()
        threading.Thread(target=self.agent, args=(prompt, model, self.workspace, mode, project, notes), daemon=True).start()

    def cancel(self):
        self.stop.set()
        self.log("Sistema", "Paragem solicitada. Uma geração local já iniciada poderá continuar até devolver resposta (limite 180 segundos).")

    def request_approval(self, summary: str) -> bool:
        result = {"approved": False}
        ready = threading.Event()
        self.events.put(("approve", summary, result, ready))
        while not ready.wait(0.1):
            if self.stop.is_set():
                return False
        return result["approved"] and not self.stop.is_set()

    def act(self, name: str, args: dict, workspace: Path) -> str:
        if self.stop.is_set():
            return "ERRO: Tarefa interrompida."
        if name == "list_files":
            folder = safe_path(workspace, args["path"])
            if not folder.is_dir():
                raise ValueError("Não é uma pasta.")
            return json.dumps([{"name": p.name, "directory": p.is_dir()} for p in sorted(folder.iterdir())[:150]], ensure_ascii=False)
        if name == "read_file":
            file = safe_path(workspace, args["path"])
            if not file.is_file() or file.stat().st_size > MAX_BYTES:
                raise ValueError("Ficheiro inexistente ou demasiado grande (150 KB).")
            return file.read_text(encoding="utf-8")
        if name == "write_file":
            file = safe_path(workspace, args["path"])
            content = args["content"]
            if len(content.encode("utf-8")) > MAX_BYTES:
                raise ValueError("Conteúdo demasiado grande (150 KB).")
            if file.exists() and not self.request_approval(f"SUBSTITUIR ficheiro existente?\n{file}"):
                return "RECUSADO: substituição não autorizada."
            if self.stop.is_set():
                return "ERRO: Tarefa interrompida."
            file.parent.mkdir(parents=True, exist_ok=True)
            # Check again after parent creation; protects against escaping via changed symlinks.
            if safe_path(workspace, args["path"]) != file:
                raise ValueError("Caminho alterado durante a operação.")
            file.write_text(content, encoding="utf-8")
            if file.read_text(encoding="utf-8") != content:
                return "ERRO: o conteúdo gravado não corresponde ao original."
            return f"Guardado e verificado: {file.relative_to(workspace.resolve(strict=True))} ({len(content)} caracteres)."
        if name == "run_command":
            argv = args["argv"]
            if not isinstance(argv, list) or not argv or len(argv) > 30 or any(not isinstance(a, str) or len(a) > 500 for a in argv):
                raise ValueError("Argumentos inválidos.")
            if not self.request_approval("Executar comando local? (Pode alterar ficheiros fora da pasta.)\n\n" + json.dumps(argv, ensure_ascii=False)):
                return "RECUSADO: comando não autorizado."
            if self.stop.is_set():
                return "ERRO: Tarefa interrompida."
            proc = subprocess.Popen(argv, cwd=workspace, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True, errors="replace", shell=False)
            try:
                output, _ = proc.communicate(timeout=25)
            except subprocess.TimeoutExpired:
                proc.kill()
                output, _ = proc.communicate()
                return "TEMPO ESGOTADO: comando terminado.\n" + output[:5000]
            return f"Código de saída: {proc.returncode}\n" + output[:6000]
        if name == "open_url":
            url = args["url"]
            if not isinstance(url, str) or not url.startswith(("https://", "http://")) or len(url) > 2000:
                raise ValueError("URL inválido.")
            if not self.request_approval(f"Abrir endereço no navegador?\n{url}"):
                return "RECUSADO: URL não autorizado."
            if self.stop.is_set():
                return "ERRO: Tarefa interrompida."
            webbrowser.open(url)
            return "Endereço enviado ao navegador."
        return "ERRO: ferramenta desconhecida."

    def agent(self, prompt: str, model: str, workspace: Path, mode: str = "Executar", project: str = "Geral", notes: list[str] | None = None):
        try:
            instructions = ("És Fernando AI, assistente em português de Portugal. Trabalhas exclusivamente na pasta indicada para operações de ficheiros. "
                            "Nas ferramentas de ficheiros prefere caminhos RELATIVOS, como 'teste.txt'. Caminhos absolutos só são válidos dentro da pasta autorizada. "
                            "Só faz alterações quando o utilizador as pede explicitamente. Declara factos verificáveis, sem inventar ações concluídas. "
                            "Pede ferramentas quando necessário, executa passos curtos e NUNCA declares sucesso após um erro ou recusa. "
                            "Após cada ferramenta, continua a tarefa até concluir todos os passos, ou explica precisamente o que falta. "
                            "A ferramenta write_file verifica automaticamente o conteúdo após guardar. "
                            "Comandos podem afetar o computador inteiro e requerem autorização humana. Não peças segredos nem chaves de API. "
                            f"Pasta de trabalho: {workspace}. Projeto selecionado: {project}. "
                            f"Notas do projeto: {json.dumps((notes or [])[-30:], ensure_ascii=False)}. "
                            f"Máximo {MAX_STEPS} rondas de ferramentas por pedido.")
            if mode == "Conversar":
                instructions += " Estás em MODO CONVERSAR: não há ferramentas disponíveis; responde apenas por texto. Não afirmes ter alterado o computador."
            messages = [{"role": "system", "content": instructions}] + self.history + [{"role": "user", "content": prompt}]
            empty_retries = 0
            actions = 0
            failures = 0
            previous_results: dict[str, str] = {}
            repeats = 0
            for step in range(MAX_STEPS):
                if self.stop.is_set():
                    raise InterruptedError("Tarefa interrompida.")
                self.events.put(("status", f"A executar · etapa {step+1}/{MAX_STEPS} · {actions} ações"))
                payload = {"model": model, "messages": messages, "tools": ollama_tools() if mode == "Executar" else [], "stream": False, "options": {"num_ctx": 8192}}
                result = api_response(payload, self.stop)
                message = result.get("message", {})
                calls = parse_tool_calls(message) if mode == "Executar" else []
                messages.append(message)
                if not calls:
                    answer = message.get("content", "").strip()
                    if not answer and empty_retries < MAX_EMPTY_RETRIES:
                        empty_retries += 1
                        self.events.put(("log", "Sistema", "O modelo devolveu uma resposta vazia; a pedir continuação…"))
                        messages.append({"role": "user", "content": "Continua a tarefa. Se já terminaste, confirma o resultado por escrito. Se falta algum passo, usa a ferramenta apropriada. Não respondas em branco."})
                        continue
                    if not answer:
                        answer = "O modelo não produziu uma resposta final após duas tentativas. Consulta o último resultado das ferramentas acima; o trabalho pode estar incompleto."
                    if failures:
                        answer += f"\n\nAviso: houve {failures} ação(ões) com erro ou recusa. Confirma o que ficou por fazer."
                    self.history = messages[1:][-60:]
                    self.events.put(("log", "Fernando AI", answer or "Sem resposta do modelo."))
                    self.events.put(("summary", f"Tarefa terminada · {actions} ações · {failures} erros/recusas"))
                    break
                loop_detected = False
                for name, arguments in calls:
                    if self.stop.is_set():
                        raise InterruptedError("Tarefa interrompida.")
                    # Equivalent relative and absolute paths refer to one resource.
                    normalized = dict(arguments)
                    if name in ("read_file", "write_file", "list_files") and isinstance(normalized.get("path"), str):
                        try:
                            normalized["path"] = str(safe_path(workspace, normalized["path"]))
                        except ValueError:
                            pass
                    fingerprint = action_fingerprint(name, normalized)
                    if fingerprint in previous_results and name in ("read_file", "list_files", "write_file"):
                        repeats += 1
                        outcome = "AÇÃO JÁ EXECUTADA NESTE PEDIDO. Resultado anterior:\n" + previous_results[fingerprint]
                        self.events.put(("log", "Anti-repetição", f"{name} repetida: execução evitada ({repeats}/2)."))
                        messages.append({"role": "tool", "tool_name": name, "content": outcome[:10000]})
                        if repeats >= 2:
                            loop_detected = True
                            break
                        continue
                    self.events.put(("log", "Ação", compact_action(name, arguments)))
                    try:
                        outcome = self.act(name, arguments, workspace)
                    except Exception as exc:
                        outcome = f"ERRO: {exc}"
                    actions += 1
                    if outcome.startswith(("ERRO:", "RECUSADO:", "TEMPO ESGOTADO:")):
                        failures += 1
                    previous_results[fingerprint] = outcome
                    self.events.put(("log", "Resultado", outcome[:1500]))
                    messages.append({"role": "tool", "tool_name": name, "content": outcome[:10000]})
                if loop_detected:
                    self.history = messages[1:][-60:]
                    self.events.put(("log", "Sistema", "O agente repetiu a mesma ação. Interrompi o ciclo para evitar trabalho desnecessário. Consulta os resultados já apresentados; a tarefa pode estar incompleta."))
                    self.events.put(("summary", f"Ciclo repetitivo interrompido · {actions} ações reais"))
                    break
            else:
                self.history = messages[1:][-60:]
                self.events.put(("log", "Sistema", "Limite de passos atingido. Envia uma nova instrução para continuar."))
                self.events.put(("summary", f"Pausa: limite de {MAX_STEPS} etapas · {actions} ações"))
        except Exception as exc:
            self.events.put(("log", "Erro", str(exc)))
            self.events.put(("summary", "Tarefa interrompida ou falhou"))
        finally:
            self.events.put(("finished",))

    def drain(self):
        try:
            while True:
                item = self.events.get_nowait()
                if item[0] == "log":
                    self.log(item[1], item[2])
                elif item[0] == "status":
                    self.status.config(text=item[1])
                elif item[0] == "summary":
                    self.status.config(text=item[1])
                elif item[0] == "approve":
                    _, summary, result, ready = item
                    result["approved"] = messagebox.askyesno("Confirmar ação sensível", summary)
                    ready.set()
                elif item[0] == "finished":
                    self.busy = False
                    self.send_btn.config(state="normal")
                    self.persist()
        except queue.Empty:
            pass
        self.root.after(100, self.drain)


if __name__ == "__main__":
    gui = tk.Tk()
    FernandoAI(gui)
    gui.mainloop()
