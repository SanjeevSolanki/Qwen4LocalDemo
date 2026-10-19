from solution import roman_to_int
def test_cases():
    cases = {"I":1,"IV":4,"IX":9,"LVIII":58,"XL":40,"XCIX":99,"MCMXCIV":1994,"III":3}
    for k,v in cases.items():
        assert roman_to_int(k)==v, (k, roman_to_int(k), v)
