import beewi


def test_frame_wraps_payload_in_protocol_markers():
    assert beewi.frame(0x10, 0x01) == b"\x55\x10\x01\r\n"


def test_clamp_limits_values_to_bounds():
    assert beewi.clamp(-1, 0, 100) == 0
    assert beewi.clamp(50, 0, 100) == 50
    assert beewi.clamp(101, 0, 100) == 100


def test_brightness_level_maps_zero_and_full_scale():
    assert beewi.brightness_level(0) == 0x02
    assert beewi.brightness_level(100) == 0x0B


def test_warmth_level_matches_brightness_level_mapping():
    assert beewi.warmth_level(0) == 0x02
    assert beewi.warmth_level(50) == 0x06
    assert beewi.warmth_level(100) == 0x0B


def test_parser_accepts_a_valid_rgb_command():
    args = beewi.build_parser().parse_args(["rgb", "255", "100", "0"])

    assert (args.command, args.red, args.green, args.blue) == ("rgb", 255, 100, 0)
