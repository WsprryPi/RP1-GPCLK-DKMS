<!-- SPDX-License-Identifier: MIT -->

# Command-line reference

Use these read-only observations before maintenance.

```sh
uname -r
dpkg-query -W rp1-gpclk-dkms
dkms status -m rp1-gpclk-dkms
modinfo -n rp1_gpclk_dkms
modinfo -n rp1_route_controller
systemctl status rp1-gpclk-boot.service
journalctl -b -u rp1-gpclk-boot.service
sudo rp1-route status
```

`modinfo` describes files on disk. Compare the running modules under
`/sys/module` and the [route status](status.md). See [route commands](routes.md)
for operations that change hardware state.
