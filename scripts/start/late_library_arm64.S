/* late_library.S for Linux on arm64. There x16 and x17 are the registers that a linker's table may change between a call
   and the function called, so the place of the slot goes to `first_call` in x16, and no function needs a second jump. */

.macro LATER library, name
    .section .text.\name, "ax", %progbits
    .globl \name
    .type \name, %function
    .p2align 4
\name:
    adrp x16, slot_\name
    add x16, x16, :lo12:slot_\name
    ldar x17, [x16] /* whoever sees the function also sees the library that another thread has loaded */
    br x17
    .size \name, . - \name

    .section .data.rel.\name, "aw", %progbits
    .p2align 3
slot_\name:
    .quad first_call
    .byte \library
    .asciz "\name"
.endm

    .text
    .type first_call, %function
    .p2align 2
first_call:
    .cfi_startproc
    stp x29, x30, [sp, #-224]!
    .cfi_def_cfa_offset 224
    .cfi_offset 29, -224
    .cfi_offset 30, -216
    mov x29, sp
    stp x0, x1, [sp, #16]
    stp x2, x3, [sp, #32]
    stp x4, x5, [sp, #48]
    stp x6, x7, [sp, #64]
    stp x8, x16, [sp, #80] /* x8 has the place for a large result */
    stp q0, q1, [sp, #96]
    stp q2, q3, [sp, #128]
    stp q4, q5, [sp, #160]
    stp q6, q7, [sp, #192]
    mov x0, x16
    bl bloodparse_find_function
    ldp x0, x1, [sp, #16]
    ldp x2, x3, [sp, #32]
    ldp x4, x5, [sp, #48]
    ldp x6, x7, [sp, #64]
    ldp x8, x16, [sp, #80]
    ldp q0, q1, [sp, #96]
    ldp q2, q3, [sp, #128]
    ldp q4, q5, [sp, #160]
    ldp q6, q7, [sp, #192]
    ldp x29, x30, [sp], #224
    .cfi_restore 30
    .cfi_restore 29
    .cfi_def_cfa_offset 0
    ldr x17, [x16]
    br x17
    .cfi_endproc
    .size first_call, . - first_call

    .section .note.GNU-stack, "", %progbits
