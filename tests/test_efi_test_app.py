"""Structure of the test EFI application used by the OVMF boot test (T2).

Proof level: unit (the bytes and headers only). That the firmware runs it
is shown by the OVMF integration test, under root with BMK_QEMU=1.
"""

from __future__ import annotations

import json
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "integration"))

import efi_test_app  # noqa: E402
from test_loop_windows_uefi_ovmf import firmware_from_descriptors  # noqa: E402


class TestEfiAppImageTests(unittest.TestCase):
    def setUp(self):
        self.image = efi_test_app.make_test_efi_app()

    def header(self):
        pe = struct.unpack_from("<I", self.image, 0x3C)[0]
        machine, sections, _time, _symtab, _symbols, optional_size, characteristics = struct.unpack_from(
            "<HHIIIHH", self.image, pe + 4
        )
        return pe, machine, sections, optional_size, characteristics

    def test_dos_and_pe_signatures(self):
        self.assertEqual(self.image[:2], b"MZ")
        pe = self.header()[0]
        self.assertEqual(pe, 0x40)
        self.assertEqual(self.image[pe:pe + 4], b"PE\0\0")

    def test_coff_header_is_amd64_with_one_section_and_relocatable(self):
        _pe, machine, sections, optional_size, characteristics = self.header()
        self.assertEqual(machine, 0x8664)
        self.assertEqual(sections, 1)
        self.assertEqual(optional_size, 240)
        self.assertTrue(characteristics & 0x0002, msg="EXECUTABLE_IMAGE")
        self.assertFalse(characteristics & 0x0001, msg="RELOCS_STRIPPED must not be set")

    def test_optional_header_is_a_pe32_plus_efi_application(self):
        optional = self.header()[0] + 24
        self.assertEqual(struct.unpack_from("<H", self.image, optional)[0], 0x20B)
        entry, base_of_code = struct.unpack_from("<II", self.image, optional + 16)
        self.assertEqual((entry, base_of_code), (0x1000, 0x1000))
        section_alignment, file_alignment = struct.unpack_from("<II", self.image, optional + 32)
        self.assertEqual((section_alignment, file_alignment), (0x1000, 0x200))
        size_of_image, size_of_headers = struct.unpack_from("<II", self.image, optional + 56)
        self.assertEqual((size_of_image, size_of_headers), (0x2000, 0x200))
        self.assertEqual(struct.unpack_from("<H", self.image, optional + 68)[0], 10)
        directories = struct.unpack_from("<I", self.image, optional + 108)[0]
        self.assertEqual(directories, 16)
        self.assertEqual(self.image[optional + 112:optional + 240], bytes(128), msg="no data directories")

    def test_text_section_holds_the_code_at_the_entry_point(self):
        section = self.header()[0] + 24 + 240
        name, virtual_size, rva, raw_size, raw_pointer = struct.unpack_from("<8sIIII", self.image, section)
        self.assertEqual(name, b".text\0\0\0")
        self.assertEqual((rva, raw_size, raw_pointer), (0x1000, 0x200, 0x200))
        self.assertEqual(struct.unpack_from("<I", self.image, section + 36)[0], 0x60000020)
        code = efi_test_app.efi_test_code()
        self.assertEqual(virtual_size, len(code))
        self.assertEqual(self.image[raw_pointer:raw_pointer + len(code)], code)
        self.assertEqual(len(self.image), raw_pointer + raw_size)

    def test_code_writes_the_marker_to_the_debugcon_port(self):
        code = efi_test_app.efi_test_code()
        # lea rsi, [rel msg] points at the marker right after the code.
        displacement = struct.unpack_from("<i", code, 3)[0]
        self.assertEqual(code[7 + displacement:], efi_test_app.EFI_BOOT_MARKER + b"\n\0")
        self.assertIn(bytes.fromhex("66BAE900"), code, msg="mov dx, 0xE9")
        self.assertIn(b"\xEE", code[:0x18], msg="out dx, al")

    def test_image_is_deterministic(self):
        self.assertEqual(efi_test_app.make_test_efi_app(), self.image)


class OvmfFirmwareSelectionTests(unittest.TestCase):
    """The OVMF test picks its firmware from QEMU firmware descriptors."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="bmk-fw-"))
        self.addCleanup(shutil.rmtree, self.root, True)
        self.descriptors = self.root / "firmware"
        self.descriptors.mkdir()

    def firmware_file(self, name: str) -> str:
        path = self.root / name
        path.write_bytes(b"\0" * 16)
        return str(path)

    def descriptor(self, name: str, *, features=(), machines=("pc-i440fx-*", "pc-q35-*"), device="flash",
                   code="CODE.fd", variables="VARS.fd", interface="uefi", mode=None) -> None:
        mapping = {
            "device": device,
            "executable": {"filename": self.firmware_file(code), "format": "raw"},
            "nvram-template": {"filename": self.firmware_file(variables), "format": "raw"},
        }
        if mode:
            mapping["mode"] = mode
        data = {
            "interface-types": [interface],
            "mapping": mapping,
            "targets": [{"architecture": "x86_64", "machines": list(machines)}],
            "features": list(features),
        }
        (self.descriptors / name).write_text(json.dumps(data), encoding="utf-8")

    def test_plain_firmware_wins_over_secure_boot_and_unsuitable_ones(self):
        self.descriptor("10-secure.json", features=("secure-boot", "requires-smm"), code="SECURE.fd")
        self.descriptor("20-enrolled.json", features=("enrolled-keys",), code="ENROLLED.fd")
        self.descriptor("30-i440fx-only.json", machines=("pc-i440fx-*",), code="I440FX.fd")
        self.descriptor("40-memory.json", device="memory", code="MEMORY.fd")
        self.descriptor("45-stateless.json", mode="stateless", code="STATELESS.fd")
        self.descriptor("50-bios.json", interface="bios", code="BIOS.fd")
        self.descriptor("60-plain.json", features=("acpi-s3", "verbose-dynamic"), code="PLAIN.fd",
                        variables="PLAIN_VARS.fd")
        found = firmware_from_descriptors((self.descriptors,))
        self.assertIsNotNone(found)
        descriptor, code, variables = found
        self.assertEqual((descriptor.name, code.name, variables.name), ("60-plain.json", "PLAIN.fd", "PLAIN_VARS.fd"))

    def test_lowest_prefix_wins_among_suitable_ones(self):
        self.descriptor("70-second.json", code="SECOND.fd")
        self.descriptor("60-first.json", code="FIRST.fd")
        self.assertEqual(firmware_from_descriptors((self.descriptors,))[1].name, "FIRST.fd")

    def test_missing_files_or_broken_json_find_nothing(self):
        self.descriptor("60-plain.json")
        (self.root / "CODE.fd").unlink()
        (self.descriptors / "70-broken.json").write_text("{", encoding="utf-8")
        self.assertIsNone(firmware_from_descriptors((self.descriptors,)))
        self.assertIsNone(firmware_from_descriptors((self.root / "missing",)))


if __name__ == "__main__":
    unittest.main()
