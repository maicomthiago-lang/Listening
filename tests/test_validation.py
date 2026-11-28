"""Valida regras centrais sem áudio, rede ou banco persistente."""

import tempfile
import importlib
import asyncio
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from app import library
from app.recognize import Match


class MatchValidationTests(unittest.TestCase):
    def test_key_normalizes_artist_and_title(self):
        match = Match(title="  Song Name ", artist="  Artist Name ")

        self.assertEqual(match.key, "artist name|song name")

    def test_shazamio_current_recognize_api_maps_track(self):
        class FakeShazam:
            async def recognize(self, wav):
                return {
                    "track": {
                        "title": "Song", "subtitle": "Artist",
                        "sections": [{"metadata": [
                            {"title": "Album", "text": "Record"},
                            {"title": "Released", "text": "2024"},
                        ]}],
                        "images": {"coverart": "https://example.test/cover.jpg"},
                    },
                    "matches": [{"score": 0.91}],
                }

        fake_shazamio = types.SimpleNamespace(Shazam=FakeShazam)
        with patch.dict(sys.modules, {"shazamio": fake_shazamio}):
            from app.recognize import _shazamio
            match = asyncio.run(_shazamio("sample.wav"))

        self.assertEqual(match.title, "Song")
        self.assertEqual(match.artist, "Artist")
        self.assertEqual(match.album, "Record")
        self.assertEqual(match.year, "2024")
        self.assertEqual(match.confidence, 0.91)


class LibraryValidationTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_patch = patch.object(library, "DB", Path(self.temp_dir.name) / "test.db")
        self.db_patch.start()
        library.init()

    def tearDown(self):
        self.db_patch.stop()
        self.temp_dir.cleanup()

    def test_add_and_find_recent_duplicate(self):
        match = Match(title="Song", artist="Artist", confidence=0.9, source="test")

        candidate_id = library.add(match)

        self.assertGreater(candidate_id, 0)
        self.assertTrue(library.recent_duplicate(match.key, 8))
        self.assertFalse(library.recent_duplicate("other|song", 8))

    def test_mark_folder_updates_status_and_history(self):
        candidate_id = library.add(Match(title="Song", artist="Artist"))

        library.mark_folder(candidate_id, "/music/Artist/Song")

        row = library.get(candidate_id)
        self.assertEqual(row["folder"], "/music/Artist/Song")
        self.assertEqual(row["status"], "saved")
        self.assertEqual(library.as_dict(row)["title"], "Song")

    def test_mark_failed_updates_status(self):
        candidate_id = library.add(Match(title="Song", artist="Artist"))

        library.mark_failed(candidate_id)

        self.assertEqual(library.get(candidate_id)["status"], "failed")


class DownloaderValidationTests(unittest.TestCase):
    def run_downloader(self, result):
        captured = {}

        class FakeYoutubeDL:
            def __init__(self, options):
                captured["options"] = options

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def extract_info(self, query, download):
                captured["query"] = query
                captured["download"] = download
                return result

        fake_yt_dlp = types.SimpleNamespace(YoutubeDL=FakeYoutubeDL)
        fake_slugify = types.SimpleNamespace(
            slugify=lambda value, max_length: value.lower().replace(" ", "-")[:max_length]
        )
        with patch.dict(sys.modules, {"yt_dlp": fake_yt_dlp, "slugify": fake_slugify}):
            downloader = importlib.import_module("app.downloader")
            importlib.reload(downloader)
            self.addCleanup(sys.modules.pop, "app.downloader", None)
            temp_dir = tempfile.TemporaryDirectory()
            self.addCleanup(temp_dir.cleanup)
            settings = types.SimpleNamespace(
                base_dir=temp_dir.name, folder_name="Listen", organization="artist",
                format="video", quality=720, audio_format="mp3", audio_bitrate="320",
            )
            match = {
                "title": "Song", "artist": "Test Artist", "album": "Album",
                "year": "2024", "source": "test",
            }
            result_path = downloader.run(match, settings)
        return captured, result_path, match

    def test_video_download_sets_search_and_format_and_writes_metadata(self):
        captured, folder, match = self.run_downloader({"entries": [{"id": "video-id"}]})

        self.assertEqual(captured["query"], "ytsearch1:Test Artist Song audio")
        self.assertTrue(captured["download"])
        self.assertIn("height<=720", captured["options"]["format"])
        self.assertTrue((folder / "info.txt").exists())
        self.assertIn("Song\nTest Artist\nAlbum\n2024\nfonte: test", (folder / "info.txt").read_text())

    def test_empty_search_result_fails_with_clear_error(self):
        captured = {}
        class FakeYoutubeDL:
            def __init__(self, options): pass
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def extract_info(self, query, download): return {"entries": []}

        fake_yt_dlp = types.SimpleNamespace(YoutubeDL=FakeYoutubeDL)
        fake_slugify = types.SimpleNamespace(slugify=lambda value, max_length: value[:max_length])
        with patch.dict(sys.modules, {"yt_dlp": fake_yt_dlp, "slugify": fake_slugify}):
            downloader = importlib.import_module("app.downloader")
            importlib.reload(downloader)
            self.addCleanup(sys.modules.pop, "app.downloader", None)
            with tempfile.TemporaryDirectory() as temp_dir:
                settings = types.SimpleNamespace(
                    base_dir=temp_dir, folder_name="Listen", organization="single",
                    format="video", quality=720, audio_format="mp3", audio_bitrate="320",
                )
                match = {"title": "Song", "artist": "Artist", "album": "", "source": "test"}
                with self.assertRaisesRegex(RuntimeError, "Nenhum resultado"):
                    downloader.run(match, settings)


if __name__ == "__main__":
    unittest.main()
