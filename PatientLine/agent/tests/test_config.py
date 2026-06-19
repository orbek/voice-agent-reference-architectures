"""Provider config encodes the five-BAA problem and refuses non-compliant production."""

from patientline.config import AgentConfig


def test_synthetic_mode_is_permissive():
    cfg = AgentConfig(mode="synthetic", slots=AgentConfig._default_slots())
    assert cfg.validate() == []  # placeholders are fine locally; no real PHI flows


def test_production_refuses_uncovered_phi_hops():
    cfg = AgentConfig(mode="production", slots=AgentConfig._default_slots())
    problems = cfg.validate()
    assert problems  # every PHI hop is uncovered by default
    # one problem per PHI hop
    assert len(problems) == len(cfg.phi_hops())


def test_production_ok_when_all_baa_covered():
    cfg = AgentConfig(mode="production", slots=AgentConfig._default_slots())
    for slot in cfg.slots.values():
        slot.baa_covered = True
        slot.in_scope_service = True
    assert cfg.validate() == []
    cfg.require_valid()  # should not raise


def test_require_valid_raises_in_bad_production():
    cfg = AgentConfig(mode="production", slots=AgentConfig._default_slots())
    try:
        cfg.require_valid()
        raise AssertionError("expected RuntimeError")
    except RuntimeError as e:
        assert "BAA" in str(e)
