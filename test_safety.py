import tempfile
import unittest
import queue
import threading
from pathlib import Path
from unittest.mock import patch
from app import FernandoAI, safe_path, ollama_tools, parse_tool_calls, load_state, save_state, action_fingerprint, safe_projects
from vision_local import VISION_MODEL, VISION_CONTEXT, MAX_IMAGE_EDGE, vision_payload, encode_image, vision_diagnostics


class SafetyTests(unittest.TestCase):
    def test_vision_payload_is_local_chat_format(self):
        data = vision_payload(VISION_MODEL, "O que aparece?", "BASE64_TESTE")
        self.assertEqual(data["model"], "qwen3-vl:2b")
        self.assertEqual(data["messages"][1]["images"], ["BASE64_TESTE"])
        self.assertEqual(data["stream"], False)
        self.assertNotIn("tools", data)
        self.assertEqual(data["options"]["num_ctx"], 8192)
        self.assertEqual(data["options"]["num_predict"], 768)

    def test_vision_runtime_diagnostics(self):
        self.assertIn("tokens de entrada: 4106", vision_diagnostics({"prompt_eval_count": 4106, "eval_count": 0, "done_reason": "stop"}))
        self.assertNotIn("pensamento secreto", vision_diagnostics({"thinking": "pensamento secreto"}))

    def test_vision_empty_response_retry_succeeds(self):
        fake = type("Agent", (), {})()
        fake.stop = threading.Event()
        fake.events = queue.Queue()
        replies = [
            {"message": {"role": "assistant", "content": ""}, "prompt_eval_count": 4106},
            {"message": {"role": "assistant", "content": "Vejo um Explorador de Ficheiros."}, "eval_count": 10},
        ]
        with patch("app.encode_image", return_value="BASE64_TESTE"), patch("app.api_response", side_effect=replies) as mocked:
            FernandoAI.vision_worker(fake, Path("teste.png"), "O que aparece?", "qwen3-vl:2b")
        self.assertEqual(mocked.call_count, 2)
        self.assertEqual(mocked.call_args.args[0]["options"]["num_ctx"], 8192)
        self.assertTrue(any(x[0] == "log" and x[1] == "Fernando AI — Visão" for x in fake.events.queue))

    def test_vision_rejects_missing_image(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(ValueError):
                encode_image(Path(folder) / "ausente.png")

    def test_vision_rejects_oversized_image(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "grande.png"
            with file.open("wb") as writer:
                writer.truncate(12_000_001)
            with self.assertRaises(ValueError):
                encode_image(file)

    def test_vision_image_encoding(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Pillow is an optional Windows dependency")
        import base64
        import io
        with tempfile.TemporaryDirectory() as folder:
            src = Path(folder) / "imagem.png"
            Image.new("RGB", (1500, 900), (40, 80, 100)).save(src)
            encoded = encode_image(src)
            with Image.open(io.BytesIO(base64.b64decode(encoded))) as image:
                self.assertLessEqual(max(image.size), MAX_IMAGE_EDGE)
                self.assertEqual(image.format, "JPEG")

    def test_ollama_tool_format(self):
        tools = ollama_tools()
        self.assertEqual(tools[0]["function"]["name"], "list_files")
        self.assertEqual(tools[0]["type"], "function")

    def test_ollama_tool_calls(self):
        self.assertEqual(parse_tool_calls({"tool_calls": [{"function": {"name": "read_file", "arguments": {"path": "x.txt"}}}]}), [("read_file", {"path": "x.txt"})])

    def test_ollama_tool_calls_string_arguments(self):
        self.assertEqual(parse_tool_calls({"tool_calls": [{"function": {"name": "list_files", "arguments": '{"path":"."}'}}]}), [("list_files", {"path": "."})])

    def test_inside_workspace(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(safe_path(Path(folder), "sub/file.txt"), (Path(folder) / "sub" / "file.txt").resolve())

    def test_escape_blocked(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(ValueError):
                safe_path(Path(folder), "../outside.txt")

    def test_absolute_inside_allowed(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(safe_path(Path(folder), str(Path(folder) / "test.txt")), (Path(folder) / "test.txt").resolve())

    def test_absolute_outside_blocked(self):
        with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryDirectory() as outside:
            with self.assertRaises(ValueError):
                safe_path(Path(folder), str(Path(outside) / "no.txt"))

    def test_memory_roundtrip(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "prefs" / "state.json"
            save_state(path, Path(folder), [{"role": "user", "content": "Olá"}], "qwen2.5:3b")
            data = load_state(path)
            self.assertEqual(data["history"][0]["content"], "Olá")
            self.assertEqual(data["model"], "qwen2.5:3b")

    def test_project_notes_roundtrip(self):
        with tempfile.TemporaryDirectory() as folder:
            filename = Path(folder) / "state.json"
            save_state(filename, Path(folder), [], "qwen2.5:3b", {"Projeto Exemplo": ["Nota de teste sem dados pessoais"]}, "Projeto Exemplo")
            data = load_state(filename)
            self.assertEqual(data["project"], "Projeto Exemplo")
            self.assertEqual(data["projects"]["Projeto Exemplo"][0], "Nota de teste sem dados pessoais")

    def test_project_input_filter(self):
        self.assertEqual(safe_projects({"ok": ["nota"], "bad": "not a list"}), {"ok": ["nota"]})

    def test_fingerprint_deterministic(self):
        self.assertEqual(action_fingerprint("read_file", {"path": "x.txt"}), action_fingerprint("read_file", {"path": "x.txt"}))

    def test_write_checks_file_content(self):
        with tempfile.TemporaryDirectory() as folder:
            fake = type("Agent", (), {})()
            fake.stop = threading.Event()
            fake.request_approval = lambda _: True
            text = FernandoAI.act(fake, "write_file", {"path": "teste.txt", "content": "Olá mundo"}, Path(folder))
            self.assertIn("verificado", text)
            self.assertIn("teste.txt", text)
            self.assertEqual((Path(folder) / "teste.txt").read_text(encoding="utf-8"), "Olá mundo")

    def test_empty_answer_gets_retry(self):
        with tempfile.TemporaryDirectory() as folder:
            fake = type("Agent", (), {})()
            fake.stop = threading.Event()
            fake.events = queue.Queue()
            fake.history = []
            fake.act = lambda name, args, workspace: "Guardado e verificado"
            responses = [
                {"message": {"role": "assistant", "tool_calls": [{"function": {"name": "write_file", "arguments": {"path": "x.txt", "content": "x"}}}]}},
                {"message": {"role": "assistant", "content": ""}},
                {"message": {"role": "assistant", "content": "Ficheiro guardado."}},
            ]
            with patch("app.api_response", side_effect=responses) as mock_api:
                FernandoAI.agent(fake, "Cria um ficheiro", "qwen2.5:3b", Path(folder))
            self.assertEqual(mock_api.call_count, 3)
            log = list(fake.events.queue)
            self.assertTrue(any(item[:3] == ("log", "Fernando AI", "Ficheiro guardado.") for item in log))

    def test_conversation_mode_has_no_tools(self):
        with tempfile.TemporaryDirectory() as folder:
            fake = type("Agent", (), {})()
            fake.stop = threading.Event()
            fake.events = queue.Queue()
            fake.history = []
            fake.act = lambda *a: self.fail("Tool was executed in conversation mode")
            with patch("app.api_response", return_value={"message": {"role": "assistant", "content": "O projeto organiza tarefas."}}) as mock_api:
                FernandoAI.agent(fake, "Qual é o projeto?", "qwen2.5:3b", Path(folder), "Conversar", "Projeto Exemplo", ["Organização de tarefas"])
            self.assertEqual(mock_api.call_args.args[0]["tools"], [])

    def test_repeated_read_is_blocked(self):
        with tempfile.TemporaryDirectory() as folder:
            fake = type("Agent", (), {})()
            fake.stop = threading.Event()
            fake.events = queue.Queue()
            fake.history = []
            actions = []
            fake.act = lambda name, args, workspace: actions.append(name) or "texto de teste"
            calls = [
                {"message": {"role": "assistant", "tool_calls": [{"function": {"name": "read_file", "arguments": {"path": "x.txt"}}}]}},
                {"message": {"role": "assistant", "tool_calls": [{"function": {"name": "read_file", "arguments": {"path": str(Path(folder) / "x.txt")}}}]}},
                {"message": {"role": "assistant", "tool_calls": [{"function": {"name": "read_file", "arguments": {"path": "x.txt"}}}]}},
            ]
            with patch("app.api_response", side_effect=calls) as mock_api:
                FernandoAI.agent(fake, "Lê o ficheiro", "qwen2.5:3b", Path(folder))
            self.assertEqual(actions, ["read_file"])
            self.assertEqual(mock_api.call_count, 3)
            self.assertTrue(any(item[0] == "summary" and "repetitivo" in item[1] for item in list(fake.events.queue)))

    def test_symlink_escape_blocked(self):
        with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryDirectory() as outside:
            (Path(folder) / "shortcut").symlink_to(Path(outside), target_is_directory=True)
            with self.assertRaises(ValueError):
                safe_path(Path(folder), "shortcut/secret.txt")


if __name__ == "__main__":
    unittest.main()
