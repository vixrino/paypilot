import pytest

from agent.tools.payroll import compute_employee, gross_components


def emp(**kw):
    base = {"id": "T1", "nom": "Test", "poste": "", "iban": "", "salaire_base": 3000.0, "heures": 151.67,
            "heures_sup": 0, "primes": 0, "absences": 0, "taux_pas": 0.0}
    return {**base, **kw}


def test_gross_equals_base_without_variables(rates):
    assert gross_components(emp(), rates)["gross"] == 3000.0


def test_overtime_tiers(rates):
    g = gross_components(emp(heures_sup=40), rates)
    hourly = 3000 / 151.67
    assert g["ot25_hours"] == pytest.approx(34.67)
    assert g["ot50_hours"] == pytest.approx(5.33)
    assert g["ot25_pay"] == pytest.approx(34.67 * hourly * 1.25, abs=0.01)
    assert g["ot50_pay"] == pytest.approx(5.33 * hourly * 1.5, abs=0.01)


def test_bonus_and_absence(rates):
    g = gross_components(emp(primes=200, absences=2), rates)
    assert g["gross"] == pytest.approx(3000 + 200 - 2 * 3000 / 21.67, abs=0.01)


def test_net_and_employer_cost(rates):
    res, _ = compute_employee(emp(taux_pas=0.05), rates)
    # employee contributions from rates.yaml: 6.9+0.4+4.01 on gross (below cap) + 9.7 on 98.25%
    expected_emp = 3000 * (0.069 + 0.004 + 0.0401) + 3000 * 0.9825 * 0.097
    assert res["employee_contrib"] == pytest.approx(expected_emp, abs=0.05)
    assert res["net_before_tax"] == pytest.approx(3000 - res["employee_contrib"], abs=0.01)
    assert res["net_taxable"] == pytest.approx(res["net_before_tax"] + 3000 * 0.9825 * 0.029, abs=0.02)
    assert res["pas"] == pytest.approx(res["net_taxable"] * 0.05, abs=0.01)
    assert res["net_pay"] == pytest.approx(res["net_before_tax"] - res["pas"], abs=0.01)
    assert res["employer_cost"] == pytest.approx(3000 + res["employer_contrib"], abs=0.01)
    assert 0.38 < res["employer_contrib"] / 3000 < 0.45


def test_ceiling_applies_above_pmss(rates):
    _, lines = compute_employee(emp(salaire_base=8000.0), rates)
    capped = next(line for line in lines if line["code"] == "VIEIL_PLAF")
    assert capped["base"] == rates["pmss"]


def test_default_pas_rate_when_missing(rates):
    res, _ = compute_employee(emp(taux_pas=None), rates)
    assert res["pas_rate"] == rates["default_pas_rate"]


def test_sample_totals_consistent(computed):
    p = computed.payroll
    assert len(p) == 25
    assert (p["gross"] - p["employee_contrib"] - p["pas"] - p["net_pay"]).abs().max() < 0.02
