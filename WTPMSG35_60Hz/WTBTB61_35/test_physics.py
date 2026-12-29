"""No PSSE dependency. Generator sign, weak field and operating point checks."""

import unittest

from calibrate_btb import calibrate, machine_ctrl
from run import fit, generate


class Physics(unittest.TestCase):
    def test_copper(self):
        for r in (0, 0.002, 0.01):
            for w in (650.0, 692.0, 990.0):
                for iq in (300.0, 731.0, 850.0):
                    id_, ud, uq, te, pe, pcu, _ = machine_ctrl(
                        r, 5e-5, 5e-5, 0.2352, 5, 2000.0, w, iq
                    )
                    self.assertAlmostEqual(te * w, pe + pcu, places=6)
                    self.assertGreaterEqual(pcu, 0)
                    self.assertLessEqual(id_, 0)
                    self.assertLessEqual(ud * ud + uq * uq, 2000**2 / 3 + 1e-6)

    def test_static(self):
        for i in range(50, 151):
            x = calibrate(i * 0.1)
            self.assertAlmostEqual(x["p_aero"], x["pe"] + x["pcu"], places=6)
            self.assertLessEqual(x["p_aero"], 1.0e6 + 0.01)
        self.assertAlmostEqual(
            fit(0.892047584, 0.000232225)["vwind"], 11.876837, places=5
        )
        self.assertRaises(ValueError, fit, 1.2, 0)
        self.assertRaises(ValueError, calibrate, n_units=500)

    def test_records(self):
        points = {b: (0.892047584, 0.000232225) for b in (15, 17)}
        for ref in (0, 15, 17):
            data = generate(points, ref)
            self.assertEqual(data.count(b"'WTBTB61' 1 1 7 46 11 55"), 2)
            self.assertEqual(data.count(b"'VSCDCT'"), 2)
            self.assertEqual(data.count(b"'GENCLS'"), int(bool(ref)))


if __name__ == "__main__":
    unittest.main()
