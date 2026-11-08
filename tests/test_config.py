from nycstay import config


def test_window_is_24_months_ending_on_primary_snapshot():
    assert config.WINDOW_END.isoformat() == config.PRIMARY_SNAPSHOT
    assert (config.WINDOW_END - config.WINDOW_START).days == 729  # inclusive: 730 days


def test_zones_live_under_data_dir():
    for zone in (config.RAW_DIR, config.CURATED_DIR, config.GOLD_DIR):
        assert zone.parent == config.DATA_DIR


def test_settings_build_connection_strings():
    settings = config.get_settings()
    assert settings.postgres_dsn.startswith("postgresql://")
    assert settings.mongo_uri.startswith("mongodb://")
