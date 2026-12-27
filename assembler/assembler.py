#!/usr/bin/env python3
"""Assembler for the Hack machine language in nand2tetris."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


PREDEFINED_SYMBOLS = {
    "SP": 0,
    "LCL": 1,
    "ARG": 2,
    "THIS": 3,
    "THAT": 4,
    "R0": 0,
    "R1": 1,
    "R2": 2,
    "R3": 3,
    "R4": 4,
    "R5": 5,
    "R6": 6,
    "R7": 7,
    "R8": 8,
    "R9": 9,
    "R10": 10,
    "R11": 11,
    "R12": 12,
    "R13": 13,
    "R14": 14,
    "R15": 15,
    "SCREEN": 16384,
    "KBD": 24576,
}

COMP_TABLE = {
    "0": "0101010",
    "1": "0111111",
    "-1": "0111010",
    "D": "0001100",
    "A": "0110000",
    "!D": "0001101",
    "!A": "0110001",
    "-D": "0001111",
    "-A": "0110011",
    "D+1": "0011111",
    "A+1": "0110111",
    "D-1": "0001110",
    "A-1": "0110010",
    "D+A": "0000010",
    "D-A": "0010011",
    "A-D": "0000111",
    "D&A": "0000000",
    "D|A": "0010101",
    "M": "1110000",
    "!M": "1110001",
    "-M": "1110011",
    "M+1": "1110111",
    "M-1": "1110010",
    "D+M": "1000010",
    "D-M": "1010011",
    "M-D": "1000111",
    "D&M": "1000000",
    "D|M": "1010101",
}

DEST_TABLE = {
    "": "000",
    "M": "001",
    "D": "010",
    "MD": "011",
    "A": "100",
    "AM": "101",
    "AD": "110",
    "AMD": "111",
}

JUMP_TABLE = {
    "": "000",
    "JGT": "001",
    "JEQ": "010",
    "JGE": "011",
    "JLT": "100",
    "JNE": "101",
    "JLE": "110",
    "JMP": "111",
}


class AssemblyError(Exception):
    pass


def remove_comments(line: str) -> str:
    return line.split("//", 1)[0].strip()


def first_pass(lines: list[str], symbols: dict[str, int]) -> list[str]:
    instructions: list[str] = []
    rom_address = 0

    for line_number, line in enumerate(lines, start=1):
        line = remove_comments(line)
        if not line:
            continue
        if line.startswith("("):
            if not line.endswith(")") or "(" in line[1:-1] or ")" in line[1:-1]:
                raise AssemblyError(f"line {line_number}: invalid label syntax")
            label = line[1:-1].strip()
            if not label:
                raise AssemblyError(f"line {line_number}: empty label")
            if label in symbols:
                raise AssemblyError(f"line {line_number}: duplicate symbol '{label}'")
            symbols[label] = rom_address
        else:
            instructions.append(line)
            rom_address += 1

    return instructions


def parse_a_instruction(symbol: str, symbols: dict[str, int], next_variable_address: list[int]) -> str:
    if symbol.isdigit():
        address = int(symbol, 10)
    elif symbol in symbols:
        address = symbols[symbol]
    else:
        address = next_variable_address[0]
        symbols[symbol] = address
        next_variable_address[0] += 1

    if address < 0 or address > 32767:
        raise AssemblyError(f"A-instruction address out of range: @{symbol}")
    return f"{address:015b}"


def parse_c_instruction(instruction: str) -> str:
    if "=" in instruction:
        dest, remainder = instruction.split("=", 1)
        if ";" in remainder:
            comp, jump = remainder.split(";", 1)
        else:
            comp, jump = remainder, ""
    else:
        dest = ""
        if ";" in instruction:
            comp, jump = instruction.split(";", 1)
        else:
            comp, jump = instruction, ""

    dest = dest.strip()
    comp = comp.strip()
    jump = jump.strip()

    if dest not in DEST_TABLE:
        raise AssemblyError(f"invalid destination '{dest}'")
    if comp not in COMP_TABLE:
        raise AssemblyError(f"invalid computation '{comp}'")
    if jump not in JUMP_TABLE:
        raise AssemblyError(f"invalid jump '{jump}'")

    return "111" + COMP_TABLE[comp] + DEST_TABLE[dest] + JUMP_TABLE[jump]


def assemble(source: str) -> str:
    symbols = dict(PREDEFINED_SYMBOLS)
    instructions = first_pass(source.splitlines(), symbols)
    next_variable_address = [16]
    machine_code: list[str] = []

    for line_number, instruction in enumerate(instructions, start=1):
        if instruction.startswith("@"):
            symbol = instruction[1:].strip()
            if not symbol:
                raise AssemblyError(f"line {line_number}: missing A-instruction symbol")
            machine_code.append("0" + parse_a_instruction(symbol, symbols, next_variable_address))
        elif instruction.startswith("("):
            raise AssemblyError(f"line {line_number}: invalid label placement")
        else:
            machine_code.append(parse_c_instruction(instruction))

    return "\n".join(machine_code)


def assemble_file(input_path: Path, output_path: Path | None = None) -> Path:
    if not input_path.is_file():
        raise AssemblyError(f"input file not found: {input_path}")
    try:
        source = input_path.read_text(encoding="utf-8")
    except UnicodeDecodeError as error:
        raise AssemblyError(f"cannot decode input file as UTF-8: {input_path}") from error

    machine_code = assemble(source)
    if output_path is None:
        output_path = input_path.with_suffix(".hack")
    output_path.write_text(machine_code + "\n", encoding="ascii")
    return output_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Assemble Hack .asm files for nand2tetris."
    )
    parser.add_argument("input", nargs="+", type=Path, help=".asm file or directory")
    parser.add_argument("-o", "--output", type=Path, help="output file for a single input")
    args = parser.parse_args(argv)

    if args.output is not None and (len(args.input) != 1 or args.input[0].is_dir()):
        parser.error("-o/--output is only valid with one input .asm file")

    try:
        for input_path in args.input:
            if input_path.is_dir():
                asm_files = sorted(input_path.rglob("*.asm"))
                if not asm_files:
                    raise AssemblyError(f"no .asm files found in: {input_path}")
                for asm_file in asm_files:
                    output_file = assemble_file(asm_file)
                    print(f"{asm_file} -> {output_file}")
            else:
                output_file = assemble_file(input_path, args.output)
                print(f"{input_path} -> {output_file}")
    except AssemblyError as error:
        print(f"Assembler error: {error}", file=sys.stderr)
        return 1
    except OSError as error:
        print(f"File error: {error}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
