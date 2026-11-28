"""A tiny x86-64 UEFI application for the OVMF boot test (T2).

The OVMF integration test puts this program where a Windows ISO keeps its
x64 UEFI loader (``efi/boot/bootx64.efi`` on the NTFS partition). If the
firmware starts the BootMediaKit UEFI media, UEFI:NTFS loads its NTFS
driver and then this program, which writes ``EFI_BOOT_MARKER`` to the QEMU
debugcon port (0xE9) and halts.

The image is built from the bytes below when the test runs; no binary file
is stored in the repository, nothing is downloaded and the installer does
not ship it (it lives only in the tests, like the test ``bootmgr`` of the
Legacy test). Proof level: QEMU/OVMF with a test EFI program; it does not
prove that a real Windows Setup starts (docs/INVARIANTS.md D6).
"""

from __future__ import annotations

import struct

EFI_BOOT_MARKER = b"BMK-EFI-BOOT-OK"

FILE_ALIGNMENT = 0x200
SECTION_ALIGNMENT = 0x1000
TEXT_RVA = 0x1000
IMAGE_FILE_MACHINE_AMD64 = 0x8664
# EXECUTABLE_IMAGE | LARGE_ADDRESS_AWARE. RELOCS_STRIPPED is deliberately
# not set: the EDK2 loader refuses a relocs-stripped image that it cannot
# load at its preferred base, and the code below needs no relocation.
COFF_CHARACTERISTICS = 0x0002 | 0x0020
PE32_PLUS_MAGIC = 0x20B
IMAGE_SUBSYSTEM_EFI_APPLICATION = 10
NUMBER_OF_DATA_DIRECTORIES = 16
OPTIONAL_HEADER_SIZE = 112 + 8 * NUMBER_OF_DATA_DIRECTORIES  # 240 for PE32+
# CNT_CODE | MEM_EXECUTE | MEM_READ
TEXT_CHARACTERISTICS = 0x00000020 | 0x20000000 | 0x40000000


def efi_test_code() -> bytes:
    """Position-independent x86-64 code that prints EFI_BOOT_MARKER.

    UEFI enters the image at AddressOfEntryPoint in 64-bit long mode, ring
    0, with (ImageHandle, SystemTable) in rcx/rdx, which the program does
    not need. Port I/O is allowed there. Assembly (NASM syntax, BITS 64):

        start:  lea  rsi, [rel msg]      ; 48 8D 35 11 00 00 00  msg - (start + 7) = 0x11
                mov  dx, 0xE9            ; 66 BA E9 00          QEMU debugcon port
                cld                      ; FC
        print:  lodsb                    ; AC                   (offset 0x0C)
                test al, al              ; 84 C0
                jz   halt                ; 74 03
                out  dx, al              ; EE
                jmp  print               ; EB F8                0x0C - 0x14 = -8
        halt:   cli                      ; FA                   (offset 0x14)
        stop:   hlt                      ; F4
                jmp  stop                ; EB FD                0x15 - 0x18 = -3
        msg:    db "BMK-EFI-BOOT-OK", 10, 0                      ; (offset 0x18)

    It never returns: the test stops QEMU once the marker is seen.
    """
    code = bytes.fromhex(
        "488D3511000000" "66BAE900" "FC"
        "AC" "84C0" "7403" "EE" "EBF8"
        "FA" "F4" "EBFD"
    )
    assert len(code) == 0x18 and 0x07 + 0x11 == len(code)
    return code + EFI_BOOT_MARKER + b"\n\0"


def make_test_efi_app() -> bytes:
    """A minimal PE32+ EFI application image with one .text section.

    Layout (file offsets):

        0x000  DOS header: "MZ", e_lfanew (offset 0x3C) = 0x40
        0x040  "PE\\0\\0"
        0x044  COFF header (20 bytes): Machine AMD64, 1 section,
               SizeOfOptionalHeader 240, Characteristics 0x0022
        0x058  Optional header PE32+ (240 bytes): Magic 0x20B,
               SizeOfCode 0x200, AddressOfEntryPoint = BaseOfCode = 0x1000,
               ImageBase 0, SectionAlignment 0x1000, FileAlignment 0x200,
               SizeOfImage 0x2000, SizeOfHeaders 0x200, Subsystem 10 (EFI
               application), 16 data directories, all empty (no imports,
               no relocations, no certificate)
        0x148  Section header ".text" (40 bytes): VirtualSize = code size,
               VirtualAddress 0x1000, SizeOfRawData 0x200,
               PointerToRawData 0x200, Characteristics 0x60000020
        0x200  .text: efi_test_code(), zero padded to 0x200 bytes
    """
    code = efi_test_code()
    raw_size = FILE_ALIGNMENT
    assert len(code) <= raw_size
    size_of_image = TEXT_RVA + SECTION_ALIGNMENT

    dos = bytearray(0x40)
    dos[0:2] = b"MZ"
    struct.pack_into("<I", dos, 0x3C, 0x40)

    coff = struct.pack(
        "<HHIIIHH",
        IMAGE_FILE_MACHINE_AMD64, 1, 0, 0, 0, OPTIONAL_HEADER_SIZE, COFF_CHARACTERISTICS,
    )
    optional = struct.pack(
        "<HBBIIIIIQIIHHHHHHIIIIHHQQQQII",
        PE32_PLUS_MAGIC, 0, 0,          # Magic, linker version
        raw_size, 0, 0,                 # SizeOfCode, initialised, uninitialised data
        TEXT_RVA, TEXT_RVA,             # AddressOfEntryPoint, BaseOfCode
        0,                              # ImageBase
        SECTION_ALIGNMENT, FILE_ALIGNMENT,
        0, 0, 0, 0, 0, 0,               # OS, image and subsystem versions
        0,                              # Win32VersionValue
        size_of_image, FILE_ALIGNMENT,  # SizeOfImage, SizeOfHeaders
        0,                              # CheckSum
        IMAGE_SUBSYSTEM_EFI_APPLICATION, 0,  # Subsystem, DllCharacteristics
        0, 0, 0, 0,                     # stack and heap reserve/commit
        0,                              # LoaderFlags
        NUMBER_OF_DATA_DIRECTORIES,
    ) + bytes(8 * NUMBER_OF_DATA_DIRECTORIES)
    assert len(optional) == OPTIONAL_HEADER_SIZE
    section = struct.pack(
        "<8sIIIIIIHHI",
        b".text", len(code), TEXT_RVA, raw_size, FILE_ALIGNMENT, 0, 0, 0, 0, TEXT_CHARACTERISTICS,
    )

    headers = bytes(dos) + b"PE\0\0" + coff + optional + section
    assert len(headers) == 0x148 + 40 <= FILE_ALIGNMENT
    return headers.ljust(FILE_ALIGNMENT, b"\0") + code.ljust(raw_size, b"\0")
