import struct
import sys
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import buscar_en_exe as game
import sonidos


class SoundBankTests(unittest.TestCase):
    def test_reads_name_and_audio(self):
        name, audio = "risa", b"RIFF....datos"
        data = name.encode("utf-16le") + audio
        packed = zlib.compress(data)
        bank = struct.pack("<I7I I", 1, 1, 0, 1, len(data), 1, 0, len(name), len(packed)) + packed
        self.assertEqual(list(game.sounds(bank)), [(name, audio)])

    def test_file_names_are_safe(self):
        self.assertEqual(sonidos.file_name(7, 'a/b:c?', b"RIFF"), "007 a_b_c_.wav")
        self.assertEqual(sonidos.file_name(8, "..", b"ID3\x03"), "008 sonido.mp3")


if __name__ == "__main__":
    unittest.main()
