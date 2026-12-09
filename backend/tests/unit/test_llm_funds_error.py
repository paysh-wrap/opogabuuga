"""D230: an out-of-credit LLM error tells the owner to add funds (and is not mistaken for a model-access error)."""

from app.connections.registry import explain_llm_error


def test_qwen_arrearage_says_add_funds():
    err = "Error code: 400 - Arrearage: Access denied, please make sure your account is in good standing"
    msg = explain_llm_error(err, "qwen", ["qwen-plus"])
    assert "Qwen (Alibaba) account needs funds" in msg and "model denied" not in msg


def test_quota_and_402_say_add_funds():
    assert "needs funds" in explain_llm_error("429 insufficient_quota", "kimi", [])
    assert "needs funds" in explain_llm_error("HTTP 402 Payment Required", "anthropic", [])


def test_model_denied_unchanged():
    msg = explain_llm_error("403 Access to model denied", "qwen", ["qwen-max"])
    assert "model denied: qwen-max" in msg and "needs funds" not in msg


def test_other_errors_unchanged():
    assert explain_llm_error("timeout", "qwen", []) == "timeout"
