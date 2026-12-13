from statusagent.hardware import parse_lhm, parse_nvidia_smi


def test_parse_nvidia_smi():
    g = parse_nvidia_smi("NVIDIA GeForce RTX 4070, 37, 54, 2048, 12282\n")
    assert g == {"name": "NVIDIA GeForce RTX 4070", "load": 37.0, "temp": 54.0,
                 "mem_used_mb": 2048, "mem_total_mb": 12282}


def test_parse_nvidia_smi_not_supported_and_empty():
    g = parse_nvidia_smi("GPU X, [N/A], 50, 100, 200")
    assert g["load"] is None and g["temp"] == 50.0
    assert parse_nvidia_smi("") is None


def _leaf(text, value):
    return {"Text": text, "Value": value, "Children": []}


LHM = {
    "Text": "Sensor", "Children": [{
        "Text": "DESKTOP-PC", "Children": [
            {"Text": "AMD Ryzen 7 7800X3D", "Children": [
                {"Text": "Temperatures", "Children": [
                    _leaf("Core (Tctl/Tdie)", "61,3 °C"),
                    _leaf("CCD1 (Tdie)", "58,0 °C"),
                ]},
                {"Text": "Load", "Children": [_leaf("CPU Total", "12,0 %")]},
            ]},
            {"Text": "NVIDIA GeForce RTX 4070", "Children": [
                {"Text": "Temperatures", "Children": [
                    _leaf("GPU Hot Spot", "66.0 °C"),
                    _leaf("GPU Core", "55.5 °C"),
                ]},
            ]},
        ],
    }],
}


def test_parse_lhm_picks_preferred_sensors_and_german_decimal():
    assert parse_lhm(LHM) == {"cpu": 61.3, "gpu": 55.5}


def test_parse_lhm_without_temps():
    assert parse_lhm({"Text": "Sensor", "Children": []}) == {"cpu": None, "gpu": None}
