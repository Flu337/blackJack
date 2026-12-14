import pytest

from engine.cards import Card
from engine.analysis import analyze
from engine.profile import ProbabilityProfile
from engine.rules import Rules
from engine.simulator import (
    MonteCarloSimulator,
    SimulationCancelled,
)


def cards(*ranks):
    return [Card(r) for r in ranks]


@pytest.fixture()
def sim():
    return MonteCarloSimulator(Rules(), ProbabilityProfile())


def test_sample_sizes_supported(sim):
    result = sim.simulate(cards("10", "7"), cards("8"), action="STAND", samples=10_000, seed=7)
    assert result.samples == 10_000
    assert result.action == "STAND"


@pytest.mark.parametrize("action", ["STAND", "HIT", "DOUBLE", "SPLIT"])
def test_simulation_matches_exact(sim, action):
    player = cards("8", "8")
    dealer = cards("9")
    analysis = analyze(player, dealer, sim.rules, sim.profile)
    result = sim.simulate(player, dealer, action=action, samples=100_000, seed=42)
    exact = analysis.actions[action].ev
    assert abs(result.ev - exact) < 0.035, (action, result.ev, exact)
    assert 0.0 <= result.p_win <= 1.0
    assert 0.0 <= result.p_loss <= 1.0


def test_probabilities_sum_to_one(sim):
    result = sim.simulate(cards("9", "7"), cards("6"), action="HIT", samples=20_000, seed=3)
    assert abs(result.p_win + result.p_loss + result.p_push - 1.0) < 1e-9


@pytest.mark.parametrize("action", ["STAND", "HIT"])
def test_simulation_matches_exact_after_dealer_peek(sim, action):
    player = cards("10", "7")
    dealer = cards("10")
    analysis = analyze(player, dealer, sim.rules, sim.profile)
    result = sim.simulate(player, dealer, action=action, samples=100_000, seed=11)
    exact = analysis.actions[action].ev
    assert analysis.dealer_natural_excluded > 0
    assert abs(result.ev - exact) < 0.035, (action, result.ev, exact)


def test_seed_is_reproducible(sim):
    a = sim.simulate(cards("10", "6"), cards("10"), action="HIT", samples=20_000, seed=99)
    b = sim.simulate(cards("10", "6"), cards("10"), action="HIT", samples=20_000, seed=99)
    assert a.ev == b.ev
    assert a.p_win == b.p_win


def test_progress_callback(sim):
    seen = []

    def progress(done, total):
        seen.append((done, total))

    sim.simulate(cards("10", "7"), cards("9"), action="HIT", samples=30_000,
                 seed=1, progress=progress)
    assert seen
    assert seen[-1] == (30_000, 30_000)


def test_cancellation(sim):
    with pytest.raises(SimulationCancelled):
        sim.simulate(cards("10", "7"), cards("9"), action="HIT", samples=100_000,
                     seed=1, cancel=lambda: True)


def test_unavailable_action_rejected(sim):
    with pytest.raises(ValueError):
        sim.simulate(cards("10", "7"), cards("9"), action="SPLIT", samples=1000)


def test_surrender_simulation(sim):
    result = sim.simulate(cards("10", "6"), cards("10"), action="SURRENDER",
                          samples=1000, seed=1)
    assert result.ev == -0.5
    assert result.p_loss == 1.0


def test_default_action_matches_recommendation(sim):
    result = sim.simulate(cards("10", "Q"), cards("6"), samples=10_000, seed=5)
    assert result.action == "STAND"
