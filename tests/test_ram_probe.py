"""Exercise the first-boot report against synthetic procfs and sysfs."""
from pathlib import Path
import subprocess
import tempfile
import tomllib
import unittest


EXAMPLE = Path(__file__).resolve().parents[1] / 'examples/ram-probe'
REPORT = EXAMPLE / 'rootfs/usr/bin/ram-probe'


class RamProbe(unittest.TestCase):
    def report(self, files):
        with tempfile.TemporaryDirectory() as directory:
            for name, value in files.items():
                path = Path(directory) / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(value)
            return subprocess.check_output(['sh', str(REPORT), directory], text=True, timeout=5)

    def test_early_console_without_usb_or_framebuffer(self):
        text = self.report({'proc/meminfo': 'MemTotal:  201024 kB\nMemAvailable:  163840 kB\n'})
        self.assertIn('MemAvailable: 163840 kB', text)
        self.assertIn('USB controller unavailable', text)
        self.assertIn('Framebuffer unavailable', text)

    def test_reports_bindings_without_serial_number_or_kernel_command_line(self):
        text = self.report({
            'sys/firmware/devicetree/base/compatible': 'apple,n81\0samsung,s5l8930\0',
            'sys/firmware/devicetree/base/serial-number': 'private',
            'proc/cmdline': 'private',
            'sys/devices/system/clocksource/clocksource0/current_clocksource': 's5l8930\n',
            'sys/class/graphics/fb0/virtual_size': '640,960\n',
            'sys/class/drm/card0-Unknown-1/modes': '640x960\n',
            'sys/class/input/input0/name': 'gpio-keys-polled\n',
            'sys/class/udc/86100000.usb/state': 'configured\n',
        })
        self.assertNotIn('private', text)
        self.assertNotIn('samsung,', text)
        for field in ('Board apple,n81', 'Clock s5l8930', 'Framebuffer 640,960',
                      'DRM 640x960', 'Input gpio-keys-polled', 'USB configured'):
            self.assertIn(field, text.splitlines())

    def test_minimal_usb_payload(self):
        payload = tomllib.loads((EXAMPLE / 'orchard.toml').read_text())['payload']
        self.assertEqual(set(payload['tools']), {'dropbear', 'dropbearkey'})
        self.assertTrue(payload['transport'])
        self.assertFalse(payload['modules'] or payload['firmware'])
        for path in (EXAMPLE / 'init', REPORT):
            self.assertTrue(path.stat().st_mode & 0o111)
            subprocess.run(['sh', '-n', path], timeout=5, check=True)
