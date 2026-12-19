"""Tests for the 0.1.x deploy code's delete fixes, using a fake S3 client."""

import argparse

import pytest

from stasis.config import StasisError
from stasis.s3 import S3


class FakeClient:
    def __init__(self, fail_keys=()):
        self.calls = []
        self.fail_keys = set(fail_keys)

    def delete_objects(self, Bucket, Delete):
        keys = [o["Key"] for o in Delete["Objects"]]
        self.calls.append(keys)
        return {
            "Errors": [
                {"Key": k, "Code": "AccessDenied", "Message": "no"}
                for k in keys
                if k in self.fail_keys
            ]
        }


@pytest.fixture
def s3(make_conf):
    conf = make_conf(S3_BUCKET="bucket")
    return S3(argparse.Namespace(dry_run=False), conf)


def test_deletes_each_key_once_in_batches_of_1000(s3):
    client = FakeClient()
    keys = [f"k{i}" for i in range(2500)]
    s3.delete_from_s3(keys, client)
    assert [len(c) for c in client.calls] == [1000, 1000, 500]
    assert sum(client.calls, []) == keys


def test_delete_errors_are_reported(s3):
    with pytest.raises(StasisError, match="1 of 2 deletes failed"):
        s3.delete_from_s3(["a", "b"], FakeClient(fail_keys={"b"}))


def test_dry_run_deletes_nothing(make_conf):
    s3 = S3(argparse.Namespace(dry_run=True), make_conf(S3_BUCKET="bucket"))
    client = FakeClient()
    s3.delete_from_s3(["a"], client)
    assert client.calls == []


def test_bucket_required(make_conf):
    with pytest.raises(StasisError, match="S3_BUCKET"):
        S3(argparse.Namespace(dry_run=True), make_conf())


def test_local_files_skip_build_manifest(make_conf, tmp_path):
    pub = tmp_path / "_pub"
    pub.mkdir()
    (pub / "index.html").write_text("x")
    (pub / ".stasis-build.json").write_text("{}")
    s3 = S3(argparse.Namespace(dry_run=True), make_conf(S3_BUCKET="bucket"))
    assert list(s3.get_local_files()) == ["index.html"]


def test_deploy_refuses_missing_publish_dir(make_conf):
    s3 = S3(argparse.Namespace(dry_run=False), make_conf(S3_BUCKET="bucket"))
    with pytest.raises(StasisError, match="does not exist"):
        s3.deploy()  # raises before any AWS connection is made


@pytest.mark.parametrize("files", [[], [".DS_Store"], [".stasis-build.json"], ["a.html.upload"]])
def test_deploy_refuses_publish_dir_with_nothing_to_upload(make_conf, tmp_path, files):
    pub = tmp_path / "_pub"
    pub.mkdir()
    for name in files:
        (pub / name).write_text("x")
    s3 = S3(argparse.Namespace(dry_run=False), make_conf(S3_BUCKET="bucket"))
    with pytest.raises(StasisError, match="no files to upload"):
        s3.deploy()
