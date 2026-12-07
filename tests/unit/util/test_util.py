import argparse
import unittest.mock as mock

import semver
import util.util as util


@mock.patch("util.repo.ls_tree")
def test_flavors(mock_ls_tree):
    mock_ls_tree.return_value = [
        "build-scripts/patches/flavor1/patch1",
        "build-scripts/patches/flavor2/patch2",
    ]
    expected = ["classic", "flavor1", "flavor2"]
    result = util.flavors("some_dir")
    assert result == expected


def test_recipe_name_tip():
    ver = semver.Version.parse("1.2.3")
    flavor = "flavor1"
    tip = True
    expected = "k8s-snap-tip-flavor1"
    result = util.recipe_name(flavor, ver, tip)
    assert result == expected


def test_recipe_name_non_tip():
    ver = semver.Version.parse("1.2.3")
    flavor = "flavor1"
    tip = False
    expected = "k8s-snap-1.2-flavor1"
    result = util.recipe_name(flavor, ver, tip)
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


def test_patch_sqa_variables_openstack_charms_base_is_capped():
    assert _pins("1.36", "26.04")["cinder-csi"]["base"] == "24.04"
    assert _pins("1.35", "22.04")["cinder-csi"]["base"] == "22.04"
    assert _pins("1.32", "24.04")["cinder-csi"]["base"] == "22.04"


def test_patch_sqa_variables_openstack_charms_without_stable_release():
    pins = _pins("1.34")
    assert "openstack-integrator" not in pins
    assert set(pins) == {"cinder-csi", "openstack-cloud-controller"}


def test_openstack_charms_gate_is_a_released_range():
    assert util.OPENSTACK_CHARMS_FIRST_TRACK <= util.OPENSTACK_CHARMS_LATEST_STABLE
