from crossbar.core.usage import UsageAccumulator


def test_accumulator_starts_zeroed():
    event = UsageAccumulator().build()
    assert event.input_tokens == 0
    assert event.output_tokens == 0
    assert event.cache_write_tokens == {}


def test_accumulator_sums_tokens():
    acc = UsageAccumulator()
    acc.add_input(100)
    acc.add_input(50)
    acc.add_output(200)
    acc.add_reasoning(40)
    acc.add_cache_read(10)
    acc.add_cache_write("5m", 25)
    acc.add_cache_write("5m", 15)
    acc.add_cache_write("1h", 5)
    acc.add_fee("built_in_web_search", 0.02)
    event = acc.build()
    assert event.input_tokens == 150
    assert event.output_tokens == 200
    assert event.reasoning_tokens == 40
    assert event.cache_read_tokens == 10
    assert event.cache_write_tokens == {"5m": 40, "1h": 5}
    assert event.per_call_fees == {"built_in_web_search": 0.02}
