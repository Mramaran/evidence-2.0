"""BEE 'EV Public Charging Stations Data' PDF (pdftotext -layout) -> one row per station location."""
from scripts.prepare_bee import locations

SAMPLE = """\
  IOCL       Govt.      Maharashtra   Akola                 Akola         Iocl Dealer Ns Road Akola                20.706500   77.005300 Type-II AC
                        Maharashtra   Akola                 Akola         Marina Station, Akola                                LEV AC Charge point
  IOCL       Govt.                                                                                                 20.706500   77.005300
  Tata Power Private    Maharashtra   Pune                  Pune          Baner Road, Pune, Maharashtra 411045      18.559000   73.789000 CCS-II
           Private      Taluka: Nagpur (Urban), District: Nagpur, State: Maharashtra, 440015       21.150000     79.080000          60    60    1
  junk 1.5 2.5 and a pin 411045 and a version 17017.2
"""


def test_locations_counts_chargers_per_distinct_location():
    df = locations(SAMPLE)
    assert list(df.columns) == ["lat", "lon", "n_chargers"]
    assert len(df) == 3                                    # Akola site twice, Pune, Nagpur
    akola = df[(df.lat == 20.7065) & (df.lon == 77.0053)]
    assert akola["n_chargers"].item() == 2
    assert df["n_chargers"].sum() == 4


def test_locations_drops_coordinates_outside_india():
    df = locations("  X  Y  Maharashtra  Z   51.507400   -0.127800\n  X  Y  Maharashtra  Z   12.000000   45.000000\n")
    assert df.empty and list(df.columns) == ["lat", "lon", "n_chargers"]
