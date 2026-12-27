from app.cost import compute_cost_usd, estimate_tokens, usage_to_cost


def test_full_context_uncached_4m():
    # 4M input uncached = 4 * $0.05 = $0.20
    assert compute_cost_usd(4_000_000, 0, 0) == 0.2


def test_full_context_cached_4m():
    # 4M cached = 4 * $0.005 = $0.02
    assert compute_cost_usd(4_000_000, 4_000_000, 0) == 0.02


def test_output_1m():
    assert compute_cost_usd(0, 0, 1_000_000) == 0.25


def test_mixed_usage():
    # 1M prompt: 900k uncached + 100k cached; 10k output
    cost = compute_cost_usd(1_000_000, 100_000, 10_000)
    expected = 900_000 / 1e6 * 0.05 + 100_000 / 1e6 * 0.005 + 10_000 / 1e6 * 0.25
    assert abs(cost - expected) < 1e-9


def test_cached_capped_to_prompt():
    assert compute_cost_usd(1000, 5000, 0) == compute_cost_usd(1000, 1000, 0)


def test_usage_to_cost_subq_shape():
    usage = {
        "prompt_tokens": 1_000_000,
        "completion_tokens": 2_000,
        "total_tokens": 1_002_000,
        "prompt_tokens_details": {"cached_tokens": 900_000},
        "completion_tokens_details": {"reasoning_tokens": 1_500},
    }
    out = usage_to_cost(usage)
    assert out["prompt_tokens"] == 1_000_000
    assert out["cached_tokens"] == 900_000
    assert out["completion_tokens"] == 2_000
    assert out["reasoning_tokens"] == 1_500
    assert out["total_tokens"] == 1_002_000
    assert out["cost_usd"] == compute_cost_usd(1_000_000, 900_000, 2_000)


def test_usage_to_cost_none():
    out = usage_to_cost(None)
    assert out["cost_usd"] == 0.0
    assert out["prompt_tokens"] == 0


def test_estimate_tokens():
    assert estimate_tokens("") == 0
    assert estimate_tokens("abcd") == 1
    assert estimate_tokens("a" * 4000) == 1000
