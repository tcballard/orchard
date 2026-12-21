# SPDX-License-Identifier: GPL-2.0-only
"""N81 handoff checks use real FDT encoding with synthetic board data."""
from pathlib import Path
from unittest.mock import patch
import runpy
import struct
import tomllib
import unittest

from orchard import hardware
from orchard.image.cascadia import write_fdt

ROOT = Path(__file__).resolve().parents[1]
check = runpy.run_path(str(ROOT / 'tools/bring-up/n81'))['check']


def words(*values):
    return struct.pack(f'>{len(values)}I', *values)


def node(name, properties, *children):
    return dict(name=name, properties=properties, children=list(children))


class N81(unittest.TestCase):
    def test_identity_only(self):
        device = tomllib.loads((ROOT / 'devices/n81/device.toml').read_text())
        self.assertEqual(device['match']['dfu'], dict(chip=0x8930, board=8))
        self.assertEqual(device['device']['apple_products'], ['iPod4,1'])
        self.assertFalse({'kernel', 'boot', 'firmware'} & device.keys())
        chip = tomllib.loads((ROOT / 'chips/s5l8930.toml').read_text())
        self.assertEqual(chip['cpid'], device['match']['dfu']['chip'])
        self.assertNotIn('platform', chip)
        self.assertEqual(hardware.root_architecture(hardware.device('n81', ROOT), ROOT), 'armv7')
        with self.assertRaisesRegex(ValueError, 'no firmware recipe'):
            hardware.firmware_path('n81', ROOT)
        routes = tomllib.loads((ROOT / 'routes.toml').read_text())
        for kind in ('boot', 'access'):
            for route in routes[kind].values():
                for fit in route['fits']:
                    self.assertNotIn(chip['soc'], fit['chips'])

    def setUp(self):
        bus = {'#address-cells': words(1), '#size-cells': words(1)}
        region = words(0xf700000, 2457600)
        self.fb = {'compatible': b'simple-framebuffer\0', 'reg': region, 'width': words(640),
                   'height': words(960), 'stride': words(2560), 'format': b'x8r8g8b8\0'}
        self.chosen = dict(bus, ranges=b'')
        self.memory = {'reg': words(0, 256 << 20), 'device_type': b'memory\0'}
        self.reserve = {'reg': region, 'no-map': b''}
        self.root = node('', dict(bus, compatible=b'apple,n81\0samsung,s5l8930\0'),
                         node('memory@0', self.memory),
                         node('chosen', self.chosen, node('framebuffer@f700000', self.fb)),
                         node('reserved-memory', dict(bus, ranges=b''),
                              node('fbmem@f700000', self.reserve),
                              node('ramoops@ffe0000', {'reg': words(0xffe0000, 0x20000)})))

    def test_reported_layout(self):
        self.assertIn('640x960', check(write_fdt(self.root)))
        self.chosen.update({'linux,initrd-start': words(0x800000), 'linux,initrd-end': words(0x1000000)})
        self.assertIn('256 MiB', check(write_fdt(self.root)))

    def test_wrong_board_and_truncation(self):
        with self.assertRaises(ValueError):
            check(write_fdt(self.root)[:-1])
        self.root['properties']['compatible'] = b'apple,n90\0samsung,s5l8930\0'
        with self.assertRaisesRegex(ValueError, 'N81'):
            check(write_fdt(self.root))

    def test_bad_memory(self):
        self.memory['reg'] = words(0, 512 << 20)
        with self.assertRaisesRegex(ValueError, '256 MiB'):
            check(write_fdt(self.root))

    def test_bad_panel(self):
        for key, value in [('stride', words(640)), ('height', words(640)), ('format', b'r5g6b5\0'),
                           ('reg', words(0xf700000, 4096)), ('status', b'disabled\0')]:
            with self.subTest(key=key), patch.dict(self.fb, {key: value}), self.assertRaises(ValueError):
                check(write_fdt(self.root))

    def test_missing_reservation(self):
        del self.reserve['no-map']
        with self.assertRaises(ValueError):
            check(write_fdt(self.root))

    def test_conflicting_reservations(self):
        with self.assertRaisesRegex(ValueError, 'overlaps framebuffer'):
            check(write_fdt(self.root, [(0xf700000, 4096)]))
        self.root['children'][-1]['children'][-1]['properties']['reg'] = words(0xf700000, 0x20000)
        with self.assertRaisesRegex(ValueError, 'conflicting'):
            check(write_fdt(self.root))

    def test_initrd_overlap_and_bounds(self):
        for start, end in [(0xf6ff000, 0xf701000), (0xffe0000, 0x10000000),
                           (0x1000, 0x1000), (0xff00000, 0x10000001)]:
            self.chosen.update({'linux,initrd-start': words(start), 'linux,initrd-end': words(end)})
            with self.subTest(start=start), self.assertRaisesRegex(ValueError, 'initrd'):
                check(write_fdt(self.root))


class KernelConfiguration(unittest.TestCase):
    build = runpy.run_path(str(ROOT / 'tools/bring-up/build-n81'))

    def setUp(self):
        self.config = {key: 'y' for key in self.build['REQUIRED']}
        self.config['ARM_VIC_NR'] = '4'

    def validate(self):
        self.build['check_config']('\n'.join(f'CONFIG_{k}={v}' for k, v in self.config.items()))

    def test_vic_bank_count(self):
        self.validate()
        self.config['ARM_VIC_NR'] = '2'
        with self.assertRaisesRegex(ValueError, 'ARM_VIC_NR'):
            self.validate()

    def test_smp_requires_uniprocessor_support(self):
        self.config['SMP'] = 'y'
        with self.assertRaisesRegex(ValueError, 'SMP_ON_UP'):
            self.validate()
        self.config['SMP_ON_UP'] = 'y'
        self.validate()

    def test_modular_gpio_is_not_available_at_first_boot(self):
        self.config['GPIO_S5L8930'] = 'm'
        with self.assertRaisesRegex(ValueError, 'GPIO_S5L8930'):
            self.validate()
