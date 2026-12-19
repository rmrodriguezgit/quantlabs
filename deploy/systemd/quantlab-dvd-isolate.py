#!/usr/bin/env python3
"""Detach the faulty DVD-only controller; refuse to touch data devices."""
import argparse
import subprocess
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--apply', action='store_true')
args = parser.parse_args()
pci = Path('/sys/bus/pci/devices/0000:00:1f.2')
if not pci.exists():
    raise SystemExit('Expected DVD controller not present; nothing changed')
if pci.joinpath('vendor').read_text().strip() != '0x8086' or pci.joinpath('device').read_text().strip() != '0x1d00':
    raise SystemExit('Controller identity changed; refusing isolation')
if not pci.joinpath('driver').exists():
    print('DVD controller already isolated')
    raise SystemExit(0)
if pci.joinpath('driver').resolve().name != 'ata_piix':
    raise SystemExit('Unexpected driver; refusing isolation')
root = pci.resolve()
blocks = [b for b in Path('/sys/class/block').iterdir() if root in b.resolve().parents]
if len(blocks) != 1 or blocks[0].joinpath('device/type').read_text().strip() != '5':
    raise SystemExit('Controller is not DVD-only; refusing isolation')
devices = [p for p in Path('/sys/class/scsi_device').iterdir() if root in p.resolve().parents]
if any(p.joinpath('device/type').read_text().strip() != '5' for p in devices):
    raise SystemExit('Non-optical SCSI device detected; refusing isolation')
block = blocks[0]
mounted = subprocess.check_output(['findmnt', '-rn', '-o', 'MAJ:MIN'], text=True).splitlines()
if block.joinpath('dev').read_text().strip() in mounted:
    raise SystemExit('DVD is mounted; refusing isolation')
nodes = ['/dev/' + block.name]
nodes += ['/dev/' + p.name for p in block.joinpath('device/scsi_generic').iterdir()]
users = subprocess.run(['fuser', *nodes], capture_output=True, text=True)
if users.returncode != 1:
    raise SystemExit('DVD is in use or usage check failed; refusing isolation')
if args.apply:
    # Finish/disable runtime suspend before removing the ATA ports.
    # Otherwise ata_tport_delete can race ata_port_runtime_suspend.
    for device in [pci, *sorted(pci.glob('ata[0-9]*'))]:
        control = device / 'power/control'
        if control.exists():
            control.write_text('on')
    pci.joinpath('driver/unbind').write_text(pci.name)
    print('DVD-only controller isolated; data controllers unchanged')
else:
    print('Checks passed; use --apply to isolate the DVD controller')
