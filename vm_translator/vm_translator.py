#!/usr/bin/env python3
"""A nand2tetris VM-to-Hack translator."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


class VMError(Exception):
    pass


class Parser:
    def __init__(self, source: str):
        self.lines = source.splitlines()

    def commands(self):
        for line_number, line in enumerate(self.lines, start=1):
            line = line.split("//", 1)[0].strip()
            if line:
                yield line_number, line


class CodeWriter:
    SEGMENTS = {
        "local": "LCL",
        "argument": "ARG",
        "this": "THIS",
        "that": "THAT",
    }

    def __init__(self, file_name: str):
        self.file_name = Path(file_name).stem
        self.current_function = ""
        self.return_count = 0
        self.label_count = 0
        self.output = []

    def emit(self, text: str = ""):
        self.output.append(text)

    def write_bootstrap(self):
        self.emit("// bootstrap")
        self.emit("@256")
        self.emit("D=A")
        self.emit("@SP")
        self.emit("M=D")
        self.emit(self._call("Sys.init", 0))

    def write_arithmetic(self, command: str):
        if command == "add":
            self._binary("D=M+D")
        elif command == "sub":
            self._binary("D=M-D")
        elif command == "and":
            self._binary("D=M&D")
        elif command == "or":
            self._binary("D=M|D")
        elif command == "neg":
            self.emit("@SP")
            self.emit("A=M-1")
            self.emit("M=-M")
        elif command == "not":
            self.emit("@SP")
            self.emit("A=M-1")
            self.emit("M=!M")
        elif command in ("eq", "lt", "gt"):
            label_true = f"VM.{command}.TRUE.{self.label_count}"
            label_end = f"VM.{command}.END.{self.label_count}"
            self.label_count += 1
            self.emit("@SP")
            self.emit("AM=M-1")
            self.emit("D=M")
            self.emit("A=A-1")
            self.emit("D=M-D")
            jump = {"eq": "JEQ", "lt": "JLT", "gt": "JGT"}[command]
            self.emit(f"@{label_true}")
            self.emit(f"D;{jump}")
            self.emit("@SP")
            self.emit("A=M-1")
            self.emit("M=0")
            self.emit(f"@{label_end}")
            self.emit("0;JMP")
            self.emit(f"({label_true})")
            self.emit("@SP")
            self.emit("A=M-1")
            self.emit("M=-1")
            self.emit(f"({label_end})")
        else:
            raise VMError(f"unknown arithmetic command: {command}")

    def _binary(self, expression: str):
        self.emit("@SP")
        self.emit("AM=M-1")
        self.emit("D=M")
        self.emit("A=A-1")
        if expression == "D=M+D":
            self.emit("D=M+D")
        elif expression == "D=M-D":
            self.emit("D=M-D")
        elif expression == "D=M&D":
            self.emit("D=M&D")
        else:
            self.emit("D=M|D")
        self.emit("M=D")

    def write_push(self, segment: str, index: int):
        if segment == "constant":
            self.emit(f"@{index}")
            self.emit("D=A")
        elif segment in self.SEGMENTS:
            self.emit(f"@{self.SEGMENTS[segment]}")
            self.emit("D=M")
            self.emit(f"@{index}")
            self.emit("A=D+A")
            self.emit("D=M")
        elif segment == "temp":
            if not 0 <= index <= 7:
                raise VMError(f"invalid temp index: {index}")
            self.emit(f"@{5 + index}")
            self.emit("D=M")
        elif segment == "pointer":
            if index not in (0, 1):
                raise VMError(f"invalid pointer index: {index}")
            self.emit("@THIS" if index == 0 else "@THAT")
            self.emit("D=M")
        elif segment == "static":
            self.emit(f"@{self.file_name}.{index}")
            self.emit("D=M")
        else:
            raise VMError(f"unknown push segment: {segment}")

        self.emit("@SP")
        self.emit("A=M")
        self.emit("M=D")
        self.emit("@SP")
        self.emit("M=M+1")

    def write_pop(self, segment: str, index: int):
        if segment in self.SEGMENTS:
            self.emit(f"@{self.SEGMENTS[segment]}")
            self.emit("D=M")
            self.emit(f"@{index}")
            self.emit("D=D+A")
            self.emit("@R13")
            self.emit("M=D")
        elif segment == "temp":
            if not 0 <= index <= 7:
                raise VMError(f"invalid temp index: {index}")
            self.emit(f"@{5 + index}")
            self.emit("D=A")
            self.emit("@R13")
            self.emit("M=D")
        elif segment == "pointer":
            if index not in (0, 1):
                raise VMError(f"invalid pointer index: {index}")
            self.emit("@THIS" if index == 0 else "@THAT")
            self.emit("D=A")
            self.emit("@R13")
            self.emit("M=D")
        elif segment == "static":
            self.emit(f"@{self.file_name}.{index}")
            self.emit("D=A")
            self.emit("@R13")
            self.emit("M=D")
        elif segment == "constant":
            raise VMError("cannot pop to constant segment")
        else:
            raise VMError(f"unknown pop segment: {segment}")

        self.emit("@SP")
        self.emit("AM=M-1")
        self.emit("D=M")
        self.emit("@R13")
        self.emit("A=M")
        self.emit("M=D")

    def write_label(self, label: str):
        full_label = self._qualified_label(label)
        self.emit(f"({full_label})")

    def write_goto(self, label: str):
        full_label = self._qualified_label(label)
        self.emit(f"@{full_label}")
        self.emit("0;JMP")

    def write_if(self, label: str):
        full_label = self._qualified_label(label)
        self.emit("@SP")
        self.emit("AM=M-1")
        self.emit("D=M")
        self.emit(f"@{full_label}")
        self.emit("D;JNE")

    def write_function(self, name: str, local_count: int):
        self.current_function = name
        self.emit(f"({name})")
        for _ in range(local_count):
            self.emit("@0")
            self.emit("D=A")
            self.emit("@SP")
            self.emit("A=M")
            self.emit("M=D")
            self.emit("@SP")
            self.emit("M=M+1")

    def write_call(self, name: str, argument_count: int):
        self.emit(self._call(name, argument_count))

    def _call(self, name: str, argument_count: int):
        lines = []
        return_label = f"{name}$ret.{self.return_count}"
        self.return_count += 1

        lines.extend([f"@{return_label}", "D=A", "@SP", "A=M", "M=D", "@SP", "M=M+1"])
        for segment in ("LCL", "ARG", "THIS", "THAT"):
            lines.extend([f"@{segment}", "D=M", "@SP", "A=M", "M=D", "@SP", "M=M+1"])

        lines.extend([
            "@SP",
            "D=M",
            f"@{argument_count + 5}",
            "D=D-A",
            "@ARG",
            "M=D",
            "@SP",
            "D=M",
            "@LCL",
            "M=D",
            f"@{name}",
            "0;JMP",
            f"({return_label})",
        ])
        return "\n".join(lines)

    def write_return(self):
        self.emit("@LCL")
        self.emit("D=M")
        self.emit("@R13")
        self.emit("M=D")
        self.emit("@5")
        self.emit("A=D-A")
        self.emit("D=M")
        self.emit("@R14")
        self.emit("M=D")
        self.emit("@SP")
        self.emit("AM=M-1")
        self.emit("D=M")
        self.emit("@ARG")
        self.emit("A=M")
        self.emit("M=D")
        self.emit("@ARG")
        self.emit("D=M+1")
        self.emit("@SP")
        self.emit("M=D")
        for offset, segment in enumerate(("THAT", "THIS", "ARG", "LCL"), start=1):
            self.emit("@R13")
            self.emit("D=M")
            self.emit(f"@{offset}")
            self.emit("A=D-A")
            self.emit("D=M")
            self.emit(f"@{segment}")
            self.emit("M=D")
        self.emit("@R14")
        self.emit("A=M")
        self.emit("0;JMP")

    def _qualified_label(self, label: str) -> str:
        if self.current_function:
            return f"{self.current_function}${label}"
        return label

    def as_string(self) -> str:
        return "\n".join(self.output) + "\n"


def parse_index(token: str, line_number: int) -> int:
    try:
        index = int(token)
    except ValueError as error:
        raise VMError(f"line {line_number}: invalid integer '{token}'") from error
    if index < 0:
        raise VMError(f"line {line_number}: index must be non-negative")
    return index


def translate_source(source: str, file_name: str) -> str:
    writer = CodeWriter(file_name)
    for line_number, command in Parser(source).commands():
        parts = command.split()
        operator = parts[0]

        if operator in ("add", "sub", "neg", "eq", "gt", "lt", "and", "or", "not"):
            if len(parts) != 1:
                raise VMError(f"line {line_number}: unexpected operands")
            writer.write_arithmetic(operator)
        elif operator == "push" or operator == "pop":
            if len(parts) != 3:
                raise VMError(f"line {line_number}: {operator} requires segment and index")
            segment = parts[1]
            index = parse_index(parts[2], line_number)
            if operator == "push":
                writer.write_push(segment, index)
            else:
                writer.write_pop(segment, index)
        elif operator == "label":
            if len(parts) != 2:
                raise VMError(f"line {line_number}: label requires a name")
            writer.write_label(parts[1])
        elif operator == "goto":
            if len(parts) != 2:
                raise VMError(f"line {line_number}: goto requires a label")
            writer.write_goto(parts[1])
        elif operator == "if-goto":
            if len(parts) != 2:
                raise VMError(f"line {line_number}: if-goto requires a label")
            writer.write_if(parts[1])
        elif operator == "function":
            if len(parts) != 3:
                raise VMError(f"line {line_number}: function requires name and locals")
            writer.write_function(parts[1], parse_index(parts[2], line_number))
        elif operator == "call":
            if len(parts) != 3:
                raise VMError(f"line {line_number}: call requires name and arguments")
            writer.write_call(parts[1], parse_index(parts[2], line_number))
        elif operator == "return":
            if len(parts) != 1:
                raise VMError(f"line {line_number}: return takes no operands")
            writer.write_return()
        else:
            raise VMError(f"line {line_number}: unknown command '{operator}'")

    return writer.as_string()


def translate_path(input_path: Path, output_path: Path | None = None) -> Path:
    if input_path.is_file():
        if input_path.suffix.lower() != ".vm":
            raise VMError(f"input file must end in .vm: {input_path}")
        source = input_path.read_text(encoding="utf-8")
        writer = CodeWriter(input_path.stem)
        translated = translate_source(source, input_path.stem)
        if output_path is None:
            output_path = input_path.with_suffix(".asm")
        output_path.write_text(translated, encoding="ascii")
        return output_path

    if not input_path.is_dir():
        raise VMError(f"path not found: {input_path}")

    vm_files = sorted(input_path.rglob("*.vm"))
    if not vm_files:
        raise VMError(f"no .vm files found in: {input_path}")

    if output_path is None:
        output_path = input_path / f"{input_path.name}.asm"

    writer = CodeWriter(input_path.name)
    writer.write_bootstrap()
    combined = writer.as_string()
    combined_writer_output = []

    for vm_file in vm_files:
        combined_writer_output.append(f"// Source: {vm_file.name}")
        combined_writer_output.append(translate_source(
            vm_file.read_text(encoding="utf-8"),
            vm_file.stem,
        ).rstrip())

    output_path.write_text(combined + "\n" + "\n".join(combined_writer_output) + "\n", encoding="ascii")
    return output_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Translate nand2tetris VM code to Hack assembly.")
    parser.add_argument("input", type=Path, help=".vm file or directory")
    parser.add_argument("-o", "--output", type=Path, help="output .asm file")
    args = parser.parse_args(argv)

    try:
        output = translate_path(args.input, args.output)
        print(f"{args.input} -> {output}")
    except (VMError, OSError) as error:
        print(f"VM translator error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
