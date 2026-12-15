"""The piped CLI should match its existing file-based entry point."""
import json
from pathlib import Path
import subprocess
import sys
import unittest


class StdinInputTest(unittest.TestCase):
    def test_piped_example_matches_file(self):
        example = Path(__file__).with_name("exemplo.json")
        command = [sys.executable, str(example.with_name("app.py"))]
        flags = [[], ['--csv']]
        for arguments in flags:
            with self.subTest(arguments=arguments):
                direct = subprocess.check_output([*command, str(example), *arguments])
                piped = subprocess.check_output([*command, "-", *arguments], input=example.read_bytes())
                self.assertEqual(piped, direct)

    def test_piped_json_preserves_existing_validation(self):
        for payload in [b'{"a": 1, "a": 2}', b"[" * 1500 + b"]" * 1500]:
            with self.subTest(length=len(payload)):
                app = Path(__file__).with_name("app.py")
                result = subprocess.run([sys.executable, str(app), "-"], input=payload, capture_output=True)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, b"")
                self.assertNotIn(b"Traceback", result.stderr)

    def test_rejects_oversized_json_from_file_and_stdin(self):
        from tempfile import TemporaryDirectory
        payload = b" " * 1_000_001
        script = Path(__file__).with_name("app.py")
        with TemporaryDirectory() as directory:
            filename = Path(directory) / "large.json"
            filename.write_bytes(payload)
            for arguments, stdin in (([str(filename)], None), (["-"], payload)):
                with self.subTest(arguments=arguments):
                    result = subprocess.run([sys.executable, str(script), *arguments],
                                            input=stdin, capture_output=True)
                    self.assertEqual(result.returncode, 2)
                    self.assertIn(b"1 MB", result.stderr)
                    self.assertNotIn(b"Traceback", result.stderr)

    def test_incomplete_option_name_does_not_emit_partial_report(self):
        example = Path(__file__).with_name("exemplo.json")
        data = json.loads(example.read_bytes())
        data["opcoes"][0]["nome"] = "Opção fictícia " + chr(0xD800)
        command = [sys.executable, str(example.with_name("app.py")), "-"]
        for flags in ([], ["--csv"]):
            with self.subTest(flags=flags):
                result = subprocess.run(command + flags, input=json.dumps(data).encode(), capture_output=True)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, b"")
                self.assertIn(b"Unicode incompleto", result.stderr)
                self.assertNotIn(b"Traceback", result.stderr)

        data["opcoes"][0]["nome"] = "Opção fictícia 🚲"
        result = subprocess.run(command + ["--csv"], input=json.dumps(data).encode(), capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(data["opcoes"][0]["nome"].encode(), result.stdout)
