#!/usr/bin/env python3
"""A compact nand2tetris Jack compiler producing VM code."""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path


KEYWORDS = {
    "class", "constructor", "function", "method", "field", "static", "var",
    "int", "char", "boolean", "void", "true", "false", "null", "this",
    "let", "do", "if", "else", "while", "return",
}


class JackError(Exception):
    pass


@dataclass
class Token:
    kind: str
    value: str
    line: int


def tokenize(source: str) -> list[Token]:
    tokens: list[Token] = []
    i = 0
    line = 1
    symbols = "{}()[].,;+-*/&|<>=~"

    while i < len(source):
        char = source[i]
        if char.isspace():
            if char == "\n":
                line += 1
            i += 1
        elif source.startswith("//", i):
            newline = source.find("\n", i)
            i = len(source) if newline == -1 else newline + 1
        elif source.startswith("/*", i):
            end = source.find("*/", i + 2)
            if end == -1:
                raise JackError(f"line {line}: unterminated block comment")
            fragment = source[i:end + 2]
            line += fragment.count("\n")
            i = end + 2
        elif char == '"':
            end = source.find('"', i + 1)
            if end == -1:
                raise JackError(f"line {line}: unterminated string")
            value = source[i + 1:end]
            tokens.append(Token("string", value, line))
            i = end + 1
        elif char.isdigit():
            start = i
            while i < len(source) and source[i].isdigit():
                i += 1
            value = source[start:i]
            if int(value) > 32767:
                raise JackError(f"line {line}: integer exceeds 32767")
            tokens.append(Token("integer", value, line))
        elif char.isalpha() or char == "_":
            start = i
            while i < len(source) and (source[i].isalnum() or source[i] == "_"):
                i += 1
            value = source[start:i]
            kind = "keyword" if value in KEYWORDS else "identifier"
            tokens.append(Token(kind, value, line))
        elif char in symbols:
            tokens.append(Token("symbol", char, line))
            i += 1
        else:
            raise JackError(f"line {line}: illegal character '{char}'")

    tokens.append(Token("eof", "", line))
    return tokens


class SymbolTable:
    def __init__(self):
        self.class_scope: dict[str, tuple[str, str, int]] = {}
        self.subroutine_scope: dict[str, tuple[str, str, int]] = {}
        self.indices = {"static": 0, "field": 0, "arg": 0, "var": 0}

    def start_subroutine(self):
        self.subroutine_scope = {}
        self.indices["arg"] = 0
        self.indices["var"] = 0

    def define(self, name: str, type_name: str, kind: str):
        index = self.indices[kind]
        entry = (type_name, kind, index)
        if kind in ("static", "field"):
            self.class_scope[name] = entry
        else:
            self.subroutine_scope[name] = entry
        self.indices[kind] += 1

    def lookup(self, name: str):
        if name in self.subroutine_scope:
            return self.subroutine_scope[name]
        return self.class_scope.get(name)

    def var_count(self, kind: str) -> int:
        return self.indices[kind]


class VMWriter:
    def __init__(self):
        self.lines: list[str] = []

    def emit(self, text: str):
        self.lines.append(text)

    def push(self, segment: str, index: int):
        self.emit(f"push {segment} {index}")

    def pop(self, segment: str, index: int):
        self.emit(f"pop {segment} {index}")

    def arithmetic(self, command: str):
        self.emit(command)

    def label(self, label: str):
        self.emit(f"label {label}")

    def goto(self, label: str):
        self.emit(f"goto {label}")

    def if_goto(self, label: str):
        self.emit(f"if-goto {label}")

    def call(self, name: str, argument_count: int):
        self.emit(f"call {name} {argument_count}")

    def function(self, name: str, local_count: int):
        self.emit(f"function {name} {local_count}")

    def return_command(self):
        self.emit("return")

    def text(self) -> str:
        return "\n".join(self.lines) + "\n"


class CompilationEngine:
    def __init__(self, source: str, file_name: str):
        self.tokens = tokenize(source)
        self.position = 0
        self.class_name = ""
        self.symbols = SymbolTable()
        self.vm = VMWriter()
        self.label_count = 0
        self.current_subroutine = ""

    def current(self) -> Token:
        return self.tokens[self.position]

    def peek(self, offset: int = 1) -> Token:
        return self.tokens[min(self.position + offset, len(self.tokens) - 1)]

    def advance(self) -> Token:
        token = self.current()
        self.position += 1
        return token

    def expect(self, value: str) -> Token:
        token = self.current()
        if token.value != value:
            raise JackError(
                f"line {token.line}: expected '{value}', got '{token.value}'"
            )
        return self.advance()

    def expect_kind(self, kind: str) -> Token:
        token = self.current()
        if token.kind != kind:
            raise JackError(
                f"line {token.line}: expected {kind}, got '{token.value}'"
            )
        return self.advance()

    def compile(self) -> str:
        self.compile_class()
        return self.vm.text()

    def compile_class(self):
        self.expect("class")
        self.class_name = self.expect_kind("identifier").value
        self.expect("{")
        while self.current().value in ("static", "field"):
            self.compile_class_var_dec()
        while self.current().value in ("constructor", "function", "method"):
            self.compile_subroutine()
        self.expect("}")

    def compile_class_var_dec(self):
        kind = self.advance().value
        type_name = self.compile_type()
        while True:
            name = self.expect_kind("identifier").value
            self.symbols.define(name, type_name, kind)
            if self.current().value == ",":
                self.advance()
            else:
                break
        self.expect(";")

    def compile_type(self) -> str:
        token = self.current()
        if token.value in ("int", "char", "boolean") or token.kind == "identifier":
            return self.advance().value
        raise JackError(f"line {token.line}: expected type")

    def compile_subroutine(self):
        kind = self.advance().value
        self.advance()  # return type
        name = self.expect_kind("identifier").value
        self.current_subroutine = f"{self.class_name}.{name}"
        self.symbols.start_subroutine()

        if kind == "method":
            self.symbols.define("this", self.class_name, "arg")

        self.expect("(")
        self.compile_parameter_list()
        self.expect(")")
        self.expect("{")

        while self.current().value == "var":
            self.compile_var_dec()

        local_count = self.symbols.var_count("var")
        self.vm.function(self.current_subroutine, local_count)

        if kind == "constructor":
            field_count = self.symbols.var_count("field")
            self.vm.push("constant", field_count)
            self.vm.call("Memory.alloc", 1)
            self.vm.pop("pointer", 0)
        elif kind == "method":
            self.vm.push("argument", 0)
            self.vm.pop("pointer", 0)

        self.compile_statements()
        self.expect("}")

    def compile_parameter_list(self):
        if self.current().value == ")":
            return
        while True:
            type_name = self.compile_type()
            name = self.expect_kind("identifier").value
            self.symbols.define(name, type_name, "arg")
            if self.current().value == ",":
                self.advance()
            else:
                break

    def compile_var_dec(self):
        self.expect("var")
        type_name = self.compile_type()
        while True:
            name = self.expect_kind("identifier").value
            self.symbols.define(name, type_name, "var")
            if self.current().value == ",":
                self.advance()
            else:
                break
        self.expect(";")

    def compile_statements(self):
        while self.current().value in ("let", "if", "while", "do", "return"):
            if self.current().value == "let":
                self.compile_let()
            elif self.current().value == "if":
                self.compile_if()
            elif self.current().value == "while":
                self.compile_while()
            elif self.current().value == "do":
                self.compile_do()
            else:
                self.compile_return()

    def compile_let(self):
        self.expect("let")
        name = self.expect_kind("identifier").value
        symbol = self.symbols.lookup(name)
        if symbol is None:
            raise JackError(f"unknown variable '{name}'")

        is_array = self.current().value == "["
        if is_array:
            self.advance()
            self.compile_expression()
            self.expect("]")
            self.push_symbol(name)
            self.vm.arithmetic("add")

        self.expect("=")
        self.compile_expression()
        self.expect(";")

        if is_array:
            self.vm.pop("temp", 0)
            self.vm.pop("pointer", 1)
            self.vm.push("temp", 0)
            self.vm.pop("that", 0)
        else:
            self.pop_symbol(name)

    def compile_if(self):
        self.expect("if")
        self.expect("(")
        self.compile_expression()
        self.expect(")")
        unique = self.new_label()
        label_true = f"{unique}_TRUE"
        label_false = f"{unique}_FALSE"
        label_end = f"{unique}_END"

        self.vm.arithmetic("not")
        self.vm.if_goto(label_false)
        self.vm.goto(label_true)
        self.vm.label(label_true)
        self.expect("{")
        self.compile_statements()
        self.expect("}")
        if self.current().value == "else":
            self.vm.goto(label_end)
        self.vm.label(label_false)
        if self.current().value == "else":
            self.advance()
            self.expect("{")
            self.compile_statements()
            self.expect("}")
            self.vm.label(label_end)

    def compile_while(self):
        unique = self.new_label()
        label_exp = f"{unique}_EXP"
        label_end = f"{unique}_END"
        self.vm.label(label_exp)
        self.expect("while")
        self.expect("(")
        self.compile_expression()
        self.expect(")")
        self.vm.arithmetic("not")
        self.vm.if_goto(label_end)
        self.expect("{")
        self.compile_statements()
        self.expect("}")
        self.vm.goto(label_exp)
        self.vm.label(label_end)

    def compile_do(self):
        self.expect("do")
        self.compile_subroutine_call()
        self.expect(";")
        self.vm.pop("temp", 0)

    def compile_return(self):
        self.expect("return")
        if self.current().value != ";":
            self.compile_expression()
        else:
            self.vm.push("constant", 0)
        self.expect(";")
        self.vm.return_command()

    def compile_expression(self):
        self.compile_term()
        while self.current().value in ("+", "-", "*", "/", "&", "|", "<", ">", "="):
            operator = self.advance().value
            self.compile_term()
            if operator == "+":
                self.vm.arithmetic("add")
            elif operator == "-":
                self.vm.arithmetic("sub")
            elif operator == "&":
                self.vm.arithmetic("and")
            elif operator == "|":
                self.vm.arithmetic("or")
            elif operator == "<":
                self.vm.arithmetic("lt")
            elif operator == ">":
                self.vm.arithmetic("gt")
            elif operator == "=":
                self.vm.arithmetic("eq")
            elif operator == "*":
                self.vm.call("Math.multiply", 2)
            elif operator == "/":
                self.vm.call("Math.divide", 2)

    def compile_term(self):
        token = self.current()
        if token.kind == "integer":
            self.advance()
            value = int(token.value)
            self.vm.push("constant", value)
        elif token.kind == "string":
            self.advance()
            self.vm.push("constant", len(token.value))
            self.vm.call("String.new", 1)
            for char in token.value:
                self.vm.push("constant", ord(char))
                self.vm.call("String.appendChar", 2)
        elif token.value == "true":
            self.advance()
            self.vm.push("constant", 0)
            self.vm.arithmetic("not")
        elif token.value in ("false", "null"):
            self.advance()
            self.vm.push("constant", 0)
        elif token.value == "this":
            self.advance()
            if self.current().value == ".":
                self.advance()
                field_name = self.expect_kind("identifier").value
                symbol = self.symbols.lookup(field_name)
                if symbol is None:
                    raise JackError(f"unknown field '{field_name}'")
                type_name, kind, index = symbol
                if kind != "field":
                    raise JackError(f"'{field_name}' is not a field")
                self.vm.push("this", index)
            else:
                self.vm.push("pointer", 0)
        elif token.value == "(":
            self.advance()
            self.compile_expression()
            self.expect(")")
        elif token.value in ("-", "~"):
            operator = self.advance().value
            self.compile_term()
            self.vm.arithmetic("neg" if operator == "-" else "not")
        elif token.kind == "identifier":
            name = self.advance().value
            if name == "this" and self.current().value == ".":
                self.advance()
                field_name = self.expect_kind("identifier").value
                symbol = self.symbols.lookup(field_name)
                if symbol is None:
                    raise JackError(f"unknown field '{field_name}'")
                type_name, kind, index = symbol
                if kind != "field":
                    raise JackError(f"'{field_name}' is not a field")
                self.vm.push("this", index)
            elif self.current().value == "[":
                self.advance()
                self.compile_expression()
                self.expect("]")
                self.push_symbol(name)
                self.vm.arithmetic("add")
                self.vm.pop("pointer", 1)
                self.vm.push("that", 0)
            elif self.current().value == "(" or self.current().value == ".":
                self.compile_subroutine_call(name)
            else:
                self.push_symbol(name)

    def compile_subroutine_call(self, name: str | None = None):
        if name is None:
            name = self.expect_kind("identifier").value
        argument_count = 0

        if self.current().value == ".":
            self.advance()
            method_name = self.expect_kind("identifier").value
            object_name = name
            symbol = self.symbols.lookup(object_name)
            if symbol is not None:
                self.push_symbol(object_name)
                argument_count = 1
                full_name = f"{symbol[0]}.{method_name}"
            else:
                full_name = f"{object_name}.{method_name}"
        else:
            self.vm.push("pointer", 0)
            argument_count = 1
            method_name = name
            full_name = f"{self.class_name}.{method_name}"

        self.expect("(")
        argument_count += self.compile_expression_list()
        self.expect(")")
        self.vm.call(full_name, argument_count)

    def compile_expression_list(self) -> int:
        count = 0
        if self.current().value == ")":
            return 0
        while True:
            self.compile_expression()
            count += 1
            if self.current().value == ",":
                self.advance()
            else:
                break
        return count

    def push_symbol(self, name: str):
        symbol = self.symbols.lookup(name)
        if symbol is None:
            raise JackError(f"unknown variable '{name}'")
        type_name, kind, index = symbol
        segment = {"static": "static", "field": "this", "arg": "argument", "var": "local"}[kind]
        self.vm.push(segment, index)

    def pop_symbol(self, name: str):
        symbol = self.symbols.lookup(name)
        if symbol is None:
            raise JackError(f"unknown variable '{name}'")
        type_name, kind, index = symbol
        segment = {"static": "static", "field": "this", "arg": "argument", "var": "local"}[kind]
        self.vm.pop(segment, index)

    def new_label(self) -> str:
        label = f"L{self.label_count}"
        self.label_count += 1
        return label


def compile_source(source: str, file_name: str) -> str:
    return CompilationEngine(source, file_name).compile()


def compile_file(input_path: Path, output_path: Path | None = None) -> Path:
    source = input_path.read_text(encoding="utf-8")
    vm_code = compile_source(source, input_path.stem)
    if output_path is None:
        output_path = input_path.with_suffix(".vm")
    output_path.write_text(vm_code, encoding="ascii")
    return output_path


def compile_path(input_path: Path) -> list[Path]:
    if input_path.is_file():
        if input_path.suffix.lower() != ".jack":
            raise JackError(f"input file must end in .jack: {input_path}")
        return [compile_file(input_path)]
    if not input_path.is_dir():
        raise JackError(f"path not found: {input_path}")
    jack_files = sorted(input_path.rglob("*.jack"))
    if not jack_files:
        raise JackError(f"no .jack files found in: {input_path}")
    return [compile_file(jack_file) for jack_file in jack_files]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compile nand2tetris Jack files to VM code.")
    parser.add_argument("input", type=Path, help=".jack file or directory")
    args = parser.parse_args(argv)
    try:
        outputs = compile_path(args.input)
        for output in outputs:
            print(f"{output}")
    except (JackError, OSError) as error:
        print(f"Jack compiler error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
