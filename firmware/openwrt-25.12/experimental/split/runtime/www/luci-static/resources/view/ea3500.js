'use strict';
'require view';
'require fs';

return view.extend({
    load: function() {
        return fs.exec('/usr/sbin/ea3500-diagnostics', []);
    },
    render: function(result) {
        if (result.code !== 0)
            return E('p', {}, '诊断未完成，请在串口运行 ea3500-diagnostics。');

        var summary = [], ports = [], details = [];
        result.stdout.split('\n').forEach(function(line) {
            var port = line.match(/^(eth[01]|ethernet2|internet) ([01]) (\d+) (\d+) (\d+) (\d+) (\d+)$/);
            var field = line.match(/^(GITHUB_RUN_ID|GITHUB_RUN_ATTEMPT|GITHUB_SHA|OPENWRT_REF|Kernel|UBI0|Timezone|Auto timezone|MemAvailable|SwapFree|SUnreclaim): (.+)$/);
            if (port) {
                ports.push([port[1], port[2] === '1' ? '已连接' : '无载波'].concat(port.slice(3)));
            } else if (field) {
                summary.push([field[1], field[2]]);
            } else if (line) {
                details.push(line);
            }
        });
        function table(rows) {
            return E('table', { 'class': 'table' }, rows.map(function(row, i) {
                return E('tr', { 'class': 'tr' }, row.map(function(value) {
                    return E(i ? 'td' : 'th', { 'class': i ? 'td' : 'th', style: 'overflow-wrap:anywhere' },
                        [document.createTextNode(value)]);
                }));
            }));
        }
        return E('div', {}, [
            E('h2', {}, 'EA3500 · 设备诊断'),
            E('p', {}, '单次只读快照。eth0 / eth1 为交换机内部上联，不代表外部网线状态。'),
            table([['接口', '载波', '掉链', 'RX 错误', 'TX 错误', 'RX 丢弃', 'TX 丢弃']].concat(ports)),
            table([['版本与系统', '当前值（内存单位 KiB）']].concat(summary)),
            E('details', {}, [
                E('summary', {}, '队列、卸载、内存与外设原始计数'),
                E('pre', { style: 'white-space:pre-wrap;overflow-wrap:anywhere' }, [document.createTextNode(details.join('\n'))])
            ])
        ]);
    },
    handleSaveApply: null,
    handleSave: null,
    handleReset: null
});
