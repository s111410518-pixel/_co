import tempfile
import unittest
from pathlib import Path

from vm_translator.vm_translator import (
    VMError,
    translate_path,
    translate_source,
)


class VMTranslatorTests(unittest.TestCase):
    def test_simple_add(self):
        output = translate_source("push constant 7\npush constant 8\nadd\n", "SimpleAdd")
        self.assertIn("@7", output)
        self.assertIn("@8", output)
        self.assertIn("D=M+D", output)

    def test_push_pop_memory_segments(self):
        output = translate_source(
            "push local 2\npop argument 1\npush temp 6\npop static 3\n",
            "Test",
        )
        self.assertIn("@LCL", output)
        self.assertIn("@ARG", output)
        self.assertIn("@11", output)
        self.assertIn("@Test.3", output)

    def test_arithmetic_comparison(self):
        output = translate_source("push constant 1\npush constant 2\nlt\n", "Test")
        self.assertIn("D;JLT", output)
        self.assertIn("M=-1", output)
        self.assertIn("M=0", output)

    def test_branch_and_function(self):
        output = translate_source(
            "function Foo.bar 2\npush local 0\nlabel LOOP\nif-goto LOOP\ngoto DONE\nlabel DONE\nreturn\n",
            "Test",
        )
        self.assertIn("(Foo.bar)", output)
        self.assertIn("(Foo.bar$LOOP)", output)
        self.assertIn("@Foo.bar$LOOP", output)
        self.assertIn("D;JNE", output)
        self.assertIn("@R14", output)

    def test_call_generates_return_and_frame(self):
        output = translate_source("call Foo.bar 3\n", "Test")
        self.assertIn("@Foo.bar$ret.0", output)
        self.assertIn("@ARG", output)
        self.assertIn("@LCL", output)
        self.assertIn("@Foo.bar", output)

    def test_directory_bootstrap(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "Main.vm").write_text("function Sys.init 0\npush constant 1\n", encoding="utf-8")
            output = translate_path(root)
            text = output.read_text(encoding="ascii")
            self.assertIn("@256", text)
            self.assertIn("@Sys.init", text)
            self.assertIn("(Sys.init)", text)

    def test_invalid_command(self):
        with self.assertRaises(VMError):
            translate_source("multiply\n", "Test")


if __name__ == "__main__":
    unittest.main()
