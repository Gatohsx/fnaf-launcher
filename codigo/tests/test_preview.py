import unittest

import preview


class PreviewTest(unittest.TestCase):
    def test_solo_deja_navegar(self):
        self.assertTrue(preview.browses("candy3", ("section", "extras")))
        self.assertTrue(preview.browses("tga", ("action", "fases")))
        self.assertTrue(preview.browses("itp", ("entry", "Salas", [], None)))
        for kind, action in (("candy3", ("unlock",)), ("candy", ("unlock",)), ("world", ("money", 1)),
                             ("tga", ("action", "vida")), ("tga", ("item", 0)), ("itp", ("entry", "x", "borrar", "")),
                             ("candy2", ("night", 1)), ("ps", ("rescue", "x"))):
            self.assertFalse(preview.browses(kind, action), (kind, action))


if __name__ == "__main__":
    unittest.main()
