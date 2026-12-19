# System Profile

- **Machine**: GMKtec EVO-X2 mini-PC
- **APU**: AMD Ryzen AI Max+ 395 (Strix Halo), 16C/32T Zen 5
- **GPU**: Radeon 8060S iGPU (RDNA 3.5, gfx1151, 40 CU)
- **RAM**: 96 GB LPDDR5X-8000, unified: CPU and iGPU share the pool (~256 GB/s theoretical, ~200 GB/s measured)
- **GTT**: 84 GiB since 2026-10-09 via `amd_iommu=off ttm.pages_limit=22020096 amdgpu.gttsize=86016`; 46.5 GiB default before that
- **OS**: Fedora 45 host, kernel 7.3.4; llama.cpp runs inside Fedora toolboxes (podman), one per build/backend
- **Backends**: ROCm 7.2.3 (HIP) and Vulkan (RADV, Mesa 26.2.7)
- **Power**: figures come from the amdgpu hwmon sensor (SMU-reported), not a wall meter

Decode on this machine is memory-bandwidth bound, which is why MoE models with few active parameters
and speculative decoding matter so much here.

Each run records the hardware epoch it ran under; the dated values (kernel, firmware, GTT) are in
[`data/hardware.json`](../data/hardware.json).
