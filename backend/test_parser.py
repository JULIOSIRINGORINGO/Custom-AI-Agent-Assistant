import unittest
from parser import OrderParser, format_plain_text

class TestGarmentParser(unittest.TestCase):
    def setUp(self):
        # We initialize the parser without a DB session (which falls back to default dictionaries)
        self.parser = OrderParser(db_session=None)

    def test_case_1_ukuran_langsung(self):
        print("\n--- Test Case 1: Ukuran Langsung ---")
        input_text = "NSA PREMIUM BLACK S1 M5 L6 XL5 XXL1"
        res = self.parser.parse(input_text)
        
        self.assertEqual(len(res), 1)
        self.assertEqual(res[0]["brand"], "NSA PREMIUM")
        self.assertEqual(res[0]["color"], "BLACK")
        self.assertEqual(res[0]["total_qty"], 18)
        
        sizes = {item["size"]: item["qty"] for item in res[0]["sizes"]}
        self.assertEqual(sizes.get("S"), 1)
        self.assertEqual(sizes.get("M"), 5)
        self.assertEqual(sizes.get("L"), 6)
        self.assertEqual(sizes.get("XL"), 5)
        self.assertEqual(sizes.get("XXL"), 1)
        
        plain = format_plain_text(res)
        print(plain)
        self.assertIn("NSA PREMIUM\nBLACK\nS 1\nM 5\nL 6\nXL 5\nXXL 1\nTOTAL 18 PCS", plain)

    def test_case_2_ukuran_dengan_simbol(self):
        print("\n--- Test Case 2: Ukuran dengan Simbol ---")
        input_text = """NSA PREMIUM BLACK
S = 1
M = 5
L = 6
XL = 5
XXL = 1"""
        res = self.parser.parse(input_text)
        
        self.assertEqual(len(res), 1)
        self.assertEqual(res[0]["brand"], "NSA PREMIUM")
        self.assertEqual(res[0]["color"], "BLACK")
        self.assertEqual(res[0]["total_qty"], 18)
        
        plain = format_plain_text(res)
        print(plain)
        self.assertIn("TOTAL 18 PCS", plain)

    def test_case_3_daftar_nama_dan_ukuran(self):
        print("\n--- Test Case 3: Daftar Nama dan Ukuran ---")
        input_text = """NSA PREMIUM BLACK
1. Agustini Sinaga (M)
2. Novianti Naibaho (XXL)
3. Raminanda Batubara (M)
4. Febryani Sibarani (L)
5. Daniel Pasaribu (XL)
6. Nicholas Hutapea (XL)
7. Michael Siagian (L)
8. Samuel Pardosi (L)
9. Jose Sitorus (L)
10. Fabian Silalahi (XL)"""
        res = self.parser.parse(input_text)
        
        self.assertEqual(len(res), 1)
        self.assertEqual(res[0]["brand"], "NSA PREMIUM")
        self.assertEqual(res[0]["color"], "BLACK")
        self.assertEqual(res[0]["total_qty"], 10)
        
        sizes = {item["size"]: item["qty"] for item in res[0]["sizes"]}
        self.assertEqual(sizes.get("M"), 2)
        self.assertEqual(sizes.get("L"), 4)
        self.assertEqual(sizes.get("XL"), 3)
        self.assertEqual(sizes.get("XXL"), 1)
        
        plain = format_plain_text(res)
        print(plain)
        self.assertIn("TOTAL 10 PCS", plain)

    def test_case_4_multi_color_order(self):
        print("\n--- Test Case 4: Multi-Color Order ---")
        input_text = """NSA PREMIUM
BLACK
S 1
M 2
WHITE
L 3
XL 1"""
        res = self.parser.parse(input_text)
        
        # Expected two separate products (or grouped by color)
        self.assertEqual(len(res), 2)
        
        # Check first product (BLACK)
        self.assertEqual(res[0]["brand"], "NSA PREMIUM")
        self.assertEqual(res[0]["color"], "BLACK")
        self.assertEqual(res[0]["total_qty"], 3)
        
        # Check second product (WHITE)
        self.assertEqual(res[1]["brand"], "NSA PREMIUM")
        self.assertEqual(res[1]["color"], "WHITE")
        self.assertEqual(res[1]["total_qty"], 4)
        
        plain = format_plain_text(res)
        print(plain)
        self.assertIn("TOTAL 7 PCS", plain)

    def test_case_5_multi_product_order(self):
        print("\n--- Test Case 5: Multi-Product Order ---")
        input_text = """NSA PREMIUM BLACK S1 M2 L3
KPM POLO NAVY M1 XL2
ADIDAS DRIFIT WHITE L4 XXL1"""
        res = self.parser.parse(input_text)
        
        self.assertEqual(len(res), 3)
        
        # Product 1
        self.assertEqual(res[0]["brand"], "NSA PREMIUM")
        self.assertEqual(res[0]["color"], "BLACK")
        self.assertEqual(res[0]["total_qty"], 6)
        
        # Product 2
        self.assertEqual(res[1]["brand"], "KPM POLO")
        self.assertEqual(res[1]["color"], "NAVY")
        self.assertEqual(res[1]["total_qty"], 3)
        
        # Product 3
        self.assertEqual(res[2]["brand"], "ADIDAS DRIFIT")
        self.assertEqual(res[2]["color"], "WHITE")
        self.assertEqual(res[2]["total_qty"], 5)
        
        plain = format_plain_text(res)
        print(plain)
        self.assertIn("TOTAL 14 PCS", plain)

    def test_case_6_input_tanpa_merek(self):
        print("\n--- Test Case 6: Input Tanpa Merek ---")
        input_text = """BAJU HITAM POLOS
S 1
M 5
L 6
XL 5
XXL 1"""
        res = self.parser.parse(input_text)
        
        self.assertEqual(len(res), 1)
        # Should fall back to suggested brand (since DB is None, fallback is NSA PREMIUM)
        self.assertEqual(res[0]["brand"], "NSA PREMIUM")
        self.assertEqual(res[0]["brand_source"], "suggested")
        self.assertEqual(res[0]["requires_confirmation"], True)
        self.assertEqual(res[0]["total_qty"], 18)
        
        plain = format_plain_text(res)
        print(plain)
        self.assertIn("TOTAL 18 PCS", plain)

    def test_case_7_teks_bebas_dengan_noise(self):
        print("\n--- Test Case 7: Teks Bebas dengan Noise ---")
        input_text = """Bang ini orderan untuk besok ya
NSA PREMIUM BLACK S1 M2 L3
Tolong diproses duluan"""
        res = self.parser.parse(input_text)
        
        self.assertEqual(len(res), 1)
        self.assertEqual(res[0]["brand"], "NSA PREMIUM")
        self.assertEqual(res[0]["color"], "BLACK")
        self.assertEqual(res[0]["total_qty"], 6)
        
        plain = format_plain_text(res)
        print(plain)
        self.assertIn("TOTAL 6 PCS", plain)

    def test_case_8_typo_warna(self):
        print("\n--- Test Case 8: Typo Warna ---")
        input_text = "NSA PREMIUM BLCK S1 M2"
        res = self.parser.parse(input_text)
        
        self.assertEqual(len(res), 1)
        self.assertEqual(res[0]["brand"], "NSA PREMIUM")
        self.assertEqual(res[0]["color"], "BLACK") # typo 'BLCK' -> 'BLACK'
        self.assertEqual(res[0]["total_qty"], 3)
        
        plain = format_plain_text(res)
        print(plain)
        self.assertIn("TOTAL 3 PCS", plain)

    def test_case_9_single_line_multi_color(self):
        print("\n--- Test Case 9: Single-Line Multi-Color ---")
        input_text = "kpm polo black s1 l2 m3 red m4 l3 s5"
        res = self.parser.parse(input_text)
        
        self.assertEqual(len(res), 2)
        
        # Segment 1 (BLACK)
        self.assertEqual(res[0]["brand"], "KPM POLO")
        self.assertEqual(res[0]["color"], "BLACK")
        self.assertEqual(res[0]["total_qty"], 6)
        
        # Segment 2 (RED)
        self.assertEqual(res[1]["brand"], "KPM POLO")
        self.assertEqual(res[1]["color"], "RED")
        self.assertEqual(res[1]["total_qty"], 12)
        
        plain = format_plain_text(res)
        print(plain)
        self.assertIn("TOTAL 18 PCS", plain)

if __name__ == "__main__":
    unittest.main()
