import tempfile
import unittest
from pathlib import Path

from jack_compiler.jack_compiler import JackError, compile_file, compile_source, tokenize


class JackCompilerTests(unittest.TestCase):
    def test_hello_world(self):
        source = 'class Main { function void main() { do Output.printString("Hello"); return; } }'
        vm = compile_source(source, "Main")
        self.assertIn("function Main.main 0", vm)
        self.assertIn("push constant 5", vm)
        self.assertIn("call String.appendChar", vm)
        self.assertIn("call Output.printString", vm)
        self.assertIn("return", vm)

    def test_seven_expression(self):
        source = "class Main { function void main() { do Output.printInt(1 + (2 * 3)); return; } }"
        vm = compile_source(source, "Main")
        self.assertIn("push constant 1", vm)
        self.assertIn("push constant 2", vm)
        self.assertIn("push constant 3", vm)
        self.assertIn("call Math.multiply", vm)
        self.assertIn("add", vm)

    def test_method_field_and_array(self):
        source = """
        class A {
            field int x;
            field Array a;
            method int get(int i) {
                var int y;
                let y = this.x;
                let a[i] = y;
                return a[i];
            }
        }
        """
        vm = compile_source(source, "A")
        self.assertIn("function A.get 1", vm)
        self.assertIn("push argument 0", vm)
        self.assertIn("push this 0", vm)
        self.assertIn("pop that 0", vm)

    def test_while_and_if(self):
        source = """
        class Main {
            function void main() {
                var int i;
                let i = 0;
                while (i < 3) {
                    if (i = 1) { let i = 2; }
                    let i = i + 1;
                }
                return;
            }
        }
        """
        vm = compile_source(source, "Main")
        self.assertIn("lt", vm)
        self.assertIn("lt", vm)
        self.assertIn("eq", vm)

    def test_tokenizer_string_and_comments(self):
        tokens = tokenize('// comment\nclass /* block */ Main { let s = "Hi"; }')
        values = [token.value for token in tokens]
        self.assertIn("class", values)
        self.assertIn("Main", values)
        self.assertIn("Hi", values)

    def test_compile_file(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "Main.jack"
            source.write_text("class Main { function void main() { return; } }", encoding="utf-8")
            output = compile_file(source)
            self.assertEqual(output, source.with_suffix(".vm"))
            self.assertIn("function Main.main", output.read_text(encoding="ascii"))

    def test_invalid_expression(self):
        with self.assertRaises(JackError):
            compile_source("class Main { function void main() { let x = ; return; } }", "Main")


if __name__ == "__main__":
    unittest.main()
