/* Private virtual memory of the simulator. This is not a camera image. */
ENTRY(lab_start)
SECTIONS {
 . = 0x10000;
 .text : { *(.text*) *(.rodata*) }
 .data : { *(.data*) }
 .bss (NOLOAD) : { *(.bss*) *(COMMON) *(.far) }
 ASSERT(. < 0xe00000, "simulator stack collision")
 /DISCARD/ : { *(.ARM.exidx*) *(.ARM.attributes) *(.comment) *(.note*) }
}
