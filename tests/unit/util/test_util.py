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


def test_patch_sqa_variables_openstack_charms_track():
    assert util.patch_sqa_variables("1.35", {})["openstack_charms_track"] is None
    assert util.patch_sqa_variables("1.36", {})["openstack_charms_track"] == "1.36"
    assert util.patch_sqa_variables("1.37", {})["openstack_charms_track"] == "1.37"
    assert util.patch_sqa_variables("2.0", {})["openstack_charms_track"] == "2.0"
