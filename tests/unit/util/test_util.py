import argparse
import unittest.mock as mock

import jinja2
import semver
import util.util as util
import yaml


@mock.patch("util.repo.ls_tree")
def test_variants(mock_ls_tree):
    mock_ls_tree.return_value = [
        "build-scripts/patches/variant1/patch1",
        "build-scripts/patches/variant2/patch2",
    ]
    expected = ["classic", "variant1", "variant2"]
    result = util.variants("some_dir")
    assert result == expected


def test_recipe_name_tip():
    ver = semver.Version.parse("1.2.3")
    variant = "variant1"
    tip = True
    expected = "k8s-snap-tip-variant1"
    result = util.recipe_name(variant, ver, tip)
    assert result == expected


def test_recipe_name_non_tip():
    ver = semver.Version.parse("1.2.3")
    variant = "variant1"
    tip = False
    expected = "k8s-snap-1.2-variant1"
    result = util.recipe_name(variant, ver, tip)
    assert result == expected


@mock.patch("argparse.ArgumentParser.parse_args")
@mock.patch("util.util.setup_logging")
def test_setup_arguments(mock_setup_logging, mock_parse_args):
    mock_args = argparse.Namespace(dry_run=False, loglevel="INFO")
    mock_parse_args.return_value = mock_args
    parser = argparse.ArgumentParser()
    args = util.setup_arguments(parser)
    mock_setup_logging.assert_called_once_with(mock_args)
    assert args == mock_args


@mock.patch("util.util.LOG")
def test_setup_logging(mock_logger):
    mock_logger.root.level = 30  # WARNING
    mock_args = argparse.Namespace(dry_run=False, loglevel="INFO")
    util.setup_logging(mock_args)
    mock_logger.root.setLevel.assert_called_once_with(level="INFO")


def test_disabled_tracks_is_a_set_of_version_tuples():
    # Regression test: ensure_snap_builds.py and request_builds.py both do
    # `(ver.major, ver.minor) in util.DISABLED_TRACKS`, which raises
    # AttributeError if the constant is ever removed instead of emptied.
    assert isinstance(util.DISABLED_TRACKS, set)
    assert (1, 36) not in util.DISABLED_TRACKS


def _pins(track, base="24.04"):
    return util.patch_sqa_variables(track, {"base": base})["openstack_charms"]


def test_patch_sqa_variables_openstack_charms_released_tracks():
    pins = _pins("1.36")
    assert set(pins) == set(util.OPENSTACK_CHARMS)
    assert all(p == {"channel": "1.36/stable", "base": "24.04"} for p in pins.values())
    assert _pins("1.33")["cinder-csi"]["channel"] == "1.33/stable"


def test_patch_sqa_variables_openstack_charms_unpinned_tracks():
    assert _pins("1.31") == {}
    assert _pins("1.37") == {}
    assert _pins("2.0") == {}


def test_supported_bases():
    assert util.supported_bases((1, 31)) is None
    assert util.supported_bases((1, 32)) == ((20, 4), (26, 4))
    assert util.supported_bases((1, 35)) == ((22, 4), (26, 4))
    assert util.supported_bases((1, 36)) == ((24, 4), (26, 4))
    assert util.supported_bases((1, 41)) == ((24, 4), (26, 4))
    assert util.supported_bases((1, 42)) is None


def test_patch_sqa_variables_openstack_charms_base_ignores_k8s_test_base():
    for k8s_base in ("20.04", "22.04", "24.04", "26.04"):
        assert _pins("1.36", k8s_base)["cinder-csi"]["base"] == "24.04"
        assert _pins("1.33", k8s_base)["cinder-csi"]["base"] == "24.04"
        assert _pins("1.32", k8s_base)["cinder-csi"]["base"] == "22.04"


def test_patch_sqa_variables_openstack_charms_base_follows_published_bases():
    with mock.patch.object(util, "OPENSTACK_CHARMS_DEFAULT_MAX_BASE", (26, 4)):
        assert _pins("1.36")["cinder-csi"]["base"] == "26.04"
        assert _pins("1.32")["cinder-csi"]["base"] == "22.04"
    with mock.patch.object(util, "OPENSTACK_CHARMS_DEFAULT_MAX_BASE", (22, 4)):
        assert _pins("1.36") == {}


def test_patch_sqa_variables_openstack_charms_without_stable_release():
    pins = _pins("1.34")
    assert "openstack-integrator" not in pins
    assert set(pins) == {"cinder-csi", "openstack-cloud-controller"}


def test_openstack_charms_gate_is_a_released_range_with_a_base_policy():
    assert util.OPENSTACK_CHARMS_FIRST_TRACK <= util.OPENSTACK_CHARMS_LATEST_STABLE
    for minor in range(
        util.OPENSTACK_CHARMS_FIRST_TRACK[1], util.OPENSTACK_CHARMS_LATEST_STABLE[1] + 1
    ):
        assert util.supported_bases((1, minor)) is not None


def test_openstack_charms_pin_uses_track_with_stable_risk_for_any_input_channel():
    for risk in ("edge", "beta", "candidate", "stable"):
        variables = util.patch_sqa_variables("1.36", {"base": "24.04", "channel": f"1.36/{risk}"})
        assert variables["openstack_charms"]["cinder-csi"]["channel"] == "1.36/stable"


def _render_openstack_manifest(track):
    env = jinja2.Environment(
        loader=jinja2.FileSystemLoader("scripts/templates/canonical_k8s_sqa_addon")
    )
    variables = util.patch_sqa_variables(
        track,
        {
            "base": "24.04",
            "channel": f"{track}/candidate",
            "k8s_revision": 1,
            "k8s_worker_revision": 2,
        },
    )
    return yaml.safe_load(
        env.get_template("manifest_canonicalk8s_openstack.yaml.j2").render(variables)
    )


def test_openstack_manifest_renders_every_charm_from_util_list():
    for track in ("1.31", "1.34", "1.36", "1.37"):
        manifest = _render_openstack_manifest(track)
        app = util.patch_sqa_variables(track, {})["app"]
        assert {app(c) for c in util.OPENSTACK_CHARMS} <= set(manifest)


def test_openstack_manifest_pins_and_defaults():
    manifest = _render_openstack_manifest("1.34")
    assert manifest["openstack-integrator"] == {}
    assert manifest["cinder-csi"] == {"base": "ubuntu@24.04", "channel": "1.34/stable"}
    assert _render_openstack_manifest("1.37")["cinder-csi"] == {}
    assert _render_openstack_manifest("1.32")["cinder_csi"] == {
        "base": "ubuntu@22.04",
        "channel": "1.32/stable",
    }
