// 主机模拟 LuCI 视图接口，检查只读命令、字段分组和纯文本输出。
const fs = require('node:fs');
const assert = require('node:assert/strict');
const source = fs.readFileSync(process.argv[2], 'utf8');
const load = new Function('view','fs','document','E',source);
const page = load({extend: options => options}, {exec: (name, args) => {
    assert.equal(name, '/usr/sbin/ea3500-diagnostics');
    assert.deepEqual(args, []);
    return {code:0, stdout:'GITHUB_RUN_ID: 501\nMemAvailable: 14560\ninternet 1 0 0 0 1 0\neth1 0 1 0 0 0 0\nethernet4 1 0 0 0 0 0\nethernet4 iflink speed duplex phy: 2 1000 full NA\nRadio phy1-ap0 36 40 18.00\nWifiStat phy1-ap0 ok 2\nWifiStat phy1-ap0 fail 0\n<test>\n'};
}}, {createTextNode: text => ({text})}, (tag, attrs, children) => ({tag, children}));
const tree = page.render(page.load());
const [, , ports, summary, , radios, , extra] = tree.children;
assert.equal(ports.children.length, 4);
assert.equal(ports.children[1].children[1].children[0].text,'已连接');
assert.equal(ports.children[2].children[1].children[0].text,'无载波');
assert.equal(summary.children[2].children[1].children[0].text,'14560');
assert.equal(ports.children[3].children[2].children[0].text,'1000 全双工');
assert.deepEqual(radios.children[1].children.map(c=>c.children[0].text),['phy1-ap0','36','40','18.00','—','2','0','—']);
assert.ok(extra.children[1].children[0].text.endsWith('<test>'));
assert.equal(page.render({code:1}).tag,'p');
assert.equal(page.handleSaveApply,null);
console.log('PASS: LuCI view mock, summary, counters, inert text and failure');

// #50473305650 RAM 实测关键行：截图中旧视图将三个 LAN 和 Radio 行留在详情。
const replay = page.render({code:0, stdout:`ethernet1 0 0 0 0 0 4
ethernet2 1 0 0 0 20 0
ethernet3 0 0 0 0 0 0
ethernet4 0 0 0 0 0 0
internet 1 0 0 0 0 0
eth0 1 1 0 0 0 0
eth1 1 0 0 0 0 0
ethernet2 iflink speed duplex phy: 2 1000 full NA
internet iflink speed duplex phy: 3 1000 full NA
Radio phy1-ap0 36 40 18.00
Radio phy0-ap0 1 20 18.00
WifiStat phy0-ap0 ampdu 2
WifiStat phy1-ap0 ampdu 2`});
const rows = replay.children[2].children;
assert.equal(rows.length,8);
for (const i of [2,5]) assert.equal(rows[i].children[2].children[0].text,'1000 全双工');
const aps = replay.children[5].children.slice(1);
assert.equal(aps.length,2);
for (const ap of aps) assert.equal(ap.children[4].children[0].text,'2');
console.log('PASS: #50473305650 seven ports and both AP queue counts');
