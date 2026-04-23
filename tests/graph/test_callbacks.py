from src.graph.callbacks import NodeEventEmitter


def test_emitter_no_queue():
    emitter = NodeEventEmitter()
    emitter.on_node_start("input_parse")
    emitter.on_node_end("input_parse", tokens_delta=100)
    assert len(emitter.events) == 2
    assert emitter.events[0]["type"] == "node_start"
    assert emitter.events[1]["tokens_delta"] == 100


def test_emitter_trace_json():
    emitter = NodeEventEmitter()
    emitter.on_node_start("draft_report")
    trace = emitter.to_trace_json()
    assert "draft_report" in trace
