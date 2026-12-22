from importlib.metadata import version

import mistake_review


def test_package_import():
    assert mistake_review.__name__ == "mistake_review"
    assert version("mistake-review") == "0.1.0"
