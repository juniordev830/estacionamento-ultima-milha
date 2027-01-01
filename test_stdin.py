"""The piped CLI should match its existing file-based entry point."""
import json
import os
from tempfile import TemporaryDirectory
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

    @unittest.skipUnless(os.name == "posix", "POSIX links and FIFOs")
    def test_file_input_rejects_links_and_special_files(self):
        example = Path(__file__).with_name("exemplo.json")
        command = [sys.executable, str(example.with_name("app.py"))]
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            marker = folder / "fixture-private-route"
            marker.write_bytes(example.read_bytes())
            alias = folder / "alias.json"
            alias.symlink_to(marker)
            fifo = folder / "pipe.json"
            os.mkfifo(fifo)
            for path in (alias, fifo, folder, folder / "missing.json"):
                with self.subTest(path=path.name):
                    result = subprocess.run(command + [str(path)], capture_output=True, timeout=2)
                    self.assertEqual(result.returncode, 2)
                    self.assertEqual(result.stdout, b"")
                    self.assertNotIn(str(folder).encode(), result.stderr)
                    self.assertIn(b"arquivo regular", result.stderr)
            self.assertEqual(marker.read_bytes(), example.read_bytes())

    def test_duplicate_key_diagnostic_does_not_echo_private_input(self):
        app = Path(__file__).with_name("app.py")
        result = subprocess.run([sys.executable, str(app), "-"],
                                input=b'{"fictional-private-marker":1,"fictional-private-marker":2}',
                                capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, b"")
        self.assertIn(b"Campo JSON repetido", result.stderr)
        self.assertNotIn(b"fictional-private-marker", result.stderr)

    def test_file_changed_after_open_does_not_return_new_contents(self):
        from unittest.mock import patch
        import app

        with TemporaryDirectory() as directory:
            source = Path(directory) / "fixture.json"
            source.write_bytes(b'{"fictional":1}')
            original_fstat = os.fstat

            def changed_after_stat(fd):
                snapshot = original_fstat(fd)
                source.write_bytes(b'{"fictional":123}')
                return snapshot

            with patch("app.os.fstat", side_effect=changed_after_stat):
                with self.assertRaisesRegex(ValueError, "arquivo regular"):
                    app.read_input(str(source))

    @unittest.skipUnless(os.name == "posix", "POSIX replacement of open file")
    def test_path_replaced_after_open_is_rejected(self):
        from unittest.mock import patch
        import app

        with TemporaryDirectory() as directory:
            source = Path(directory) / "fixture.json"
            replacement = source.with_suffix(".new")
            source.write_bytes(b'{"fictional":1}')
            replacement.write_bytes(b'{"fictional":2}')
            original_fstat = os.fstat

            def replaced_after_stat(fd):
                snapshot = original_fstat(fd)
                if replacement.exists():
                    replacement.replace(source)
                return snapshot

            with patch("app.os.fstat", side_effect=replaced_after_stat):
                with self.assertRaisesRegex(ValueError, "arquivo regular"):
                    app.read_input(str(source))
