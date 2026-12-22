# DVD SATA isolation — 2026-12-19

The Intel 8086:1d00 controller at 0000:00:1f.2 (ata_piix) repeatedly rescanned
ata1, logging unknown-device, link-down and UDMA configuration messages.
Its only block device was the unmounted, unused DVD-RAM GHB0N (sr0).
The root RAID volume uses PCI 0000:03:00.0; /home NVMe uses 0000:04:00.0.
Neither data controller was detached.

The DVD-only controller was unbound online, without reboot or container restarts.
The log storm stopped and sampled CPU I/O wait fell to 0%, with no blocked I/O
in vmstat. SMART health checks passed for the NVMe and cciss physical disk 0;
this is not a full RAID-array health audit.

**Residual limitation:** this kernel (7.0.0-48-generic) retained an ATA runtime
suspend worker waiting in ata_port_wait_eh and the detach caller waiting in
pm_runtime_barrier. The controller driver link and sr0 are gone, but teardown
has not returned. Do not attempt repeated unbind/bind, PCI reset, or driver
unload while those tasks remain. No reboot was performed. A future approved
maintenance reboot is needed to clear these tasks if they do not finish.

The root-owned /usr/local/sbin/quantlab-dvd-isolate script and enabled
quantlab-dvd-isolate.service preserve isolation at later boots. They refuse
unexpected controller IDs/drivers, non-optical devices, mounted media or open
DVD handles. Before detaching, the script disables runtime suspend for this
controller and its ATA ports to reduce the teardown race. Boot execution has
not been tested because reboot was explicitly excluded.

This is containment, not a physical repair. Inspect the DVD drive, its SATA
cable and controller compatibility during a maintenance window.

## Recovery after hardware repair

Disable quantlab-dvd-isolate.service before the next approved reboot. Do not
manually rebind during the current incomplete teardown. A normal later boot
with the service disabled will allow ata_piix to detect the repaired hardware.
Keep the service disabled if data disks are ever attached to this controller.

## Reboot verification — 2026-12-22

The authorized reboot cleared the previous ATA teardown tasks. The isolation
service completed successfully in the new boot, sr0 is absent and the dedicated
controller has no driver binding. All 23 containers returned; LAYA, Odoo and the
market service passed their health checks after cold startup finished.

Cold startup saturated the root storage and delayed SSH and CUDA discovery.
Ollama's discovery timed out and initially loaded Qwen3 8B on CPU. Restarting
only Ollama recovered CUDA; Qwen3 8B was then verified fully GPU-resident and
answered a short request in 0.96 s. SSH later completed in 0.34 s over Tailscale;
no SSH security settings were weakened or changed.

The preload script now verifies VRAM residency instead of merely model presence,
defers new loads while host full I/O pressure exceeds 30%, and permits at most
one Ollama restart per boot if an existing runner is CPU-only. A partially GPU
runner is reported for inspection rather than repeatedly reloaded. The service
was tested successfully in this boot; another cold boot has not been tested.
