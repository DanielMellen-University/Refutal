import unittest

from refutal.jsonio import InputError
from refutal.kani_playback import render_playback


class KaniPlaybackTests(unittest.TestCase):
    def test_renders_a_deterministic_rust_unit_test_without_external_code(self):
        source = render_playback("check_sample", ((3, 0), (255,)))
        self.assertEqual(source, render_playback("check_sample", ((3, 0), (255,))))
        self.assertNotEqual(source.splitlines()[1], render_playback("check_sample", ((4, 0),)).splitlines()[1])
        self.assertIn("#[test]", source)
        self.assertIn("vec![3, 0],", source)
        self.assertIn("kani::concrete_playback_run(concrete_vals, check_sample);", source)

    def test_revalidates_inputs_at_the_source_emission_boundary(self):
        for name, values in (("check); arbitrary(", ((3,),)), ("check", ((257,),)), ("check", ((True,),))):
            with self.subTest(name=name), self.assertRaises(InputError):
                render_playback(name, values)
