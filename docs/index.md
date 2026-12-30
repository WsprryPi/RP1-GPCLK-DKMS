<!-- SPDX-License-Identifier: MIT -->

# RP1 GPCLK DKMS

The standalone driver provides clock control on Raspberry Pi 5 and Compute
Module 5. A compatible application supplies finite output requests.

**Stop if WsprryPi manages your RP1 driver or ownership is uncertain.** Do not upgrade either package, remove admission hooks, or run the installer. Keep the existing client, driver, receipts, and recovery tools together. A managed retirement procedure exists, but it has not been qualified for existing production stations. Contact the maintainer before attempting migration.

- [Install the package](installation.md) or [check an existing system](getting-started.md).
- [Review safety precautions](safety.md) and [choose one route](routes.md).
- [Read status](status.md), [maintain the driver](maintenance.md) or [troubleshoot](troubleshooting.md).

Use the documentation version matching your installed driver. Managed releases use different commands.

```{toctree}
:maxdepth: 2
:caption: Start here

about
getting-started
installation
safety
```

```{toctree}
:maxdepth: 2
:caption: Operate and maintain

routes
status
maintenance
troubleshooting
```

```{toctree}
:maxdepth: 2
:caption: Reference and help

command-line
faq
support
licenses
```
