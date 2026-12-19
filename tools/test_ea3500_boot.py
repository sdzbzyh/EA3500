from ea3500_boot import summarize

rx = 'ieee80211 phy1: EA3500 RX invalid band=0 freq=2437 ap=1 2g=0 5g=1'
lines = ['[1.910444] ubi0: good PEBs: 1024, bad PEBs: 0, corrupted PEBs: 0',
         '[12.015332] UBIFS (ubi0:1): Mounting in unauthenticated mode',
         '[12.035114] UBIFS (ubi0:1): recovery needed',
         '[12.062610] UBIFS (ubi0:1): recovery completed',
         '[12.067210] UBIFS (ubi0:1): UBIFS: mounted UBI device 0, volume 1, name "rootfs_data"',
         '[12.102821] UBIFS (ubi0:1): UUID PRIVATE',
         '[12.130542] UBIFS (ubi0:1): un-mount UBI device 0',
         '[12.146125] UBIFS (ubi0:1): Mounting in unauthenticated mode',
         '[12.275464] mount_root: switching to ubifs overlay', '[79.666943] '+rx]
report = summarize(lines)
assert report['ubi0_bad']==0 and report['overlay_s']==12.275464
first, second = report['ubi0_1_mounts']
assert first['recovery_ms']==27.496 and 'needed_s' not in second
assert 'PRIVATE' not in str(report) and report['rx_logs'][0]['count'] is None
new = summarize([f'[{80+i}.0] {rx} count={n} last_mhz=5180 scan=0 radio=1'
                 for i,n in enumerate([1,4,1])])['rx_logs']
assert new[1]['unlogged_between']==2 and new[2]['counter_reset_or_wrap']
for bad in ([], lines+lines, lines+['[80.0] '+rx+' count=']):
    try:
        summarize(bad)
    except ValueError:
        continue
    raise AssertionError('malformed sample accepted')
print('PASS: boot replay, recovery timing, legacy and extended RX, redaction and reset')
