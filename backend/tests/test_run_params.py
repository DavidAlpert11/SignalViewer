"""Investigation step 5: what tells runs apart - constant signals and numbers in the file name."""
from app.store import Store
from study_clock import no_waiting  # noqa: F401


def test_constants_and_name_numbers(tmp_path):
    p = tmp_path / "mc_mass2.4_wind=8_run_012.csv"
    p.write_text("Time,Payload_kg,Speed\n0,2.4,1\n1,2.4,3\n2,2.4,2\n")
    st = Store()
    rid = st.open_file(str(p)).id
    ps = st.run_params()[rid]
    assert ps["Payload_kg"] == 2.4 and "Speed" not in ps
    assert ps["mass"] == 2.4 and ps["wind"] == 8 and ps["run"] == 12


def test_a_lone_letter_before_a_number_is_an_id(tmp_path):
    """lecturer 3.8: s01_cohen ... s06_friedman are students, not a parameter "s" = 1..6"""
    from svcore.runinfo import name_numbers
    assert name_numbers("s01_cohen.csv") == {}
    assert name_numbers("t3_s_2_take.csv") == {}
    assert name_numbers("s01_kp=2_mass1.5.csv") == {"kp": 2.0, "mass": 1.5}
    assert name_numbers("k=3.csv") == {"k": 3.0}
