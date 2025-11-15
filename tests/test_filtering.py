from sc_downloader.filter import duration_filter, license_filter, filter_tracks


def make_track(duration_ms: int, license: str = "cc-by"):
    return {"duration": duration_ms, "license": license, "title": "t"}


def test_duration_filter_pass():
    t = make_track(120000)
    assert duration_filter(t, min_duration=10, max_duration=200)


def test_duration_filter_fail_short():
    t = make_track(5000)
    assert not duration_filter(t, min_duration=10)


def test_license_filter():
    t = make_track(10000, license="CC-BY")
    assert license_filter(t, allowed_licenses=["cc-by"]) is True
    assert license_filter(t, allowed_licenses=["cc0"]) is False


def test_filter_tracks_combined():
    tracks = [make_track(30_000, "cc0"), make_track(5_000, "cc0")]
    out = filter_tracks(tracks, min_duration=10, allowed_licenses=["cc0"])
    assert len(out) == 1
