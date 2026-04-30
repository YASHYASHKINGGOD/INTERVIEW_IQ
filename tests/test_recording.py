from __future__ import annotations

import unittest

from app.recording import AudioDevice, determine_recording_settings


class RecordingSettingsTests(unittest.TestCase):
    def test_aggregate_device_defaults_to_all_input_channels(self) -> None:
        device = AudioDevice(
            index=4,
            name="Aggregate Device",
            max_input_channels=3,
            default_samplerate=48_000,
        )

        sample_rate, channels = determine_recording_settings(device)
        self.assertEqual(sample_rate, 48_000)
        self.assertEqual(channels, 3)

    def test_requested_channels_still_clamp_to_available_inputs(self) -> None:
        device = AudioDevice(
            index=1,
            name="BlackHole 2ch",
            max_input_channels=2,
            default_samplerate=48_000,
        )

        _sample_rate, channels = determine_recording_settings(device, requested_channels=4)
        self.assertEqual(channels, 2)


if __name__ == "__main__":
    unittest.main()
