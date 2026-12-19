# EA3500 / #50473305650 / attempt 1

[Actions](https://github.com/sdzbzyh/EA3500/actions/runs/50473305650) 成功，ff76b7c7e0b97e305d8c19889dbad4aba51ce744。两份原始 ZIP 与 API SHA256 一致，内部 SHA256SUMS、身份、软件清单、配置、feed、RAM/NAND 结构通过 tools/verify_ea3500_pair.py。NAND 仍未批准刷写，非原厂网页升级包。

RAM ONLY 解压仅使用 ea3500-ram16.uImage，7451467 字节，SHA256 `90402f7afdbb122fa014820e439ecdd72358a5cb848c34ff65afdd52fcfc29df`。头 CRC 4fdf86ae，数据 CRC fb3c5a8c，load/entry 01000000，搬运结束 0171b30b。解开内层 XZ，检查 initramfs 的 build、时区、诊断、LuCI 及 mwl8k.ko 的 TX BA 日志标识。静态检查不等于实机通过。

NAND sysupgrade.bin SHA256 `8c2c064247f8a2704b659176f9a9849cf44bc98cc6ab0e512234aed86a137ef3`，kernel 3347339 B、root 4475904 B。4 MiB 内核预留原始余量 846965 B，不含坏块影响。
