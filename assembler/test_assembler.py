import unittest
from pathlib import Path
import tempfile

from assembler import AssemblyError, assemble, assemble_file


class AssemblerTests(unittest.TestCase):
    def test_add_program(self):
        source = "@2\nD=A\n@3\nD=D+A\n@0\nM=D\n"
        expected = "\n".join(
            [
                "0000000000000010",
                "1110110000010000",
                "0000000000000011",
                "1110000010010000",
                "0000000000000000",
                "1110001100001000",
            ]
        )
        self.assertEqual(assemble(source), expected)

    def test_predefined_and_variable_symbols(self):
        source = "@R0\nD=M\n@value\nM=D\n@SCREEN\n0;JMP\n"
        output = assemble(source).splitlines()
        self.assertEqual(output[0], "0000000000000000")
        self.assertEqual(output[2], "0000000000010000")
        self.assertEqual(output[4], "0100000000000000")

    def test_label_and_forward_label(self):
        source = "@END\n0;JMP\n(END)\nD=D+1\n"
        output = assemble(source).splitlines()
        self.assertEqual(output[0], "0000000000000010")
        self.assertEqual(output[1], "1110101010000111")
        self.assertEqual(output[2], "1110011111010000")

    def test_invalid_compilation(self):
        with self.assertRaises(AssemblyError):
            assemble("@1\nD=NO_SUCH_COMP\n")

    def test_assemble_file_writes_hack(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "sample.asm"
            source.write_text("@0\nD=M\n", encoding="utf-8")
            output = assemble_file(source)
            self.assertEqual(output, source.with_suffix(".hack"))
            self.assertEqual(
                output.read_text(encoding="ascii").strip().splitlines(),
                ["0000000000000000", "1111110000010000"],
            )


if __name__ == "__main__":
    unittest.main()
