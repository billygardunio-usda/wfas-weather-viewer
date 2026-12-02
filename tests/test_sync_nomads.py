import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlparse

from scripts.sync_nomads import (
    FIELD_DEFINITIONS, MODELS, cached_model, candidate_cycles, download_forecast,
    download_indexed_grib, filtered_url, layer_catalog, main, selected_grib_ranges, sync_model,
)


class NomadsSyncTests(unittest.TestCase):
    def test_candidate_cycles_start_at_latest_six_hour_cycle(self):
        now = datetime(2026, 11, 3, 17, 45, tzinfo=timezone.utc)
        cycles = candidate_cycles(now, 6)
        self.assertEqual(cycles[0], datetime(2026, 11, 3, 12, tzinfo=timezone.utc))
        self.assertEqual(cycles[1], datetime(2026, 11, 3, 6, tzinfo=timezone.utc))

    def test_filtered_url_limits_model_fields_and_conus(self):
        cycle = datetime(2026, 11, 3, 12, tzinfo=timezone.utc)
        query = parse_qs(urlparse(filtered_url(MODELS[0], cycle, 6)).query)
        self.assertEqual(query["file"], ["gfs.t12z.pgrb2.0p25.f006"])
        self.assertEqual(query["dir"], ["/gfs.20261103/12/atmos"])
        self.assertEqual(query["leftlon"], ["-125"])
        self.assertEqual(query["rightlon"], ["-66"])
        self.assertEqual(query["var_UGRD"], ["on"])
        self.assertEqual(query["var_VGRD"], ["on"])
        self.assertEqual(query["var_RH"], ["on"])
        self.assertEqual(query["var_GUST"], ["on"])

    def test_twelve_hour_cycles_roll_back_to_previous_day(self):
        now = datetime(2026, 11, 3, 5, 45, tzinfo=timezone.utc)
        cycles = candidate_cycles(now, 12)
        self.assertEqual(cycles[:2], [
            datetime(2026, 11, 3, 0, tzinfo=timezone.utc),
            datetime(2026, 11, 2, 12, tzinfo=timezone.utc),
        ])

    def test_regional_model_urls_use_their_nomads_products(self):
        cycle = datetime(2026, 11, 3, 12, tzinfo=timezone.utc)
        expected = {
            "nomads-hrrr": ("filter_hrrr_2d.pl", "hrrr.t12z.wrfsfcf03.grib2", "/hrrr.20261103/conus"),
            "nomads-rap": ("filter_rap.pl", "rap.t12z.awp130pgrbf03.grib2", "/rap.20261103"),
            "nomads-nam": ("filter_nam.pl", "nam.t12z.awphys03.tm00.grib2", "/nam.20261103"),
            "nomads-nam-na": ("filter_nam_na.pl", "nam.t12z.awip3203.tm00.grib2", "/nam.20261103"),
            "nomads-nam-nest": ("filter_nam_conusnest.pl", "nam.t12z.conusnest.hiresf03.tm00.grib2", "/nam.20261103"),
            "nomads-hiresw-arw": ("filter_hiresconus.pl", "hiresw.t12z.arw_5km.f03.conus.grib2", "/hiresw.20261103"),
            "nomads-hiresw-fv3": ("filter_hiresconus.pl", "hiresw.t12z.fv3_5km.f03.conus.grib2", "/hiresw.20261103"),
        }
        for model in MODELS[1:]:
            with self.subTest(model=model["id"]):
                url = urlparse(filtered_url(model, cycle, 3))
                query = parse_qs(url.query)
                self.assertTrue(url.path.endswith(expected[model["id"]][0]))
                self.assertEqual(query["file"], [expected[model["id"]][1]])
                self.assertEqual(query["dir"], [expected[model["id"]][2]])

    def test_added_models_publish_timestamped_assets_and_supported_layers(self):
        cycle = datetime(2026, 11, 3, 12, tzinfo=timezone.utc)
        fields = {
            field: {"units": definition["units"], "values": [1 if definition.get("required") else None]}
            for field, definition in FIELD_DEFINITIONS.items()
        }
        added_models = [model for model in MODELS if model["id"] in {
            "nomads-nam", "nomads-nam-na", "nomads-hiresw-arw", "nomads-hiresw-fv3",
        }]
        with tempfile.TemporaryDirectory() as directory, \
                patch("scripts.sync_nomads.OUTPUT_DIRECTORY", Path(directory)), \
                patch("scripts.sync_nomads.find_cycle", return_value=cycle), \
                patch("scripts.sync_nomads.download"), \
                patch("scripts.sync_nomads.read_grib", return_value=fields):
            for model in added_models:
                with self.subTest(model=model["id"]):
                    result = sync_model({**model, "forecastHours": [0, 3]}, cycle)
                    self.assertTrue(result["model"]["available"])
                    self.assertEqual(
                        [layer["id"] for layer in result["layers"]],
                        [f"{model['id']}:wind-10m", f"{model['id']}:temperature-2m"],
                    )
                    layer = result["layers"][0]
                    self.assertEqual(layer["times"], ["2026-11-03T12:00:00.000Z", "2026-11-03T15:00:00.000Z"])
                    for timestamp, asset in layer["assets"].items():
                        payload = json.loads((Path(directory) / Path(asset).name).read_text())
                        self.assertEqual(payload["validTime"], timestamp)
                        self.assertEqual(payload["model"], model["label"])

    def test_indexed_ranges_select_surface_fields_not_upper_air(self):
        index = "\n".join([
            "1:0:d=2026110312:TMP:500 mb:anl:",
            "2:100:d=2026110312:TMP:2 m above ground:anl:",
            "3:200:d=2026110312:UGRD:10 m above ground:anl:",
            "4:300:d=2026110312:RH:850 mb:anl:",
            "5:400:d=2026110312:TCDC:entire atmosphere (considered as a single layer):anl:",
        ])
        self.assertEqual(selected_grib_ranges(index), [(100, 199), (200, 299), (400, None)])

    def test_invalid_or_irrelevant_index_is_rejected(self):
        for index in ["<html>Not found</html>", "1:0:d=2026110312:TMP:500 mb:anl:", ""]:
            with self.subTest(index=index), self.assertRaises(RuntimeError):
                selected_grib_ranges(index)

    def test_filter_failure_uses_indexed_download_for_regional_models(self):
        model = next(model for model in MODELS if model["id"] == "nomads-nam")
        cycle = datetime(2026, 11, 3, 12, tzinfo=timezone.utc)
        destination = Path("forecast.grib2")
        with patch("scripts.sync_nomads.download", side_effect=HTTPError("url", 500, "server error", {}, None)), \
                patch("scripts.sync_nomads.download_indexed_grib") as indexed:
            download_forecast(model, cycle, 3, destination)
            indexed.assert_called_once_with(model, cycle, 3, destination)

    def test_indexed_download_requests_only_selected_message_bytes(self):
        model = next(model for model in MODELS if model["id"] == "nomads-nam")
        cycle = datetime(2026, 11, 3, 12, tzinfo=timezone.utc)
        index_response = MagicMock()
        index_response.read.return_value = b"1:0:d=2026110312:TMP:2 m above ground:anl:\n2:8:d=2026110312:HGT:500 mb:anl:\n"
        grib_response = MagicMock(status=206, headers={"content-range": "bytes 0-7/100"})
        grib_response.read.return_value = b"GRIB1234"
        responses = []
        for response in [index_response, grib_response]:
            context = MagicMock()
            context.__enter__.return_value = response
            responses.append(context)
        with tempfile.TemporaryDirectory() as directory, \
                patch("scripts.sync_nomads.urllib.request.urlopen", side_effect=responses) as urlopen:
            destination = Path(directory) / "forecast.grib2"
            download_indexed_grib(model, cycle, 3, destination)
            self.assertEqual(destination.read_bytes(), b"GRIB1234")
            self.assertEqual(urlopen.call_args_list[0].args[0].full_url,
                             "https://nomads.ncep.noaa.gov/pub/data/nccf/com/nam/prod/nam.20261103/nam.t12z.awphys03.tm00.grib2.idx")
            self.assertEqual(urlopen.call_args_list[1].args[0].get_header("Range"), "bytes=0-7")

    def test_indexed_download_rejects_full_file_response_before_reading(self):
        model = next(model for model in MODELS if model["id"] == "nomads-nam")
        cycle = datetime(2026, 11, 3, 12, tzinfo=timezone.utc)
        index_response = MagicMock()
        index_response.read.return_value = b"1:0:d=2026110312:TMP:2 m above ground:anl:\n"
        grib_response = MagicMock(status=200, headers={})
        responses = []
        for response in [index_response, grib_response]:
            context = MagicMock()
            context.__enter__.return_value = response
            responses.append(context)
        with tempfile.TemporaryDirectory() as directory, \
                patch("scripts.sync_nomads.urllib.request.urlopen", side_effect=responses):
            with self.assertRaisesRegex(RuntimeError, "did not honor"):
                download_indexed_grib(model, cycle, 3, Path(directory) / "forecast.grib2")
            grib_response.read.assert_not_called()

    def test_failed_model_retains_cache_while_other_models_refresh(self):
        stale, fresh, unavailable = MODELS[:3]
        timestamp = "2026-11-02T12:00:00.000Z"
        cached_layers = layer_catalog(stale, {timestamp: "./nomads/cached.json"}, {"temperature"})
        fresh_layers = layer_catalog(fresh, {timestamp: "./nomads/fresh.json"}, {"temperature"})
        refreshed = {
            "model": {"id": fresh["id"], "label": fresh["label"], "kind": "Forecast", "available": True},
            "layers": fresh_layers, "assets": {"fresh.json"},
        }
        with tempfile.TemporaryDirectory() as directory, \
                patch("scripts.sync_nomads.OUTPUT_DIRECTORY", Path(directory)), \
                patch("scripts.sync_nomads.MODELS", [stale, fresh, unavailable]), \
                patch("scripts.sync_nomads.sync_model", side_effect=[RuntimeError("offline"), refreshed, RuntimeError("offline")]):
            output = Path(directory)
            for name in ["cached.json", "fresh.json", "obsolete.json"]:
                (output / name).write_text("{}")
            catalog_path = output / "catalog.json"
            catalog_path.write_text(json.dumps({"layers": cached_layers}))
            main()
            catalog = json.loads(catalog_path.read_text())
            self.assertEqual(catalog["layers"], cached_layers + fresh_layers)
            self.assertTrue(catalog["models"][0]["cached"])
            self.assertEqual(catalog["models"][0]["error"], "offline")
            self.assertFalse(catalog["models"][2]["available"])
            self.assertEqual(catalog["models"][2]["id"], unavailable["id"])
            self.assertTrue((output / "cached.json").exists())
            self.assertFalse((output / "obsolete.json").exists())

    def test_incomplete_cached_assets_are_not_advertised(self):
        model = MODELS[0]
        layers = layer_catalog(model, {"2026-11-02T12:00:00.000Z": "./nomads/missing.json"}, {"temperature"})
        with tempfile.TemporaryDirectory() as directory, \
                patch("scripts.sync_nomads.OUTPUT_DIRECTORY", Path(directory)):
            result = cached_model(model, {"layers": layers}, RuntimeError("offline"))
            self.assertFalse(result["model"]["available"])
            self.assertEqual(result["layers"], [])
            self.assertEqual(result["assets"], set())

    def test_decode_failure_does_not_overwrite_cached_assets(self):
        cycle = datetime(2026, 11, 3, 12, tzinfo=timezone.utc)
        fields = {field: {"values": [1]} for field in FIELD_DEFINITIONS}
        model = {**MODELS[0], "forecastHours": [0, 3]}
        with tempfile.TemporaryDirectory() as directory, \
                patch("scripts.sync_nomads.OUTPUT_DIRECTORY", Path(directory)), \
                patch("scripts.sync_nomads.find_cycle", return_value=cycle), \
                patch("scripts.sync_nomads.download"), \
                patch("scripts.sync_nomads.read_grib", side_effect=[fields, RuntimeError("invalid GRIB")]):
            cached_asset = Path(directory) / "nomads-gfs-20261103T1200Z.json"
            cached_asset.write_text('{"cached":true}')
            with self.assertRaisesRegex(RuntimeError, "invalid GRIB"):
                sync_model(model, cycle)
            self.assertEqual(json.loads(cached_asset.read_text()), {"cached": True})


if __name__ == "__main__":
    unittest.main()
