#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Test A4 callbacks with host MMIO stubs and check the N81 DTS. No device I/O."""
import argparse
import os
from pathlib import Path
import runpy
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def block(tree, path, start, end):
    source = (tree / path).read_text()
    i = source.index(start)
    return source[i:source.index(end, i)]


def callbacks(tree):
    timer = block(tree, 'drivers/clocksource/timer-s5l8930.c',
                  '#define S5L_COUNT_LO', 'static struct timer_of s5l8930_timer =')
    pins = block(tree, 'drivers/gpio/gpio-s5l8930.c',
                 'struct s5l8930_gpio {', 'static int s5l8930_gpio_probe')
    phy = block(tree, 'drivers/phy/phy-s5l8930-usb.c',
                '#define S5L_POWER', 'static const struct phy_ops')
    dwc = block(tree, 'drivers/usb/dwc2/params.c',
                'static void dwc2_set_s5l8930_params', '\n}')
    return timer + pins + phy + dwc + '\n}\n'


STUBS = r"""
#include <assert.h>
#include <stdint.h>
#include <string.h>
typedef uint32_t u32;
typedef uint64_t u64;
typedef int irqreturn_t;
#define __iomem
#define IRQ_HANDLED 1
#define U32_MAX UINT32_MAX
#define BIT(n) (1U << (n))
#define GPIO_LINE_DIRECTION_IN 1
#define DWC2_SPEED_PARAM_HIGH 0
struct clocksource { int unused; };
struct clock_event_device { void (*event_handler)(struct clock_event_device *); };
struct timer_of { struct clock_event_device event; };
struct phy { void *base; };
struct gpio_chip { void *data; };
struct dwc2_hsotg { struct { unsigned speed, phy_utmi_width; } params; };
#define phy_get_drvdata(p) ((p)->base)
#define gpiochip_get_data(c) ((c)->data)
#define to_timer_of(e) ((struct timer_of *)(e))
static u32 regs[1024];
static void *timer_of_base(struct timer_of *t) { assert(t); return regs; }
static unsigned writes, reads, delays, events;
static struct { unsigned offset; u32 value; } trace[16];
static void writel(u32 val, void *p) {
    unsigned off = (char *)p - (char *)regs;
    assert(off < sizeof(regs) && off % 4 == 0 && writes < 16);
    trace[writes].offset = off;
    trace[writes++].value = val;
    regs[off / 4] = val;
}
static void expect(unsigned i, unsigned offset, u32 value) {
    assert(i < writes && trace[i].offset == offset && trace[i].value == value);
}
static u32 readl(void *p) { return *(u32 *)p; }
static u32 readl_relaxed(void *p) {
    /* A carry occurs between the first pair of high-word reads. */
    static const u32 values[] = { 3, UINT32_MAX, 4, 4, 5, 4 };
    assert(reads < 6 && p == &regs[reads % 3 == 1 ? 0 : 1]);
    return values[reads++];
}
static void usleep_range(unsigned low, unsigned high) {
    assert(low == 10000 && high >= low);
    delays += low;
}
static void msleep(unsigned ms) { delays += ms * 1000; }
static void tick(struct clock_event_device *evt) {
    assert(!regs[4]);
    events++;
}
"""

TESTS = r"""
int main(void) {
    struct clock_event_device *evt = &s5l8930_timer.event;
    struct s5l8930_gpio gpio = { .base = regs };
    struct phy phy = { .base = regs };
    struct dwc2_hsotg usb = { .params.speed = 1 };

    assert(s5l8930_read(NULL) == ((4ULL << 32) | 5));
    assert(s5l8930_next(24000, evt) == 0);
    expect(0, 8, UINT32_MAX); expect(1, 16, 3);
    expect(2, 8, 24000); expect(3, 16, 1);
    evt->event_handler = tick;
    assert(s5l8930_interrupt(6, evt) == IRQ_HANDLED);
    expect(4, 16, 2); expect(5, 16, 0);
    assert(events == 1 && writes == 6);

    gpio.chip.data = &gpio;
    writes = 0;
    for (unsigned i = 0; i < 4; i++) {
        memset(regs, 0, sizeof(regs));
        regs[i] = 0xfffe;
        assert(s5l8930_get_direction(&gpio.chip, i) == GPIO_LINE_DIRECTION_IN);
        assert(s5l8930_get(&gpio.chip, i) == 0);
        regs[i]++;
        assert(s5l8930_get(&gpio.chip, i) == 1);
    }
    assert(!writes);

    regs[0] = 0xffffffff;
    assert(!s5l8930_usb_power_on(&phy));
    expect(0, 0, 0xffffffe6); expect(1, 0x1c, 6); expect(2, 0x44, 1843);
    expect(3, 8, 1); expect(4, 8, 0);
    assert(writes == 5 && delays == 430000);
    assert(!s5l8930_usb_power_off(&phy));
    expect(5, 0, 255); expect(6, 8, 255); expect(7, 0x1c, 4);
    assert(writes == 8 && delays == 450000);
    dwc2_set_s5l8930_params(&usb);
    assert(usb.params.speed == DWC2_SPEED_PARAM_HIGH && usb.params.phy_utmi_width == 16);
    return 0;
}
"""


def wiring(tree, checker):
    """Check connections by phandle so dtc may number them in any order."""
    root, _, _ = checker['read_fdt'](tree)
    child, cells = checker['child'], checker['cells']
    soc = child(root, 'soc')

    def expect(value, expected, description):
        if value != expected:
            raise ValueError(f'{description}: got {value!r}, expected {expected!r}')

    def handle(node):
        return cells(node, 'phandle', 1)[0]

    def compatible(node, name):
        expect(node['properties'].get('compatible'), name.encode() + bytes(1), node['name'])

    banks = {}
    for node in soc['children']:
        if node['name'].startswith('interrupt-controller@'):
            compatible(node, 'arm,pl192-vic')
            address, size = cells(node, 'reg', 2)
            expect(size, 4096, 'VIC aperture')
            banks[address] = node
    expect(sorted(banks), [0xbf200000 + i * 0x10000 for i in range(4)], 'VIC banks')
    vic = handle(banks[0xbf200000])
    clock = child(root, 'clock-24000000')
    expect(cells(clock, 'clock-frequency', 1), (24000000,), 'reference clock')
    for name, driver, irq in [('timer', 'apple,s5l8930-timer', 6),
                              ('serial', 'apple,s5l-uart', 22),
                              ('usb', 'apple,s5l8930-dwc2', 13)]:
        node = child(soc, name)
        compatible(node, driver)
        expect(cells(node, 'interrupt-parent', 1), (vic,), name + ' parent')
        expect(cells(node, 'interrupts', 1), (irq,), name + ' interrupt')
        expect(cells(node, 'clocks', 2 if name == 'serial' else 1)[0], handle(clock), name + ' clock')
    phy, usb = child(soc, 'phy'), child(soc, 'usb')
    compatible(phy, 'apple,s5l8930-usb-phy')
    expect(cells(usb, 'phys', 1), (handle(phy),), 'USB PHY')
    expect(usb['properties'].get('dr_mode'), b'peripheral\0', 'USB mode')
    gpio = child(soc, 'gpio')
    compatible(gpio, 'apple,s5l8930-gpio')
    expect(cells(gpio, 'gpio-reserved-ranges', 2), (4, 172), 'reserved pads')
    keys = child(root, 'gpio-keys')
    compatible(keys, 'gpio-keys-polled')
    expect(len(keys['children']), 4, 'physical key count')
    for i, (key, code) in enumerate([('home', 102), ('power', 116), ('volume-up', 115),
                                     ('volume-down', 114)]):
        node = child(keys, 'key-' + key)
        expect(cells(node, 'linux,code', 1), (code,), key)
        expect(cells(node, 'gpios', 3), (handle(gpio), i, 1), key + ' active-low GPIO')
    print('N81 VIC, clock, UART, USB and key wiring passed')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tree', type=Path)
    parser.add_argument('--dtb', type=Path, help='check a compiled N81 DTB as well')
    parser.add_argument('--source', action='store_true', help='also parse N81 with Zephyr python-devicetree')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / 'callbacks.c'
        program = Path(tmp) / 'callbacks'
        src.write_text(STUBS + callbacks(args.tree) + TESTS)
        subprocess.run([os.environ.get('CC', 'cc'), '-std=gnu11', '-O2', '-Wall', '-Werror',
                        '-fsanitize=undefined', '-fno-sanitize-recover=all', str(src), '-o', str(program)],
                       check=True, timeout=30)
        subprocess.run([str(program)], check=True, timeout=5)
        print('A4 timer rollover, tick, GPIO inputs, USB PHY and DWC2 callbacks passed')
        checker = runpy.run_path(str(ROOT / 'tools/bring-up/n81'))
        if args.dtb:
            data = args.dtb.read_bytes()
            print(checker['check'](data))
            wiring(data, checker)
        if args.source:
            board = args.tree / 'arch/arm/boot/dts/apple/s5l8930-n81.dts'
            path = Path(tmp) / 'n81.dts'
            subprocess.run(['cpp', '-nostdinc', '-undef', '-x', 'assembler-with-cpp', '-P',
                            '-I', str(args.tree / 'include'), str(board), '-o', str(path)],
                           check=True, timeout=10)
            data = checker['from_source'](path)
            print(checker['check'](data))
            wiring(data, checker)


if __name__ == '__main__':
    main()
