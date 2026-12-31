/* Loads PDFium and the C library's mathematics (libm) when one of their functions is first called, for Linux on x86-64
   (late_library_arm64.S is the same for arm64).
   Reading an Office file needs neither, and loading them takes longer than reading a small one.

   Each function gets a jump through a slot. The slot first leads to `first_call`, which has `bloodparse_find_function`
   (late_library.c) put the real function there, so that later calls cost what they cost through a linker's table. Nothing
   here knows what a function takes: its arguments stay in the registers and on the stack.

   build_start_libraries.sh writes one line `LATER library, name` for each function. Each has sections of its own, so a
   program only gets those that it calls. */

.macro LATER library, name
    .section .text.\name, "ax", @progbits
    .globl \name
    .type \name, @function
    .p2align 4
\name:
    jmp *slot_\name(%rip)
first_\name:
    lea slot_\name(%rip), %r11
    jmp first_call
    .size \name, . - \name

    .section .data.rel.\name, "aw", @progbits
    .p2align 3
slot_\name:
    .quad first_\name
    .byte \library
    .asciz "\name"
.endm

    .text
    .type first_call, @function
first_call:
    .cfi_startproc
    push %r11 /* which also aligns the stack */
    .cfi_adjust_cfa_offset 8
    sub $192, %rsp
    .cfi_adjust_cfa_offset 192
    mov %rdi, (%rsp)
    mov %rsi, 8(%rsp)
    mov %rdx, 16(%rsp)
    mov %rcx, 24(%rsp)
    mov %r8, 32(%rsp)
    mov %r9, 40(%rsp)
    mov %rax, 48(%rsp)
    movaps %xmm0, 64(%rsp)
    movaps %xmm1, 80(%rsp)
    movaps %xmm2, 96(%rsp)
    movaps %xmm3, 112(%rsp)
    movaps %xmm4, 128(%rsp)
    movaps %xmm5, 144(%rsp)
    movaps %xmm6, 160(%rsp)
    movaps %xmm7, 176(%rsp)
    mov %r11, %rdi
    call bloodparse_find_function
    mov (%rsp), %rdi
    mov 8(%rsp), %rsi
    mov 16(%rsp), %rdx
    mov 24(%rsp), %rcx
    mov 32(%rsp), %r8
    mov 40(%rsp), %r9
    mov 48(%rsp), %rax
    movaps 64(%rsp), %xmm0
    movaps 80(%rsp), %xmm1
    movaps 96(%rsp), %xmm2
    movaps 112(%rsp), %xmm3
    movaps 128(%rsp), %xmm4
    movaps 144(%rsp), %xmm5
    movaps 160(%rsp), %xmm6
    movaps 176(%rsp), %xmm7
    add $192, %rsp
    .cfi_adjust_cfa_offset -192
    pop %r11
    .cfi_adjust_cfa_offset -8
    jmp *(%r11)
    .cfi_endproc
    .size first_call, . - first_call

    .section .note.GNU-stack, "", @progbits

