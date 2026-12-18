from app.shared import store


def test_reset_keeps_scrape_caches():
    """A new game moves game-state files only; scrape caches (data/jku_pages, data/moodle) survive."""
    cache = store.DATA / "jku_pages"
    cache.mkdir(parents=True)
    (cache / "1.html").write_text("<html/>")
    for _ in range(store.KEEP_BACKUPS + 1):  # pruning old backups must not trip over anything
        store.save("mastery", [])
        store.reset()
    assert (cache / "1.html").exists() and not (store.DATA / "mastery.json").exists()
