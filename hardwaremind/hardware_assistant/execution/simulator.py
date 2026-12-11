"""Clearly labelled Linux laptop fixture data for Windows development / demo simulation mode.

IMPORTANT: Simulation mode is ONLY active when explicitly requested (--simulate) or
when running on non-Linux hosts with simulation enabled. Every response is explicitly
tagged `simulated: true` so fixture data is never misrepresented as real detected hardware.
"""

from __future__ import annotations

from typing import Dict

SIMULATED_COMMAND_OUTPUTS: Dict[str, str] = {
    "lscpu": """Architecture:                         x86_64
CPU op-mode(s):                       32-bit, 64-bit
Address sizes:                        46 bits physical, 48 bits virtual
Byte Order:                           Little Endian
CPU(s):                               16
On-line CPU(s) list:                  0-15
Vendor ID:                            GenuineIntel
Model name:                           13th Gen Intel(R) Core(TM) i7-1365U
Thread(s) per core:                   2
Core(s) per socket:                   8
Socket(s):                            1
CPU max MHz:                          5200.0000
CPU min MHz:                          400.0000
Virtualization:                       VT-x
L1d cache:                            384 KiB
L2 cache:                             10 MiB
L3 cache:                             12 MiB
""",
    "free": """               total        used        free      shared  buff/cache   available
Mem:     17179869184  6442450944  6174015488   536870912  4563402752 10200547328
Swap:     4294967296           0  4294967296
""",
    "dmidecode_memory": """# dmidecode 3.5
Handle 0x002A, DMI type 16, 23 bytes
Physical Memory Array
\tLocation: System Board Or Motherboard
\tUse: System Memory
\tError Correction Type: None
\tMaximum Capacity: 64 GB
\tNumber Of Devices: 2

Handle 0x002B, DMI type 17, 92 bytes
Memory Device
\tTotal Width: 64 bits
\tData Width: 64 bits
\tSize: 16 GB
\tForm Factor: SODIMM
\tLocator: DIMM 0
\tType: DDR5
\tSpeed: 5200 MT/s
\tManufacturer: Samsung

Handle 0x002C, DMI type 17, 92 bytes
Memory Device
\tTotal Width: Unknown
\tData Width: Unknown
\tSize: No Module Installed
\tForm Factor: SODIMM
\tLocator: DIMM 1
\tType: Unknown
\tSpeed: Unknown
""",
    "lsblk": """{
  "blockdevices": [
    {
      "name": "nvme0n1",
      "size": 512110190592,
      "type": "disk",
      "tran": "nvme",
      "rota": false,
      "model": "SAMSUNG MZVL2512HCJQ-00BL7",
      "mountpoint": null,
      "children": [
        {"name": "nvme0n1p1", "size": 536870912, "type": "part", "mountpoint": "/boot/efi"},
        {"name": "nvme0n1p2", "size": 511571222528, "type": "part", "mountpoint": "/"}
      ]
    }
  ]
}""",
    "lspci_gpu": """00:02.0 VGA compatible controller [0300]: Intel Corporation Raptor Lake-P [Iris Xe Graphics] [8086:a7a0] (rev 04)
01:00.0 3D controller [0302]: NVIDIA Corporation AD107M [GeForce RTX 4050 Max-Q / Mobile] [10de:28a1] (rev a1)
""",
    "nvidia_smi": "NVIDIA GeForce RTX 4050 Laptop GPU, 6144 MiB, 550.90.07\n",
    "lspci_network": """00:14.3 Network controller [0280]: Intel Corporation Raptor Lake PCH CNVi WiFi [8086:51f1] (rev 01)
00:1f.6 Ethernet controller [0200]: Intel Corporation Ethernet Connection (17) I219-LM [8086:1a1c] (rev 01)
""",
    "dmi_motherboard": {
        "board_vendor": "LENOVO",
        "board_name": "21HD004FUS",
        "board_version": "SDK0T76463 WIN",
        "product_name": "ThinkPad T14 Gen 4",
    },
    "dmi_bios": {
        "bios_vendor": "LENOVO",
        "bios_version": "N3QET45W (1.45 )",
        "bios_date": "05/14/2026",
    },
    "os_release": """PRETTY_NAME="Ubuntu 24.04.1 LTS"
NAME="Ubuntu"
VERSION_ID="24.04"
ID=ubuntu
""",
    "uname": "Linux thinkpad-demo 6.8.0-45-generic #45-Ubuntu SMP PREEMPT_DYNAMIC x86_64 GNU/Linux",
}
