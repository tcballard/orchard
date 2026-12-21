# RAM probe

A small first-boot payload for boards with little RAM. It uses built-in
drivers, BusyBox and the standard Orchard USB session. No firmware bundle,
module tree, disk discovery or internal storage mount is needed.

Use only on a trusted USB host. As on the other diagnostic examples, the
USB serial port has an unauthenticated root shell. SSH uses the build
host's key. The example will wait on the console for exactly one USB
device controller. A board without a working controller can still show
the initial report.

The first console report lives in `/run/first.txt`. A second snapshot in
`/run/usb.txt` follows USB setup. Run `ram-probe` in the shell to sample
again after the host connects. Both files disappear when power is lost.
A registered input device does not establish that a key press works.
A USB state of configured does not establish SSH connectivity.

The N81 is an intended target once it has a working boot route. This
payload cannot supply that route.
