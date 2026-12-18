"""对 Linux 6.12.121 源码应用补丁，抽取实际 C 逻辑做主机端口映射测试。"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PATCH = Path(__file__).resolve().parents[1] / 'firmware/openwrt-25.12/experimental/split/950-ea3500-split.patch'

# 模拟最小 DSA 拓扑；不模拟交换芯片寄存器、标签或 FDB。
STUB = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdio.h>
struct dsa_port { int index, type, bridge; struct dsa_port *cpu_dp; void *conduit; };
struct dsa_switch { int num_ports; struct dsa_port p[7]; };
#define dsa_to_port(ds,i) (&(ds)->p[i])
#define dsa_port_is_cpu(p) ((p)->type == 2)
#define dsa_port_is_user(p) ((p)->type == 1)
#define dev_info(...) ((void)0)
#define BIT(i) (1u << (i))
#define dsa_upstream_port(ds,i) ((ds)->p[i].cpu_dp->index)
#define dsa_switch_for_each_port(it,ds) for (it=(ds)->p; it < (ds)->p+7; it++)
#define dsa_port_bridge_same(a,b) ((a)->bridge && (a)->bridge == (b)->bridge)
'''
TEST = r'''
int main(void) {
    struct dsa_switch sw = {.num_ports = 7};
    struct dsa_port *p = sw.p;
    for (int i=0; i<7; i++) {
        p[i].index=i;
        p[i].type=i<5 ? 1 : 2;
        p[i].conduit=&p[i];
    }
    p[6].conduit=p[5].conduit;
    ea3500_assign_cpu_ports(&sw);
    assert(!p[4].cpu_dp);
    p[6].conduit=&p[6];
    p[2].type=0;
    ea3500_assign_cpu_ports(&sw);
    assert(!p[0].cpu_dp && !p[4].cpu_dp);
    p[2].type=1;
    ea3500_assign_cpu_ports(&sw);
    for (int i=0; i<5; i++) assert(map(&sw,i)==BIT(i==4 ? 6 : 5));
    for (int i=0; i<4; i++) p[i].bridge=1;
    for (int i=0; i<4; i++) assert(map(&sw,i)==((0xfu | BIT(5)) & ~BIT(i)));
    assert(map(&sw,4)==BIT(6));
    p[3].bridge=2;
    assert(map(&sw,3)==BIT(5));
    assert(map(&sw,0)==(BIT(1)|BIT(2)|BIT(5)));
    /* Enumerate standalone, join, leave, and reassignment for all LAN ports. */
    for (int state=0; state<81; state++) {
        int code=state;
        for (int i=0; i<4; i++, code/=3) p[i].bridge=code%3;
        for (int i=0; i<4; i++) {
            unsigned expected=BIT(5);
            for (int j=0; j<4; j++)
                if (j!=i && p[i].bridge && p[i].bridge==p[j].bridge) expected |= BIT(j);
            assert(map(&sw,i)==expected);
        }
        assert(map(&sw,4)==BIT(6));
    }
    puts("PASS: CPU5/6 assignments, standalone WAN, LAN bridge, separate bridges, invalid topology");
}
'''

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    dsa = root / 'net/dsa/dsa.c'
    chip = root / 'drivers/net/dsa/mv88e6xxx/chip.c'
    for src, dst in zip(sys.argv[1:], (dsa, chip)):
        dst.parent.mkdir(parents=True)
        shutil.copyfile(src, dst)
    subprocess.run(['patch', '--batch', '--fuzz=0', '-p1', '-i', PATCH], cwd=root, check=True)
    text = dsa.read_text()
    assign = text[text.index('static void ea3500_assign_cpu_ports'):text.index('static int dsa_tree_setup_cpu_ports')]
    text = chip.read_text()
    mask = text[text.index('pvlan = BIT(dsa_upstream_port'):].split('return pvlan;', 1)[0]
    (root / 'test.c').write_text(STUB + assign + '''
unsigned map(struct dsa_switch *ds, int port) {
    struct dsa_port *dp = &ds->p[port], *other_dp;
    unsigned pvlan;
    ''' + mask + 'return pvlan & ~BIT(port);\n}\n' + TEST)
    subprocess.run(['cc', '-Wall', '-Werror', 'test.c', '-o', 'test'], cwd=root, check=True)
    subprocess.run(['./test'], cwd=root, check=True)
