// This file is part of www.nand2tetris.org
// and the book "The Elements of Computing Systems"
// by Nisan and Schocken, MIT Press.
// File name: projects/04/Fill.asm

// Runs an infinite loop that listens to the keyboard input.
// When a key is pressed (any key), the program blackens the screen,
// i.e. writes "black" in every pixel;
// the screen should remain fully black as long as the key is pressed. 
// When no key is pressed, the program clears the screen, i.e. writes
// "white" in every pixel;
// the screen should remain fully clear as long as no key is pressed.

 (START)
    @KBD
    D=M

    @CLEAR
    D;JEQ

    @color
    M=-1
    @DRAW
    0;JMP

(CLEAR)
    @color
    M=0

(DRAW)
    @SCREEN
    D=A
    @pixel
    M=D

(LOOP)
    @pixel
    D=M
    @24576
    D=A-D
    @START
    D;JLE

    @color
    D=M
    @pixel
    A=M
    M=D

    @pixel
    M=M+1

    @LOOP
    0;JMP