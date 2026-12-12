"""Unit tests for settingsmeta parsing and form building (issue #5)."""

import json

from ovos_skill_config.settingsmeta import build_form, load_settingsmeta

META = {
    "skillMetadata": {
        "sections": [
            {
                "name": "Account",
                "fields": [
                    {"type": "label", "label": "Get a key at example.com"},
                    {"name": "api_key", "type": "password", "label": "API Key"},
                    {
                        "name": "units",
                        "type": "select",
                        "label": "Units",
                        "options": "Metric|metric;Imperial|imperial",
                        "value": "metric",
                    },
                    {"name": "verbose", "type": "checkbox", "label": "Verbose"},
                    {"name": "radius", "type": "number", "label": "Radius"},
                    {"name": "color", "type": "colorpicker", "label": "Color"},
                ],
            }
        ]
    }
}


def _fields_by_name(sections):
    return {f["name"]: f for s in sections for f in s["fields"] if f.get("name")}


class TestLoadSettingsmeta:
    def test_missing_returns_none(self, tmp_path):
        assert load_settingsmeta(tmp_path) is None

    def test_json_loaded(self, tmp_path):
        (tmp_path / "settingsmeta.json").write_text(json.dumps(META))
        assert load_settingsmeta(tmp_path) == META

    def test_malformed_json_returns_none(self, tmp_path):
        (tmp_path / "settingsmeta.json").write_text("{not json")
        assert load_settingsmeta(tmp_path) is None

    def test_yaml_only_is_ignored(self, tmp_path):
        # No YAML parser is a dependency; a yaml-only meta falls back.
        (tmp_path / "settingsmeta.yaml").write_text("skillMetadata: {}\n")
        assert load_settingsmeta(tmp_path) is None


class TestBuildForm:
    def test_no_meta_is_unchanged_fallback(self):
        settings = {"b": True, "a": 1}
        sections, extras = build_form(None, settings)
        assert sections == []
        assert extras == settings
        assert list(extras) == ["b", "a"]

    def test_labels_sections_and_options_used(self):
        sections, _ = build_form(META, {"units": "imperial"})
        assert [s["name"] for s in sections] == ["Account"]
        fields = _fields_by_name(sections)
        assert fields["api_key"]["label"] == "API Key"
        assert fields["api_key"]["input"] == "password"
        assert fields["units"]["options"] == [
            {"label": "Metric", "value": "metric"},
            {"label": "Imperial", "value": "imperial"},
        ]
        assert fields["units"]["value"] == "imperial"

    def test_label_type_rendered_as_text(self):
        sections, _ = build_form(META, {})
        first = sections[0]["fields"][0]
        assert first["input"] == "label"
        assert first["label"] == "Get a key at example.com"

    def test_unknown_type_degrades_to_text(self):
        sections, _ = build_form(META, {})
        assert _fields_by_name(sections)["color"]["input"] == "text"

    def test_meta_default_used_when_key_absent(self):
        sections, _ = build_form(META, {})
        assert _fields_by_name(sections)["units"]["value"] == "metric"

    def test_checkbox_and_number_coerced(self):
        sections, _ = build_form(META, {"verbose": "true", "radius": 5})
        fields = _fields_by_name(sections)
        assert fields["verbose"]["value"] is True
        assert fields["radius"]["value"] == 5

    def test_extra_keys_kept_in_order(self):
        settings = {"zzz": 1, "units": "metric", "legacy": True}
        _, extras = build_form(META, settings)
        assert extras == {"zzz": 1, "legacy": True}

    def test_meta_without_skillmetadata_wrapper(self):
        sections, _ = build_form(META["skillMetadata"], {})
        assert sections[0]["name"] == "Account"
