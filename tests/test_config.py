from datetime import date, timedelta

from nycstay import config


def test_window_is_24_whole_months_before_primary_snapshot():
    assert config.WINDOW_START.day == 1
    assert (config.WINDOW_END + timedelta(days=1)).day == 1  # last day of a month
    assert config.WINDOW_MONTHS == 24
    # the window ends with the month before the snapshot's month
    snapshot = date.fromisoformat(config.PRIMARY_SNAPSHOT)
    assert config.WINDOW_END + timedelta(days=1) == snapshot.replace(day=1)


def test_zones_live_under_data_dir():
    for zone in (config.RAW_DIR, config.CURATED_DIR, config.GOLD_DIR):
        assert zone.parent == config.DATA_DIR


def test_settings_build_connection_strings():
    settings = config.get_settings()
    assert settings.postgres_dsn.startswith("postgresql://")
    assert settings.mongo_uri.startswith("mongodb://")
