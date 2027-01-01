from types import SimpleNamespace

import pytest

from shop.agent.tools import build_tools


class FakeVision:
    def __init__(self):
        self.calls = 0

    def invoke(self, messages):
        self.calls += 1
        return SimpleNamespace(content='{"search_query": "honey"}')


@pytest.fixture
def vision():
    return FakeVision()


@pytest.fixture
def tools(catalog, vision, tmp_path):
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir()
    return {t.name: t for t in build_tools(catalog, vision, str(upload_dir))}


def test_checkout_unknown_product(tools):
    assert "not found" in tools["checkout"].invoke({"product_id": 999})


def test_uploaded_image_is_described(tools, vision, tmp_path):
    image = tmp_path / "uploads" / "photo.png"
    image.write_bytes(b"fake image")
    assert "honey" in tools["describe_product_image"].invoke({"image_path": str(image)})
    assert vision.calls == 1


@pytest.mark.parametrize("name", ["outside.png", "uploads/notes.txt", "uploads/../outside.png"])
def test_image_tool_refuses_other_files(tools, vision, tmp_path, name):
    (tmp_path / "outside.png").write_bytes(b"private")
    (tmp_path / "uploads" / "notes.txt").write_text("private")
    result = tools["describe_product_image"].invoke({"image_path": str(tmp_path / name)})
    assert result.startswith("Error")
    assert vision.calls == 0
