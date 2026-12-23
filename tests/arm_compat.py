#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Cross-compile the public ABI and both file operation tables without a sysroot."""
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def compile_arm(target, source, *options):
    return subprocess.run(['clang', '-target', target, '-ffreestanding', '-std=c11',
                           '-Werror', '-Itests/fixtures/linux', '-Iinclude/uapi',
                           *options, '-fsyntax-only', '-x', 'c', '-'], cwd=ROOT,
                          input=source, text=True, stdout=subprocess.PIPE, check=True).stdout


def layout(target, width):
    source = f"""
#include <linux/rp1_gpclk.h>
#include <linux/rp1_route_admin.h>
_Static_assert(sizeof(void *) == {width}, "target pointer width");
#define CHECK(cmd, value) _Static_assert((cmd) == (value), #cmd)
CHECK(sizeof(((struct rp1_gpclk_submit_events *)0)->tones_ptr), 8);
CHECK(sizeof(((struct rp1_gpclk_submit_events *)0)->events_ptr), 8);
CHECK(RP1_GPCLK_IOC_QUERY,         0xc128b820U);
CHECK(RP1_GPCLK_IOC_ACQUIRE,       0xc040b821U);
CHECK(RP1_GPCLK_IOC_SUBMIT_EVENTS, 0xc070b823U);
CHECK(RP1_GPCLK_IOC_STOP,          0x4038b824U);
CHECK(RP1_GPCLK_IOC_GET_STATE,     0xc058b825U);
CHECK(RP1_GPCLK_IOC_RELEASE,       0x4038b826U);
CHECK(RP1_GPCLK_IOC_GET_SNAPSHOT,  0xc180b828U);
CHECK(RP1_ROUTE_ADMIN,             0xc040b801U);
"""
    dump = compile_arm(target, source, '-Wpadded', '-Xclang', '-fdump-record-layouts-complete')
    records = [part.strip() for part in dump.split('*** Dumping AST Record Layout')
               if re.match(r'\s*0 \| struct rp1_', part)]
    if len(records) != 11:
        raise ValueError(f'{target}: unexpected UAPI record inventory')
    return records


def check_operations(path, handler):
    source = (ROOT / path).read_text()
    table = re.search(r'static const struct file_operations \w+ = \{.*?\n};',
                      source, re.S).group()
    # Only the native entry can dispatch. The compat entry converts the outer pointer.
    for enabled in (False, True):
        prefix = '#define CONFIG_COMPAT 1\n' if enabled else ''
        prefix += f"""
enum {{ THIS_MODULE, rp1_gpclk_open, rp1_gpclk_release, {handler}, compat_ptr_ioctl }};
struct file_operations {{
    int owner, open, release, unlocked_ioctl;
#ifdef CONFIG_COMPAT
    int compat_ioctl;
#endif
}};
"""
        compile_arm('aarch64-linux-gnu', prefix + table)
        active = subprocess.check_output(
            ['clang', '-E', '-P', '-x', 'c', '-'], input=prefix + table, text=True)
        entries = re.findall(r'\.(\w+_ioctl)\s*=\s*(\w+),', active)
        expected = [('unlocked_ioctl', handler)]
        if enabled:
            expected.append(('compat_ioctl', 'compat_ptr_ioctl'))
        if entries != expected:
            raise ValueError(f'{path}: unexpected ioctl dispatch {entries}')


if layout('aarch64-linux-gnu', 8) != layout('armv7-linux-gnueabihf', 4):
    raise ValueError('ARM64 and armhf field offsets, sizes or alignment differ')
check_operations('src/rp1_gpclk_main.c', 'rp1_gpclk_ioctl')
check_operations('controller/main.c', 'route_ioctl')
print('ARM64/armhf ioctl encodings, layouts and CONFIG_COMPAT tables: PASS')
