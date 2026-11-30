"""Task 4 (v4 plan): d-separation and back-door adjustment sets."""
from src.dmgap import dag


def test_confounder_triangle():
    e = (("Z", "X"), ("Z", "Y"), ("X", "Y"))
    assert dag.minimal_adjustment_sets(e, "X", "Y") == [frozenset({"Z"})]


def test_collider_never_adjusted():
    e = (("X", "C"), ("Y", "C"), ("X", "Y"))
    sets = dag.minimal_adjustment_sets(e, "X", "Y")
    assert sets == [frozenset()]


def test_m_bias_needs_nothing():
    e = (("A", "X"), ("A", "M"), ("B", "M"), ("B", "Y"), ("X", "Y"))
    assert dag.minimal_adjustment_sets(e, "X", "Y") == [frozenset()]
    assert not dag.d_separated(e, "X", "Y", {"M"}, drop_out_of="X")


def test_d_separation_chain_and_fork():
    chain = (("A", "B"), ("B", "C"))
    assert dag.d_separated(chain, "A", "C", {"B"})
    assert not dag.d_separated(chain, "A", "C", set())


def test_unobserved_node_not_offered():
    e = (("U", "X"), ("U", "Y"), ("X", "Y"))
    assert dag.minimal_adjustment_sets(e, "X", "Y", observed={"X", "Y"}) == []


def test_study_dag_p3():
    sets = dag.minimal_adjustment_sets(dag.EDGES, "linkage", "deaths", observed=dag.OBSERVED)
    assert sets, "no valid adjustment set"
    assert any("prog_quality" in s for s in sets)
    assert all("deaths_dr" not in s for s in sets)
    assert dag.P3_ADJUST in sets
