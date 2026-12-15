from pagerless.core.errors import AllProvidersFailed, AppError, ProviderError, Timeout
from pagerless.core.result import Err, Ok, Result


def _divide(a: int, b: int) -> Result[float]:
    if b == 0:
        return Err(AppError(message="division by zero"))
    return Ok(a / b, meta={"provider": "math"})


def test_ok_carries_value_and_meta() -> None:
    result = _divide(6, 3)

    assert isinstance(result, Ok)
    assert result.value == 2.0
    assert result.meta["provider"] == "math"


def test_err_carries_typed_error_with_stable_code() -> None:
    result = _divide(1, 0)

    assert isinstance(result, Err)
    assert result.error.code == "internal"


def test_all_providers_failed_keeps_each_cause() -> None:
    error = AllProvidersFailed(
        message="no metrics backend answered",
        domain="metrics",
        causes=(Timeout(message="prometheus timed out"), ProviderError("down", provider="fake")),
    )

    assert error.code == "all_providers_failed"
    assert [cause.code for cause in error.causes] == ["timeout", "provider_error"]
