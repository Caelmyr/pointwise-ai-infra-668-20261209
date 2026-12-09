# ThermalLink

ThermalLink is the terminal record for a material expansion bench. It registers real calibration positions, stores captured and derived readings, and issues exact difference certificates. Use Python 3.11 and the standard library.

```sh
python -B -m thermallink --archive thermal.sqlite3 < sample_data/session.ndjson
python -B -m unittest discover -s tests -q
```

Pass the same archive file to a new process to read its current fixture labels, completed attachments, and published certificates. The default archive is in memory. The [terminal interface](docs/SPEC.md) lists the protocol.
